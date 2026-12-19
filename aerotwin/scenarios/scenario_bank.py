"""Generate a balanced, reproducible collection of fictional plans. No simulation I/O."""

import argparse
import hashlib
import json
import random
from collections import Counter
from functools import cache, lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from aerotwin.capture import incident
from aerotwin.paths import CATALOG_DIR, ROOT, RUNS
from aerotwin.scenarios import conditions, evidence, generator, profiles, world
from aerotwin.scenarios.profiles import PHASES, PROFILES, SECONDARY

TOPICS = tuple(PROFILES)
AIRBUS = "A320-200-CFM"
BOEING = "777-300ER"
DEFAULT = RUNS / "studio" / "collection-world"
SIZE = 2000
SEED = 20261219
STYLES = {
    "Gradual": (
        "The indication develops progressively.",
        "The change reaches its strongest point.",
    ),
    "Abrupt": (
        "A sharp change interrupts the initial trend.",
        "The new indication holds.",
    ),
    "Recurring": (
        "The first indication subsides.",
        "The indication returns in a second episode.",
    ),
    "Fluctuating": (
        "The indication varies unevenly.",
        "A further fluctuation reaches the largest deviation.",
    ),
}
ENDS = {
    "Clears": "The cue returns to its prior state.",
    "Persists": "The cue is still present at the end of the window.",
    "Partial recovery": "The change diminishes but a residual indication remains.",
}
WEATHER = {
    "haze": "Haze",
    "rain": "Rain",
    "wind": "Changing headwind",
    "gusts": "Turbulence",
}
AIRPORTS = conditions.DESTINATIONS
FIELDS = (
    "profile",
    "aircraft",
    "phase",
    "style",
    "secondary",
    "sequence",
    "outcome",
    "strength",
    "side",
    "origin",
    "destination",
    "hour_hst",
    "weather",
    "visibility_m",
    "headwind_mps",
    "traffic",
    "onset_ms",
    "first_ms",
    "middle_ms",
    "last_ms",
)
NUMERIC = {
    "strength",
    "hour_hst",
    "visibility_m",
    "headwind_mps",
    "traffic",
    "onset_ms",
    "first_ms",
    "middle_ms",
    "last_ms",
}


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@lru_cache(maxsize=1)
def index():
    rows = evidence.read_index()
    if set(TOPICS) != set(evidence.TOPICS) or set(TOPICS) != set(SECONDARY):
        raise ValueError("Category definitions and evidence index differ")
    return rows


@cache
def refs(topic, model, phase, adapter):
    if adapter:
        return tuple(h["source"] for h in generator.retrieve(index(), adapter))
    tag = "A320" if model == AIRBUS else "B777"
    rows = [r for r in index() if topic in r["topics"]]
    if not rows:
        raise ValueError("Category has no source links")

    def rank(r):
        return (
            3 * (phase in r["phases"])
            + 2 * (tag in r["models"])
            + any(m.startswith(tag[0]) for m in r["models"])
        )

    return tuple(r["url"] for r in sorted(rows, key=rank, reverse=True)[:5])


