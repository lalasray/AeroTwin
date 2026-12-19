"""Download UK AAIB catalogue metadata separately from offline experiments."""

import argparse
import hashlib
import json
import re
import urllib.request
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

from aerotwin.paths import CATALOG_DIR, RUNS

INDEX = CATALOG_DIR
API = (
    "https://www.gov.uk/api/search.json?filter_format=aaib_report"
    "&filter_aircraft_category=commercial-fixed-wing&count=500"
    "&fields=title,link,description,indexable_content,aircraft_type,date_of_occurrence,"
    "report_type,aircraft_category&start="
)
MODELS = re.compile(
    r"\b(?:airbus\s*)?a\s*[- ]?(220|300|310|318|319|320|321|330|340|350|380)(?!\d)"
    r"|\b(?:boeing\s*)?b?\s*(707|720|727|737|747|757|767|777|787)(?!\d)",
    re.IGNORECASE,
)
# These are mentions in indexed summaries, never findings of probable cause.
TOPICS = {
    "Air data": r"pitot|static ports?|unreliable (?:indicated )?air ?speed|air ?speed (?:indications?|discrepanc\w*|disagree\w*|on the primary)|erroneous air ?speed|ias disagree|air data computer",
    "Attitude and navigation": r"adiru|inertial reference|attitude (?:indicator|display)|gps|gnss|loss of position|navigation (?:display|system|error)",
    "Displays and automation": r"autopilot|auto-?thr(?:ust|ottle)|flight director|pfd|primary flight display|flight management|mode confusion",
    "Pressure and oxygen": r"decompression|pressurisation|pressurization|cabin (?:altitude|pressure)|oxygen masks?",
    "Smoke and fire": r"smoke|fumes?|fire|burning smell|odour",
    "Electrical": r"electrical|battery|generator|busbar|power supply",
    "Flight controls": r"rudder|elevator|aileron|flaps?|slats?|spoilers?|stabili[sz]er|flight controls?",
    "Propulsion": r"engines?|thrust revers|turbine|compressor|flameout",
    "Hydraulics": r"hydraulic\w*",
    "Gear and braking": r"landing gear|nose ?wheel|undercarriage|tyres?|brakes?|braking|wheel assembly",
    "Fuel": r"fuel|refuelling",
    "Weather": r"windshear|wind shear|crosswind|icing|thunderstorms?|turbulence|lightning|hail|microburst",
    "Wildlife": r"birds?|wildlife|insects?",
    "Runway events": r"runway (?:incursion|excursion|overrun)|overran|veered off|departed the (?:paved )?runway|wrong runway|tail ?(?:scrape|strike)|hard landing",
    "Traffic and separation": r"tcas|airprox|loss of separation|resolution advisory|near miss",
    "Contact and collision": r"collision|collided|struck|contact with|impacted",
    "Structure": r"wind(?:screen|shield)|fuselage|wing ?tip|cowling|door|structural",
}
PHASES = {
    "ground": r"parked|stand|pushback|taxi\w*",
    "departure": r"take[- ]?off|lift[- ]?off|rotation|climb\w*|departing",
    "cruise": r"cruis\w*|en[- ]?route",
    "descent": r"descen\w*",
    "approach": r"approach(?:es)?|go[- ]?around",
    "landing": r"landed|landing(?! gear)|touchdown|rollout",
}
CUES = {
    "temporary": r"intermittent\w*|temporar\w*|transient\w*|briefly|momentar\w*",
    "disagreement": r"discrepanc\w*|disagree\w*|inconsistent|differing",
    "unreliable": r"unreliable|erroneous|incorrect|spurious|misleading",
    "loss": r"loss of|lost|failed|failure|reading zero|blank",
    "warning": r"alert\w*|warning\w*|caution\w*",
    "return": r"returned|divert\w*",
    "rejected": r"reject\w*|aborted",
}
CURATED = {
    "AO-2015-107": (["Air data"], ["departure"], ["temporary", "disagreement"]),
    "200503722": (
        ["Attitude and navigation", "Displays and automation"],
        ["departure"],
        ["disagreement"],
    ),
    "AO-2014-042": (["Displays and automation"], ["departure"], ["loss"]),
    "AO-2017-113": (["Displays and automation"], ["descent"], []),
    "AO-2013-130": (["Displays and automation"], ["approach"], ["unreliable"]),
    "DCA09MA026": (["Propulsion", "Wildlife"], ["departure"], ["loss"]),
    "DCA13MA120": (["Displays and automation"], ["approach"], []),
}


def models(text):
    return sorted({"A" + a if a else "B" + b for a, b in MODELS.findall(text)})


def matches(table, text):
    return [
        k
        for k, v in table.items()
        if re.search(r"\b(?:" + v + r")\b", text, re.IGNORECASE)
    ]


