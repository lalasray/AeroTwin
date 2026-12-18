"""Local inverse model. Learn abstract scenario profiles from actual AT1 response traces."""

from collections import Counter

import numpy as np

from .clock import rng
from .config import Config, digest
from .dashboard import rows
from .events import CATALOG
from .orchestrator import read, verify
from .research import features
from .scenarios import Proposal, compile_case


def train(root):
    examples = []
    for key, info in rows(root).items():
        if info["state"] != "completed":
            continue
        path = root / key
        verify(path)
        c = Config.model_validate(read(path / "resolved_config.json"))
        if len(c.events) != 1:
            continue
        event = c.events[0]
        responses = features(path, c)
        vector = [
            max(
                x
                for name, pairs in responses.items()
                if name.endswith("/" + suffix)
                for _, x in pairs
            )
            for suffix in ("altitude_m", "pressure_pa", "accel_z_mps2")
        ]
        intensity = (
            "small" if abs(event.delta) < CATALOG[event.family][2] * 0.5 else "medium"
        )
        examples.append((key, vector, (event.family, intensity)))
    labels = sorted({label for _, _, label in examples})
    if len(labels) < 2:
        raise ValueError("need at least two observed profiles")
    # Kernel ridge classifier on normalized multichannel peak deviations.
    x = np.array([v for _, v, _ in examples])
    scale = np.maximum(x.max(axis=0), 1e-6)
    x = x / scale

    def kernel(y):
        return np.exp(-4 * np.sum((y[:, None, :] - x[None, :, :]) ** 2, axis=2))

    targets = np.eye(len(labels))[[labels.index(label) for _, _, label in examples]]
    weights = np.linalg.solve(kernel(x) + 0.03 * np.eye(len(x)), targets)
    model = dict(
        version="inverse-rbf-v1",
        examples=examples,
        scale=scale.tolist(),
        weights=weights.tolist(),
    )
    return model, labels, lambda v: kernel(v) @ weights


def propose(base, count, root):
    model, labels, predict = train(root)
    base = Config.model_validate(
        base.model_dump()
        | {"seed": int(rng(base, "learned/seed").integers(0, 2**63 - 1))}
    )
    random = rng(base, "coverage/targets")
    # Query interpolated signal targets, never real event rates or outcome rewards.
    targets = random.uniform(0.05, 0.95, size=(512, 3))
    scores = predict(targets)
    choices = scores.argmax(axis=1)
    coverage = Counter()
    cases = []
    model_id = "inverse-rbf-v1/" + digest(model)
    for index in range(count):
        candidates = sorted(
            set(choices), key=lambda i: (coverage[int(i)], -float(scores[:, i].max()))
        )
        selected = candidates[0]
        j = int(random.choice(np.flatnonzero(choices == selected)))
        family, intensity = labels[selected]
        p = Proposal(
            family=family,
            intensity=intensity,
            suite="standard",
            weather="still",
            duration_s=base.simulation.duration_s,
            rationale="Learned response profile for a synthetic coverage target.",
        )
        case = compile_case(
            base, index, p, "agent_proposed", model=model_id, target=targets[j].tolist()
        )
        coverage[int(selected)] += 1
        cases.append(case)
    return cases, model