def design(topic, seed, locks, *, local=False):
    if (
        not isinstance(topic, str)
        or topic not in PROFILES
        or type(seed) is not int
        or not 0 <= seed < 2**53
    ):
        raise ValueError("Choose a category and an integer seed between 0 and 2^53 - 1")
    if not isinstance(locks, dict) or set(locks) - set(FIELDS) - world.KEYS:
        raise ValueError("Unrecognized settings")
    local = local or "hour_hst" in locks
    requested = locks
    if not local:
        locks = {k: v for k, v in locks.items() if k not in world.KEYS}
    chosen = {}
    options = {}
    rng = random.Random(f"studio-v1/{topic}/{seed}")

    def pick(key, choices):
        choices = list(choices)
        options[key] = choices
        # Always consume one draw, even when locked.
        draw = rng.random()
        if not choices:
            raise ValueError("Conflicting settings for " + key)
        value = locks.get(key, choices[int(draw * len(choices))])
        if type(value) is not type(choices[0]) or value not in choices:
            raise ValueError("Incompatible setting for " + key.replace("_", " "))
        chosen[key] = value
        return value

    profiles = PROFILES[topic]
    name = pick("profile", [p.name for p in profiles])
    p = next(v for v in profiles if v.name == name)
    mode = p.adapter
    pick("aircraft", [AIRBUS] if mode else [AIRBUS, BOEING])
    pick("phase", [PHASES[k] for k in p.phases])
    pick("style", ["Gradual"] if mode == "split" else ["Recurring"] if mode else STYLES)
    if not mode:
        pick("secondary", SECONDARY[topic])
        pick("sequence", ("Precursor", "Simultaneous", "Delayed", "Late"))
    pick("outcome", ["Clears"] if mode else ENDS)
    if mode == "split":
        pick("strength", range(20, 31))
    elif mode == "intermittent":
        pick("strength", [*range(-18, -5), *range(6, 19)])
    elif not mode:
        pick("strength", range(1, 6))
    if mode:
        pick("side", ["left"] if mode == "split" else ["left", "right"])
    parallel = p.constraint == "parallel"
    origins = [o for o in conditions.FIELDS if not parallel or o != "PHNL"]
    if "destination" in locks and "origin" not in locks:
        origins = [o for o in origins if o != locks["destination"]]
    origin = pick("origin", origins)
    pick("destination", ["PHNL"] if parallel else [d for d in AIRPORTS if d != origin])
    pick("hour_hst", conditions.OPTIONS["hour_hst"])
    weather = pick(
        "weather",
        [WEATHER.get(p.constraint, "Fair")]
        if mode or p.constraint in WEATHER
        else ["Fair", "Haze", "Rain"],
    )
    pick(
        "visibility_m",
        {"Haze": (3000, 5000, 8000), "Rain": (4000, 6000, 10000)}.get(
            weather, conditions.OPTIONS["visibility_m"]
        ),
    )
    pick(
        "headwind_mps",
        (2, 3, 4) if p.constraint == "wind" else conditions.OPTIONS["headwind_mps"],
    )
    pick(
        "traffic",
        (1, 2)
        if p.constraint in ("parallel", "traffic")
        else conditions.OPTIONS["traffic"],
    )
    onset = pick(
        "onset_ms", range(35000, 43000, 500) if mode else range(5000, 61000, 1000)
    )
    first = pick(
        "first_ms", range(4000, 8500, 500) if mode else range(1000, 13000, 1000)
    )
    middle = pick(
        "middle_ms",
        range(5000, min(11000, 57000 - onset - first) + 1, 500)
        if mode
        else range(3000, 31000, 1000),
    )
    pick(
        "last_ms",
        range(4000, min(8000, 61000 - onset - first - middle) + 1, 500)
        if mode
        else range(2000, 15000, 1000),
    )
    if set(locks) - set(chosen):
        raise ValueError("A locked setting is unavailable for this profile")
    if not local:
        context, extra = world.environment(
            seed, chosen["aircraft"], p.constraint, requested
        )
        # Preserve the original random stream for event shapes and timings.
        for key in (*world.KEYS, "hour_hst"):
            chosen.pop(key, None)
            options.pop(key, None)
        chosen.update(context)
        options.update(extra)
    return p, chosen, options


def signature(v):
    # Exclude identity, start time, external context and aircraft from novelty.
    return tuple(
        v.get(k)
        for k in (
            "profile",
            "phase",
            "style",
            "secondary",
            "sequence",
            "outcome",
            "strength",
            "side",
            "first_ms",
            "middle_ms",
            "last_ms",
        )
    )