def extract(r):
    if "commercial-fixed-wing" not in r["aircraft_category"] or not re.fullmatch(
        r"/aaib-reports/[a-z0-9-]+", r["link"]
    ):
        raise ValueError("Unexpected AAIB record")
    aircraft = models(r.get("aircraft_type", ""))
    if not aircraft:
        return None
    body = re.split(
        r"(?im)^\s*(?:download|glossary|read the report)\b",
        r.get("indexable_content", ""),
    )[0]
    text = " ".join((r.get("description", "") + " " + body).split())
    return {
        "agency": "AAIB",
        "url": "https://www.gov.uk" + r["link"],
        "date": date.fromisoformat(r["date_of_occurrence"]).isoformat(),
        "models": aircraft,
        "types": r["report_type"],
        "topics": matches(TOPICS, text),
        "phases": matches(PHASES, text),
        "cues": matches(CUES, text),
        "indexed_chars": len(text),
    }


def collect(cache, fetch=False):
    cache.mkdir(parents=True, exist_ok=True)
    seen = set()
    results = []
    sources = []
    total = None
    while total is None or len(seen) < total:
        path = cache / f"aaib-{len(seen)}.json"
        url = API + str(len(seen))
        if fetch:
            with urllib.request.urlopen(url, timeout=60) as response:
                raw = response.read()
            path.write_bytes(raw)
        raw = path.read_bytes()
        page = json.loads(raw)
        if total is None:
            total = page["total"]
        if (
            total != page["total"]
            or page["start"] != len(seen)
            or len(page["results"]) != min(500, total - len(seen))
            or not total
        ):
            raise ValueError("Incomplete or changing AAIB snapshot")
        sources.append({"url": url, "sha256": hashlib.sha256(raw).hexdigest()})
        for r in page["results"]:
            if r["link"] in seen:
                raise ValueError("Duplicate page, refresh the snapshot")
            seen.add(r["link"])
            item = extract(r)
            if item:
                results.append(item)
    for r in json.loads((CATALOG_DIR / "library.json").read_bytes()):
        topics, phases, cues = CURATED[r["id"]]
        results.append(
            {
                "agency": r["agency"],
                "url": r["url"],
                "date": r["date"],
                "models": models(r["aircraft"]),
                "types": ["curated"],
                "topics": topics,
                "phases": phases,
                "cues": cues,
                "ref": r["id"],
            }
        )
    if not any(x["agency"] == "AAIB" for x in results) or not all(
        x["models"] for x in results
    ):
        raise ValueError("Invalid aircraft selection")
    return sorted(results, key=lambda x: (x["date"], x["url"]), reverse=True), {
        "aaib_scanned": total,
        "pages": sources,
        "attribution": "Contains public sector information licensed under the Open Government Licence v3.0. UK AAIB via GOV.UK. Curated references credited separately in library.json.",
    }


def counts(items, key):
    return dict(Counter(value for i in items for value in i[key]).most_common())


def patterns(items):
    return {
        topic: {
            "reports": len(group),
            "phases": counts(group, "phases"),
            "cues": counts(group, "cues"),
            "co_mentions": {
                k: v for k, v in counts(group, "topics").items() if k != topic
            },
            "models": counts(group, "models"),
        }
        for topic in TOPICS
        if (group := [i for i in items if topic in i["topics"]])
    }


def read_index(root=INDEX):
    raw = (root / "reports.jsonl").read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != json.loads((root / "coverage.json").read_bytes())["index_sha256"]
    ):
        raise ValueError("Index digest mismatch")
    return [json.loads(line) for line in raw.splitlines()]


def build(cache, fetch, root=INDEX):
    items, meta = collect(cache, fetch)
    root.mkdir(exist_ok=True, parents=True)
    raw = "".join(
        json.dumps(x, ensure_ascii=True, separators=(",", ":")) + "\n" for x in items
    ).encode()
    meta.update(
        index_sha256=hashlib.sha256(raw).hexdigest(),
        snapshot_utc=datetime.fromtimestamp(
            (cache / "aaib-0.json").stat().st_mtime, UTC
        )
        .date()
        .isoformat(),
        reports=dict(Counter(x["agency"] for x in items)),
        unclassified=sum(not r["topics"] for r in items),
        date_range=[items[-1]["date"], items[0]["date"]],
        patterns=patterns(items),
    )
    (root / "reports.jsonl").write_bytes(raw)
    (root / "coverage.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    print(meta["reports"], "Unclassified", meta["unclassified"], meta["date_range"])
    print(counts(items, "topics"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fetch", action="store_true", help="Refresh from GOV.UK before indexing"
    )
    parser.add_argument("--cache", type=Path, default=RUNS / "sources")
    args = parser.parse_args()
    build(args.cache, args.fetch)
