"""Retrieve reviewed symptom evidence and compile fictional display experiments."""

import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from aerotwin.capture.incident import compile_profile, save, sha
from aerotwin.scenarios import conditions, evidence

AIR = "Air data"
DISPLAY = "Displays and automation"
FAMILY = {"A318", "A319", "A320", "A321"}
# Hand-reviewed, deliberately short factual abstractions. Nothing from a report
# can specify simulator commands, times, magnitudes, routes or flight responses.
REVIEWED = {
    "AO-2015-107": (
        AIR,
        "temporary",
        "Inconsistent speed indications can recur around departure.",
    ),
    "aaib-investigation-to-airbus-a319-111-g-ezbd": (
        AIR,
        "disagreement",
        "Two airspeed indications can differ during acceleration.",
    ),
    "airbus-a321-231-g-euxm-20-april-2012": (
        AIR,
        "temporary",
        "Unreliable speed information can be temporary.",
    ),
    "aaib-investigation-to-airbus-a321-231-g-wukj": (
        AIR,
        "loss",
        "A single speed indication can be unusable.",
    ),
    "AO-2014-042": (
        DISPLAY,
        "loss",
        "Displayed reference speed information can disappear.",
    ),
    "aar-2-2008-airbus-a319-131-g-euob-22-october-2005": (
        DISPLAY,
        "loss",
        "Primary display information can become unavailable in climb.",
    ),
}
RULES = {
    "split": (AIR, "disagreement", "temporary"),
    "intermittent": (AIR, "temporary", "disagreement"),
    "outage": (DISPLAY, "loss", "loss"),
}


def retrieve(rows, mode):
    topic, primary, secondary = RULES[mode]
    hits = []
    for row in rows:
        key = row.get("ref", row["url"].split("/")[-1])
        if key not in REVIEWED or not FAMILY.intersection(row["models"]):
            continue
        category, cue, fact = REVIEWED[key]
        if (
            category != topic
            or topic not in row["topics"]
            or cue not in row["cues"]
            or cue not in (primary, secondary)
        ):
            continue
        score = (
            4 * (cue == primary)
            + 2 * ("departure" in row["phases"])
            + ("A320" in row["models"])
        )
        hits.append(
            {
                "score": score,
                "cue": cue,
                "fact": fact,
                "source": row["url"],
                "agency": row["agency"],
                "departure": "departure" in row["phases"],
                "reference": row.get("ref"),
            }
        )
    hits.sort(key=lambda v: (-v["score"], v["source"]))
    if (
        len({h["agency"] for h in hits}) < 2
        or not any(h["departure"] for h in hits)
        or not {primary, secondary} <= {h["cue"] for h in hits}
        or (mode == "intermittent" and sum(h["cue"] == "temporary" for h in hits) < 2)
    ):
        raise ValueError(f"Insufficient reviewed evidence for {mode}")
    return hits


def stream(seed, name):
    return random.Random(
        hashlib.sha256(f"at-displays-v1/{seed}/{name}".encode()).digest()
    )


def narrative(mode, side, bounds, peak):
    _, a, b, c, d, end = bounds
    opposite = "right" if side == "left" else "left"
    if mode == "outage":
        stages = [
            (
                a,
                f"The {side} speed readout becomes unavailable. The {opposite} channel continues updating.",
            ),
            (b, "Both readouts are available again."),
            (c, f"A second {side} interruption begins."),
            (d, "The readout resumes from its current source."),
        ]
    elif mode == "intermittent":
        stages = [
            (
                a,
                f"The {side} indication starts a triangular excursion of {peak:+d} m/s.",
            ),
            (b, "The first excursion ends at the unmodified input."),
            (c, f"A second excursion starts toward {round(peak * 0.65, 2):+g} m/s."),
            (d, "The second excursion ends."),
        ]
    else:
        stages = [
            (a, "The left indicated speed starts diverging upward."),
            (b, f"The additional offset reaches {peak} m/s and holds."),
            (c, "The offset begins a linear return."),
            (d, "Both sides follow their own unmodified inputs again."),
        ]
    return [
        [
            0,
            "Roll time origin. Observe both speed readouts through acceleration and liftoff.",
        ],
        *[list(s) for s in stages],
        [end, "End of the observation interval in climb."],
    ]


