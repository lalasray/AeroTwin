"""Counterfactual readouts at original FlightGear display update timestamps."""

import csv
import hashlib
import io
import math
import zipfile
from pathlib import Path

from aerotwin import review
from aerotwin.capture.incident import save, sha
from aerotwin.scenarios import generator

FIELDS = [
    "t_ms",
    "left_update_ms",
    "right_update_ms",
    "left_mps",
    "right_mps",
    "left_valid",
    "right_valid",
]


def source(flight):
    result = review.verify(flight)
    if result["summary"]["liftoff_ms"] >= 35000 or any(
        r[6] <= 20 or r[11] for r in result["rows"] if r[0] >= 35000
    ):
        raise ValueError("Reference lacks sustained climb")
    samples = review.lines(flight / "samples.jsonl")
    rows = []
    for row, s in zip(result["rows"], samples, strict=True):
        props = s["properties"]
        times = [props[side + "-ms"] - props["epoch"] for side in ("left", "right")]
        if any(t != int(t) for t in times):
            raise ValueError("Noninteger source time")
        rows.append((row[0], *map(int, times), row[3], row[4]))
    if rows[-1][0] < 68000:
        raise ValueError("Short reference")
    return rows


def value(t, raw, p):
    _, a, b, c, d, _ = p["bounds_ms"]
    if p["mode"] == "split":
        return raw + review.expected(t, p)
    if p["mode"] == "outage":
        return None if a <= t < b or c <= t < d else raw
    if p["mode"] == "intermittent":
        for start, stop, scale in ((a, b, 1), (c, d, 0.65)):
            if start <= t < stop:
                return raw + p["peak_mps"] * scale * (
                    1 - abs(2 * (t - start) / (stop - start) - 1)
                )
        return raw
    raise ValueError("Unknown display profile")


def sequence(rows, p):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FIELDS)
    i = ["left", "right"].index(p["side"])
    changed = []
    max_error = 0
    for now, l_time, r_time, l_raw, r_raw in rows:
        t = (l_time, r_time)[i]
        speeds = [l_raw, r_raw]
        raw = speeds[i]
        v = value(t, raw, p)
        if v is not None:
            if not math.isfinite(v) or v < 0:
                raise ValueError("Invalid speed")
            max_error = max(max_error, abs(v - raw))
        if v != raw:
            changed.append(t)
        speeds[i] = v
        writer.writerow(
            [
                now,
                l_time,
                r_time,
                *[f"{x:.6f}" if x is not None else "" for x in speeds],
                *[int(x is not None) for x in speeds],
            ]
        )
    _, a, b, c, d, _ = p["bounds_ms"]
    if (
        not any(a <= t < b for t in changed)
        or not any(c <= t < d for t in changed)
        or min(changed) < a
        or max(changed) >= d
    ):
        raise ValueError("Insufficient coverage of event")
    return buf.getvalue().encode(), {
        "first_changed_ms": changed[0],
        "last_changed_ms": changed[-1],
        "affected": len(changed),
        "peak_abs_offset_mps": None if p["mode"] == "outage" else round(max_error, 6),
    }


def simulate(dest: Path, flight: Path):
    plans = generator.load(dest)
    rows = source(flight)
    output = dest / "observations.zip"
    quality = []
    seen = set()
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for index, p in enumerate(plans):
            data, metrics = sequence(rows, p)
            digest = hashlib.sha256(data).hexdigest()
            if digest in seen:
                raise ValueError("Duplicate output sequence")
            seen.add(digest)
            member = f"{index:05d}.csv"
            archive.writestr(
                zipfile.ZipInfo(member), data, compress_type=zipfile.ZIP_DEFLATED
            )
            quality.append(
                {"member": member, "plan": p["id"], "sha256": digest, **metrics}
            )
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() or len(archive.namelist()) != len(plans):
            raise ValueError("Archive verification failed")
    save(dest / "labels.json", quality)
    meta = {
        "sequences": len(plans),
        "samples_each": len(rows),
        "fidelity": "F1 synthetic display readouts on one verified FlightGear roll and climb",
        "model": "Piecewise linear split, paired triangular excursions or paired invalid intervals. No dynamics feedback or new pixels.",
        "units": "Integer ms relative to roll trigger, scalar indicated speed in m/s. Empty field and valid=0 denote modeled unavailability.",
        "quality": "Native updates may repeat. No resampling. Each sequence has a unique digest. Labels are separate.",
        "reference": flight.name,
        "source_sha256": sha(flight / "samples.jsonl"),
        "recording_sha256": sha(flight / "recording.json"),
        "batch_sha256": sha(dest / "batch.json"),
        "labels_sha256": sha(dest / "labels.json"),
        "archive_sha256": sha(output),
        "code_sha256": sha(Path(__file__)),
    }
    save(dest / "simulation.json", meta)
    return meta