def create(topic, seed, locks=None, *, local=False):
    p, v, opts = design(topic, seed, {} if locks is None else locks, local=local)
    local = "hour_hst" in v
    mode = p.adapter
    a = v["onset_ms"]
    b = a + v["first_ms"]
    c = b + v["middle_ms"]
    d = c + v["last_ms"]
    end = 68000 if mode else d + 10000
    bounds = [0, a, b, c, d, end]
    plan_id = "at-" + digest([topic, v])[:20]
    if mode:
        if local:
            conditions.validate(mode, {name: v[name] for name in conditions.OPTIONS})
        timeline = generator.narrative(mode, v["side"], bounds, v.get("strength"))
    else:
        first, second = STYLES[v["style"]]
        timeline = [
            [
                0,
                f"Start the {v['phase']} observation window. Establish a baseline before the first cue.",
            ],
            [a, p.cue + "."],
            [b, first],
            [c, second + f" Planned cue intensity {v['strength']}/5."],
            [
                d,
                f"Compare the cue with {p.comparison[0].lower() + p.comparison[1:]}.",
            ],
            [end, ENDS[v["outcome"]]],
        ]
        extra = {"Precursor": a // 2, "Simultaneous": a, "Delayed": b, "Late": c}[
            v["sequence"]
        ]
        if extra < a:
            timeline.insert(1, [extra, v["secondary"] + "."])
        else:
            for event in timeline:
                if event[0] == extra:
                    event[1] += " " + v["secondary"] + "."
    sources = refs(topic, v["aircraft"], v["phase"], mode)
    plan = {
        "schema": "aerotwin.studio/1" if local else "aerotwin.studio/2",
        "id": plan_id,
        "kind": "fictional",
        "category": topic,
        "seed": seed,
        "settings": v,
        "comparison": p.comparison,
        "timeline": timeline,
        "clock": "roll" if mode else "phase window",
        "sources": list(sources[:3]),
        "source_scope": "Topic references only. All event details are synthetic.",
        "adapter": mode or None,
        "status": "plan",
    }
    if not local:
        plan["route"] = opts["route"]
        plan["clock_zone"] = "UTC"
    return plan, opts


def recording_preset(plan):
    """Apply a supported local departure while retaining the display episode."""
    v = plan["settings"]
    if not plan["adapter"] or create(plan["category"], plan["seed"], v)[0] != plan:
        raise ValueError("Choose a verified display profile")
    return create(
        plan["category"],
        plan["seed"],
        {k: value for k, value in v.items() if k not in world.KEYS and k != "hour_hst"},
        local=True,
    )


def executable(plan, *, readouts=False):
    """Recompile from the catalog. Free text and caller-supplied code cannot reach FlightGear."""
    p = create(plan["category"], plan["seed"], plan["settings"])[0]
    if plan != p or not p["adapter"]:
        raise ValueError("This plan cannot use the display simulator")
    v = p["settings"]
    mode = p["adapter"]
    local = "hour_hst" in v
    if not local and not readouts:
        raise ValueError(
            "Choose a FlightGear departure preset and confirm the recording"
        )
    hits = generator.retrieve(index(), mode)
    result = {
        "kind": "fictional",
        "id": p["id"],
        "aircraft": v["aircraft"],
        "mode": mode,
        "category": p["category"],
        "side": v["side"],
        "peak_mps": v.get("strength"),
        "bounds_ms": [t for t, _ in p["timeline"]],
        "inspiration": [h["reference"] for h in hits if h["reference"]],
        "scope": v["profile"],
        "rationale": " ".join(h["fact"] for h in hits),
        "assumptions": "Synthetic display exercise. The planned destination is outside the recorded departure.",
        "timeline": p["timeline"],
        "context": {k: v[k] for k in conditions.OPTIONS} if local else None,
    }
    if not local:
        # A display-only projection has no valid FlightGear departure context.
        return {k: result[k] for k in ("mode", "bounds_ms", "side", "peak_mps")}
    if mode == "split":
        incident.compile_profile(result)
    return result


