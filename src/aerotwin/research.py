"""Run-grouped, nominal-only calibration. Feature code has no event input."""

import json

import numpy as np
from PIL import Image

from .agents import LOG, TASKS
from .camera import FRAMES
from .config import Config
from .dashboard import rows
from .orchestrator import read, save, verify
from .recording import PANEL, device_path, stream


def features(path, c):
    end = c.simulation.duration_s * 10**9
    signals = {}

    def residual(channel, data):
        pairs = [(t, x) for t, x in data if t <= end and x is not None]
        if not pairs:
            raise ValueError("no valid readings for " + channel)
        start = pairs[0][1]
        signals[channel] = [(t, abs(x - start)) for t, x in pairs]

    for field in ("altitude_m", "speed_mps"):
        residual("panel/" + field, ((r["t_ns"], r[field]) for r in stream(path, PANEL)))
    for i, s in enumerate(c.suite.sensors):
        field = "pressure_pa" if s.plugin == "barometer" else "accel_z_mps2"
        residual(
            f"sensor/{i}/{field}",
            ((r["available_t_ns"], r[field]) for r in stream(path, device_path(s))),
        )
    if c.camera:
        values = []
        for frame in stream(path, FRAMES):
            with Image.open(path / frame["file"]) as im:
                pixels = np.asarray(im, dtype=np.float32)
            if not values:
                first = pixels
            values.append((frame["t_ns"], float(abs(pixels - first).mean())))
        signals["image/rgb"] = values
    signals["agent/check"] = [
        (r["t_ns"], float(r["action"] == "cross_check")) for r in stream(path, TASKS)
    ]
    return signals


def ratio(n, d):
    return n / d if d else None


def metrics(results):
    positive = [r for r in results if r["event"]]
    negative = [r for r in results if not r["event"]]
    delays = [r["delay_s"] for r in positive if r["delay_s"] is not None]
    tp = len(delays)
    fp = sum(r["alerts"] > 0 for r in negative)
    rng = np.random.default_rng(11)

    def interval(k, n):
        if not n:
            return None
        # Resample complete binary outcomes within class.
        values = np.arange(n) < k
        return np.quantile(
            values[rng.integers(0, n, (1000, n))].mean(1), [0.025, 0.975]
        ).tolist()

    return dict(
        detected=tp,
        missed=len(positive) - tp,
        false_positive_runs=fp,
        precision=ratio(tp, tp + fp),
        recall=ratio(tp, len(positive)),
        specificity=ratio(len(negative) - fp, len(negative)),
        recall_ci95=interval(tp, len(positive)),
        specificity_ci95=interval(len(negative) - fp, len(negative)),
        mean_delay_s=ratio(sum(delays), tp),
        nominal_alerts_per_hour=ratio(
            sum(r["alerts"] for r in negative) * 3600,
            sum(r["seconds"] for r in negative),
        ),
    )


def evaluate(root, out):
    listing = rows(root)
    group = {}
    for key, item in listing.items():
        if item["state"] != "completed":
            continue
        path = root / key
        verify(path)
        c = Config.model_validate(read(path / "resolved_config.json"))
        if (c.seed, c.index) in group or len(c.events) > 1:
            raise ValueError("requires independent single-event runs")
        group[c.seed, c.index] = (key, c, features(path, c))
    ordered = [group[g] for g in sorted(group)]
    cut = len(ordered) // 2
    train = ordered[:cut]
    test = ordered[cut:]
    nominal = [s for _, c, s in train if not c.events]
    if (
        not nominal
        or not test
        or any(s.keys() != nominal[0].keys() for _, _, s in ordered)
    ):
        raise ValueError("need matched modalities and nominal training runs")
    limits = {
        k: max(1e-7, 1.1 * max(x for s in nominal for _, x in s[k])) for k in nominal[0]
    }
    limits["agent/check"] = 0.5
    modes = {
        "instruments": ["panel"],
        "sensors": ["sensor"],
        "numerical": ["sensor", "panel"],
        "agent": ["agent"],
    }
    if "image/rgb" in limits:
        modes.update(camera=["image"], fusion=["sensor", "panel", "image"])
    count = sum(bool(c.events) for _, c, _ in test)
    output = dict(
        version=1,
        train=[a for a, _, _ in train],
        test=[a for a, _, _ in test],
        failures={k: v for k, v in listing.items() if v["state"] != "completed"},
        positives=count,
        negatives=len(test) - count,
        prevalence=count / len(test),
        limits=limits,
        metrics={},
        note="Synthetic coverage only. Class-stratified run bootstrap. Very small groups can yield degenerate intervals.",
    )
    detail = {}
    for mode, groups in modes.items():
        results = []
        for key, c, s in test:
            alarms = sorted(
                {
                    t
                    for k, v in s.items()
                    if k.split("/")[0] in groups
                    for t, x in v
                    if x > limits[k]
                }
            )
            delay = None
            if c.events:
                e = c.events[0]
                delay = next(
                    (
                        (t - e.start_s * 10**9) / 10**9
                        for t in alarms
                        if e.start_s * 10**9 <= t < e.end_s * 10**9
                    ),
                    None,
                )
            starts = sum(
                i == 0 or a - alarms[i - 1] > 10**9 for i, a in enumerate(alarms)
            )
            results.append(
                dict(
                    id=key,
                    event=bool(c.events),
                    alerts=starts,
                    delay_s=delay,
                    seconds=c.simulation.duration_s,
                )
            )
        detail[mode] = results
        output["metrics"][mode] = metrics(results)
    logs = [
        json.loads(line)
        for k, _, _ in test
        for line in (root / k / LOG).read_text().splitlines()
    ]
    output["fallback_fraction"] = ratio(
        sum(bool(r["fallback"]) for r in logs), len(logs)
    )
    out.mkdir(parents=True)
    save(out / "metrics.json", output)
    save(out / "detections.json", detail)
    return output
