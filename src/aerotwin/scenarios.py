from collections import Counter
from typing import Literal

from pydantic import Field

from .aircraft import ROOT
from .clock import rng
from .config import Config, Strict, digest
from .events import CATALOG
from .orchestrator import read, save


class Proposal(Strict):
    family: Literal["instrument_offset", "vertical_wind", "pressure_offset", "normal"]
    intensity: Literal["small", "medium"]
    suite: Literal["standard"]
    weather: Literal["still"]
    duration_s: int = Field(ge=4, le=120)
    rationale: str = Field(min_length=1, max_length=160, pattern=r"^[a-zA-Z0-9 ,.-]+$")


def compile_case(base, index, proposal, source, evidence=None, model=None, target=None):
    if (
        proposal.duration_s != base.simulation.duration_s
        or base.events
        or base.backend.kind != "jsbsim"
    ):
        raise ValueError("requires a nominal AT1 template with matching duration")
    raw = base.model_dump()
    raw["index"] = index
    random = rng(Config.model_validate(raw), "scenario")
    family = proposal.family
    if family != "normal":
        onset = int(random.integers(2, proposal.duration_s - 1))
        fraction = 0.25 if proposal.intensity == "small" else 0.6
        delta = float(
            random.choice([-1, 1])
            * CATALOG[family][2]
            * random.uniform(fraction, fraction + 0.15)
        )
        raw["events"] = [
            dict(
                family=family, start_s=onset, end_s=proposal.duration_s - 1, delta=delta
            )
        ]
    for s in raw["suite"]["sensors"]:
        s["params"]["noise_std"] *= float(
            rng(
                Config.model_validate(base.model_dump() | {"index": index}),
                "nuisance/" + s["id"],
            ).uniform(0.7, 1.3)
        )
    raw["scenario"] = dict(
        source_kind=source,
        evidence=evidence,
        proposal_hash=digest(proposal.model_dump()),
        proposal=proposal.model_dump(),
        generator="coverage_v1",
        model=model,
        target=target,
    )
    return Config.model_validate(raw)


def evidence_for(snapshot):
    item = read(ROOT / "data/source_manifest.json")[0]
    if snapshot == item["sha256"]:
        return item["family"]
    catalog = ROOT / "data/catalog/catalog.json"
    if catalog.is_file():
        for e in read(catalog)["entries"]:
            if e["eligible"] and e["snapshot"] == snapshot:
                return e["family"]
    raise ValueError("unapproved evidence")


def generate(base, count, generator="statistical", snapshot=None):
    if not 1 <= count <= 1000:
        raise ValueError("count outside 1..1000")
    schedule = [
        "normal",
        "instrument_offset",
        "normal",
        "pressure_offset",
        "normal",
        "vertical_wind",
    ]
    if generator == "local-llm":
        from .agents import MODEL, local
        from .config import canonical

        if snapshot or count > 20:
            raise ValueError(
                "local generator only supports 1..20 proposals without external data"
            )
        cases = []
        coverage = Counter()
        for i in range(count):
            prompt = (
                "Respond with a JSON object. Use keys family (one of the supplied names), intensity (small or medium), suite (standard), weather (still), duration_s (integer) and rationale (simple English without special characters). Propose a fictional simulator discrepancy for detection testing. Pick a least covered supported family. Use standard suite, still weather, one short rationale, duration_s "
                + str(base.simulation.duration_s)
                + ". No operational instructions. JSON only. Counts "
                + canonical({k: coverage[k] for k in CATALOG})
            )
            p = local(prompt, Proposal, base.agent.timeout_s)
            case = compile_case(base, i, p, "agent_proposed", model=MODEL)
            coverage[p.family] += 1
            cases.append(case)
        return cases
    if generator == "public":
        snapshot = snapshot or read(ROOT / "data/source_manifest.json")[0]["sha256"]
        schedule = [evidence_for(snapshot)]
    elif generator != "statistical" or snapshot:
        raise ValueError("unsupported generator or evidence")
    cases = []
    seen = set()
    for i in range(count):
        p = Proposal(
            family=schedule[i % len(schedule)],
            intensity=["small", "medium"][(i // len(schedule)) % 2],
            suite="standard",
            weather="still",
            duration_s=base.simulation.duration_s,
            rationale="Balanced synthetic coverage.",
        )
        c = compile_case(
            base, i, p, "public_informed" if snapshot else "statistical", snapshot
        )
        key = digest([c.suite.model_dump(), [e.model_dump() for e in c.events]])
        if key in seen:
            raise ValueError("duplicate scenario")
        seen.add(key)
        cases.append(c)
    return cases


def export(cases, out):
    out.mkdir(parents=True)
    counts = Counter()
    for c in cases:
        counts.update([c.events[0].family if c.events else "normal"])
        save(out / (c.run_id + ".json"), c.model_dump())
    report = dict(
        counts=dict(counts),
        design="experimental coverage only",
        ids=[c.run_id for c in cases],
    )
    save(out / "coverage.json", report)
    return report