def generate(rows, count, seed, selection="all", *, version=2):
    rng = conditions.streams(stream, seed)
    modes = list(RULES) if selection == "all" else [selection]
    if type(count) is not int or not 1 <= count <= 10000:
        raise ValueError("Select 1 to 10000 scenarios per batch")
    decisions = {m: retrieve(rows, m) for m in modes}
    timing = stream(seed, "timing")
    severity = stream(seed, "severity")
    channels = stream(seed, "channels")
    used = set()
    plans = []
    for attempt in range(20 * count):
        mode = modes[len(plans) % len(modes)]
        side = "left" if mode == "split" else channels.choice(["left", "right"])
        peak = None
        if mode == "split":
            peak = severity.randint(20, 30)
        elif mode == "intermittent":
            peak = severity.choice([-1, 1]) * severity.randint(6, 18)
        a = timing.randrange(35000, 43000, 500)
        b = a + timing.randrange(4000, 8500, 500)
        c = b + timing.randrange(5000, 11500, 500)
        d = c + timing.randrange(4000, 8500, 500)
        if d > 61000:
            continue
        key = (mode, side, peak, a, b, c, d)
        if key in used or key == ("split", "left", 24, 35000, 41000, 52000, 58000):
            continue
        used.add(key)
        bounds = [0, a, b, c, d, 68000]
        refs = [h["reference"] for h in decisions[mode] if h["reference"]]
        plan = {
            "kind": "fictional",
            "id": "variant-"
            + hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16],
            "aircraft": "A320-200-CFM",
            "mode": mode,
            "category": RULES[mode][0],
            "side": side,
            "peak_mps": peak,
            "bounds_ms": bounds,
            "inspiration": refs,
            "scope": "Temporary loss of displayed speed information in climb"
            if mode == "outage"
            else "Temporary disagreement between displayed speeds in climb",
            "rationale": " ".join(dict.fromkeys(h["fact"] for h in decisions[mode])),
            "assumptions": "Synthetic display-only experiment on a fixed departure. Side, timing, severity and recovery are design choices. No physical failure, alert logic or crew response is inferred.",
            "timeline": narrative(mode, side, bounds, peak),
        }
        if version == 2:
            context = conditions.draw(mode, rng)
            plan["context"] = context
            plan["assumptions"] = plan["assumptions"].replace(
                "a fixed departure", "a planned departure"
            )
            plan["id"] = (
                "variant-"
                + hashlib.sha256(
                    json.dumps([key, context], sort_keys=True).encode()
                ).hexdigest()[:16]
            )
        if mode == "split":
            compile_profile(plan)
        plans.append(plan)
        if len(plans) == count:
            return decisions, plans
    raise ValueError("Diversity budget exhausted")


def batch(dest: Path, count, seed, selection):
    decisions, plans = generate(evidence.read_index(), count, seed, selection)
    dest.mkdir(parents=True)
    save(dest / "decisions.json", decisions)
    with (dest / "plans.jsonl").open("w", encoding="utf8", newline="\n") as f:
        for plan in plans:
            print(json.dumps(plan, separators=(",", ":")), file=f)
    manifest = {
        "version": 2,
        "conditions": sha(Path(conditions.__file__)),
        "seed": seed,
        "selection": selection,
        "count": count,
        "modes": dict(Counter(p["mode"] for p in plans)),
        "index": sha(evidence.INDEX / "reports.jsonl"),
        "generator": sha(Path(__file__)),
        "plans": sha(dest / "plans.jsonl"),
        "decisions": sha(dest / "decisions.json"),
    }
    save(dest / "batch.json", manifest)
    return manifest


def load(dest):
    meta = json.loads((dest / "batch.json").read_bytes())
    version = meta["version"]
    if version not in (1, 2):
        raise ValueError("Unknown batch version")
    # Pre-package batches still have to reproduce every plan and decision.
    expected = (
        {"d5adc4788ad018230af5f6a7c84c439285c79a661f3b3166605c770ca5f986b8"}
        if version == 1
        else {
            sha(Path(__file__)),
            "0bc7a075fbad0fb7c74dee1dc20e42852bd2e6d0af998b8a687b73693cd185c3",
        }
    )
    if (
        (version == 2 and meta["conditions"] != sha(Path(conditions.__file__)))
        or meta["index"] != sha(evidence.INDEX / "reports.jsonl")
        or meta["generator"] not in expected
        or meta["plans"] != sha(dest / "plans.jsonl")
        or meta["decisions"] != sha(dest / "decisions.json")
    ):
        raise ValueError("Changed catalogue, generator or batch")
    decisions, plans = generate(
        evidence.read_index(),
        meta["count"],
        meta["seed"],
        meta["selection"],
        version=version,
    )
    if plans != [
        json.loads(s) for s in (dest / "plans.jsonl").read_bytes().splitlines()
    ] or decisions != json.loads((dest / "decisions.json").read_bytes()):
        raise ValueError("Reproduction failed")
    return plans