def collection(topic, count, seed):
    if type(count) is not int or not 1 <= count <= SIZE:
        raise ValueError("Choose 1 to 2000 plans")
    profiles = PROFILES[topic]
    rng = random.Random(f"studio-sampling-v1/{seed}/{topic}")
    seen = set()
    for i in range(count):
        profile = profiles[i % len(profiles)]
        for _ in range(100):
            plan, _ = create(topic, rng.randrange(2**52), {"profile": profile.name})
            key = signature(plan["settings"])
            if key not in seen:
                seen.add(key)
                yield plan
                break
        else:
            raise ValueError("Could not obtain enough distinct event shapes")


def filename(topic):
    return topic.lower().replace(" ", "-") + ".jsonl"


def fingerprint():
    sources = (
        Path(world.__file__),
        CATALOG_DIR / "airports.json",
        Path(profiles.__file__),
        Path(__file__),
        Path(conditions.__file__),
        Path(generator.__file__),
        CATALOG_DIR / "reports.jsonl",
    )
    return {path.relative_to(ROOT).as_posix(): incident.sha(path) for path in sources}


def default_folder():
    """Keep earlier collections intact when the source layout or inputs change."""
    if DEFAULT.exists():
        inputs = fingerprint()
        if json.loads((DEFAULT / "manifest.json").read_bytes())["inputs"] != inputs:
            return DEFAULT.with_name("collection-" + digest(inputs)[:12])
    return DEFAULT


def build(dest=None, seed=SEED):
    """Write all categories to a fresh directory and only publish a complete build."""
    dest = default_folder() if dest is None else Path(dest)
    if dest.exists():
        raise FileExistsError("Choose a new collection folder")
    dest.parent.mkdir(exist_ok=True, parents=True)
    meta = {
        "seed": seed,
        "per_category": SIZE,
        "inputs": fingerprint(),
        "categories": {},
    }
    with TemporaryDirectory(dir=dest.parent) as work:
        folder = Path(work) / "bank"
        folder.mkdir()
        for topic in TOPICS:
            path = folder / filename(topic)
            totals = Counter()
            contexts = set()
            signatures = set()
            structures = set()
            with path.open("w", encoding="utf8", newline="\n") as f:
                for p in collection(topic, SIZE, seed):
                    v = p["settings"]
                    totals[v["profile"]] += 1
                    signatures.add(signature(v))
                    structures.add(signature(v)[:-3])
                    contexts.add(tuple(v[k] for k in sorted(world.KEYS | {"traffic"})))
                    print(json.dumps(p, separators=(",", ":")), file=f)
            if len(signatures) != SIZE or set(totals.values()) != {SIZE // 4}:
                raise ValueError("Unbalanced collection")
            meta["categories"][topic] = {
                "profiles": dict(totals),
                "distinct_shapes": len(signatures),
                "distinct_without_timing": len(structures),
                "contexts": len(contexts),
                "sha256": incident.sha(path),
            }
        incident.save(folder / "manifest.json", meta)
        folder.rename(dest)
    return meta


class Bank:
    def __init__(self, root=None):
        if root is None:
            root = default_folder()
        self.root = root
        manifest = json.loads((root / "manifest.json").read_bytes())
        if manifest["inputs"] != fingerprint() or set(manifest["categories"]) != set(
            TOPICS
        ):
            raise ValueError("Collection inputs changed. Build a new collection.")
        self.meta = manifest
        self.offsets = {}
        for topic in TOPICS:
            path = root / filename(topic)
            if incident.sha(path) != manifest["categories"][topic]["sha256"]:
                raise ValueError("Damaged category file")
            offsets = []
            with path.open("rb") as f:
                while True:
                    pos = f.tell()
                    if not f.readline():
                        break
                    offsets.append(pos)
            if len(offsets) != SIZE:
                raise ValueError("Incomplete collection")
            self.offsets[topic] = offsets

    def get(self, topic, number):
        if (
            type(number) is not int
            or number < 1
            or number > SIZE
            or topic not in TOPICS
        ):
            raise ValueError("Invalid selection")
        with (self.root / filename(topic)).open("rb") as f:
            f.seek(self.offsets[topic][number - 1])
            return json.loads(f.readline())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    print(json.dumps(build(args.output, args.seed), indent=2))
