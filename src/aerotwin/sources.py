"""Minimal coded-field import. Reports never enter prompts or public artifacts."""

import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from .aircraft import ROOT
from .config import digest
from .orchestrator import read, save

KEYS = {"ntsb": ["EventId", "ev_id", "Event.Id"], "asrs": ["ACN", "ACN Number"]}
CATEGORIES = {
    "ntsb": ["OccurrenceCategory", "Occurrence Category", "Occurrence.Code"],
    "asrs": ["Anomaly", "Anomaly Type"],
}
MAPPING = {
    "TURB": "atmospheric_disturbance",
    "TURBULENCE": "atmospheric_disturbance",
    "TURBULENCE ENCOUNTER": "atmospheric_disturbance",
    "ALTIMETER MALFUNCTION": "instrument_discrepancy",
    "SCF-PP": "propulsion",
    "FUEL": "fuel",
}
FAMILIES = {
    "atmospheric_disturbance": "vertical_wind",
    "instrument_discrepancy": "instrument_offset",
}
TERMS = {
    "ntsb": "https://www.ntsb.gov/safety/data/pages/Data_Stats.aspx",
    "asrs": "https://asrs.arc.nasa.gov/search/dbol/aboutdata.html",
}


def select(row, keys):
    for key in keys:
        if key in row:
            return str(row[key] or "").strip()
    raise ValueError("expected coded column: " + "/".join(keys))


def ingest(source, path, approved=False, root=Path("data")):
    if approved and path.resolve().is_relative_to(ROOT / "tests"):
        raise ValueError("fixture cannot serve as public evidence")
    if path.stat().st_size > 32_000_000 or path.suffix.lower() not in (".csv", ".json"):
        raise ValueError("expected CSV or JSON up to 32 MB")
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    text = data.decode("utf-8-sig")
    rows = (
        json.loads(text)
        if path.suffix.lower() == ".json"
        else list(csv.DictReader(io.StringIO(text)))
    )
    if (
        not isinstance(rows, list)
        or not rows
        or not all(isinstance(r, dict) for r in rows)
    ):
        raise ValueError("expected nonempty export rows")
    records = {}
    duplicates = 0
    for row in rows:
        key = select(row, KEYS[source])
        if not key:
            raise ValueError("missing record key")
        code = select(row, CATEGORIES[source]).upper()
        category = MAPPING.get(code, "unknown")
        token = digest([source, key])
        if token in records:
            duplicates += 1
            if records[token]["broad_event_category"] != category:
                records[token].update(
                    broad_event_category="conflicting", mapping_confidence="review"
                )
            continue
        phase = row.get("Flight Phase", "")
        phase = (
            phase.lower()
            if isinstance(phase, str)
            and phase.lower() in ("climb", "cruise", "descent", "landing")
            else "unknown"
        )
        records[token] = dict(
            source_id=source,
            source_record_key=token,
            source_snapshot_sha256=sha,
            broad_event_category=category,
            reported_flight_phase_category=phase,
            reported_aircraft_class="unknown",
            environment_category="unknown",
            broad_contributing_factor_tags=[],
            report_status="unknown",
            mapping_confidence="exact_code" if code in MAPPING else "review",
            evidence_reference=sha,
            missingness_flags=[
                k
                for k, v in {
                    "phase": phase == "unknown",
                    "category": not code,
                    "aircraft": True,
                    "environment": True,
                }.items()
                if v
            ],
            terms_reference=TERMS[source],
        )
    raw = root / "raw" / (sha + path.suffix.lower())
    raw.parent.mkdir(parents=True, exist_ok=True)
    if not raw.exists():
        raw.write_bytes(data)
        raw.chmod(0o444)
    if hashlib.sha256(raw.read_bytes()).hexdigest() != sha:
        raise ValueError("snapshot mismatch")
    info = dict(
        source=source,
        sha256=sha,
        terms=TERMS[source],
        path=raw.as_posix(),
        approved=approved,
        scope="approved local export" if approved else "F0",
        redistribution=False,
        mapping_version=1,
        counts=dict(Counter(r["broad_event_category"] for r in records.values())),
        duplicates=duplicates,
        missing=dict(
            Counter(k for r in records.values() for k in r["missingness_flags"])
        ),
        review=[
            k for k, r in records.items() if r["broad_event_category"] not in FAMILIES
        ],
    )
    out = root / "normalized" / (source + "-" + sha + ".json")
    out.parent.mkdir(exist_ok=True)
    save(out, dict(manifest=info, records=list(records.values())))
    return info


def catalog(sources, out):
    entries = []
    for p in sorted(sources.glob("*.json")):
        info = read(p)["manifest"]
        for cat, count in info["counts"].items():
            entries.append(
                dict(
                    category=cat,
                    count=count,
                    family=FAMILIES.get(cat),
                    snapshot=info["sha256"],
                    eligible=info["approved"] and cat in FAMILIES,
                    scope=info["scope"],
                )
            )
    out.mkdir(parents=True, exist_ok=True)
    result = dict(
        version=1, entries=entries, taxonomy=read(ROOT / "data/source_manifest.json")
    )
    save(out / "catalog.json", result)
    return result
