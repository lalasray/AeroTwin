"""Verify observed display and image changes before building an offline viewer."""

import base64
import csv
import json
import math
from itertools import pairwise
from pathlib import Path
from statistics import median
from urllib.parse import urlparse

from PIL import Image, ImageChops, ImageStat

from incident import KT, PINS, ROOT, compile_profile, save, sha


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def library():
    cases = load(ROOT / "library.json")
    require(len({c["id"] for c in cases}) == len(cases), "Duplicate case")
    for c in cases:
        url = urlparse(c["url"])
        require(
            url.scheme == "https"
            and url.netloc
            == {"ATSB": "www.atsb.gov.au", "NTSB": "www.ntsb.gov"}[c["agency"]],
            "Unreviewed source",
        )
        require(
            c["id"].lower() in url.path.lower()
            and c["aircraft"].startswith(("Airbus A320", "Boeing 777"))
            and len(c["timeline"]) >= 5,
            "Invalid case",
        )
    return cases


def expected(t, plan):
    _, a, b, c, d, _ = plan["bounds_ms"]
    return max(0, min((t - a) / (b - a), 1, (d - t) / (d - c))) * plan["peak_mps"]


def check(r, epoch, plan):
    require(
        all(type(x) in (float, int) and math.isfinite(x) for x in r.values()),
        "Invalid property",
    )
    require(r["epoch"] == epoch and r["now"] == int(r["now"]), "Clock mismatch")
    for side in ("left", "right"):
        require(0 <= r["now"] - r[side + "-ms"] <= 250, "Stale instrument")
        delta = (r[side + "-shown"] - r[side + "-raw"]) * KT
        target = expected(r[side + "-ms"] - epoch, plan) if side == "left" else 0
        require(abs(delta - target) < 0.005, side + " indication mismatch")
    require(abs(r["gs"]) * KT < 0.5, "Aircraft moved during the ground test")
    return int(r["now"] - epoch)


def verify(dest):
    info = load(dest / "info.json")
    plan = load(dest / "scenario.json")
    compile_profile(plan)
    provenance = load(dest / "provenance.json")
    require(
        info["sim/aircraft"] == plan["aircraft"]
        and info["sim/flight-model"] == "jsb"
        and info["sim/version/flightgear"] == "2024.1.8",
        "Unexpected simulation",
    )
    require(
        provenance["build"] == PINS
        and provenance["profile_sha256"] == sha(dest / "scenario.json")
        and provenance["script_sha256"] == sha(ROOT / "display.nas"),
        "Unexpected inputs",
    )
    require(set(plan["inspiration"]) <= {c["id"] for c in library()}, "Unknown source")
    samples = lines(dest / "samples.jsonl")
    require(len(samples) > 1, "Missing telemetry")
    epoch = samples[0]["properties"]["epoch"]
    rows = []
    for s in samples:
        r = s["properties"]
        t = check(r, epoch, plan)
        require(t == s["ms"], "Incorrect timestamp")
        rows.append(
            [
                t,
                r["left-shown"] * KT,
                r["right-shown"] * KT,
                r["left-raw"] * KT,
                r["right-raw"] * KT,
                r["gs"] * KT,
                r["agl"] * 0.3048,
            ]
        )
    gaps = [b[0] - a[0] for a, b in pairwise(rows)]
    bounds = plan["bounds_ms"]
    require(
        0 <= rows[0][0] < 1000
        and bounds[-1] <= rows[-1][0] <= bounds[-1] + 1000
        and 0 < min(gaps) <= max(gaps) <= 1000,
        "Incomplete or unordered telemetry",
    )
    measured = [(t, abs(left - right)) for t, left, right, *_ in rows]
    crossings = [t for t, d in measured if d > 5]
    require(
        crossings and measured[0][1] < 1 and measured[-1][1] < 1,
        "Missing discrepancy or recovery",
    )
    frames = []
    regions = [[], [], []]
    last = -1
    for f in lines(dest / "frames.jsonl"):
        lo = check(f["before"], epoch, plan)
        hi = check(f["after"], epoch, plan)
        require(
            0 <= lo
            and last < lo <= hi <= lo + 2000
            and f["wall_ns"][1] >= f["wall_ns"][0],
            "Unbounded image time",
        )
        require(f["file"] == f"{lo:06d}.jpg", "Incorrect image name")
        p = dest / f["file"]
        require(
            p.is_file() and not p.is_symlink() and sha(p) == f["sha256"],
            "Missing or altered image",
        )
        with Image.open(p) as im:
            require(im.format == "JPEG" and im.size == (1280, 720), "Image format")
            for group, (a, b) in zip(
                regions, [bounds[:2], bounds[2:4], bounds[4:]], strict=True
            ):
                if lo >= a and hi <= b:
                    group.append(im.crop((430, 530, 457, 632)).convert("L"))
        frames.append([lo, hi, base64.b64encode(p.read_bytes()).decode("ascii")])
        last = lo
    starts = [0, *(lo for lo, _, _ in frames), bounds[-1]]
    require(
        max(b - a for a, b in pairwise(starts)) <= 3000,
        "Missing interval in the image timeline",
    )
    require(
        all(len(g) >= 2 for g in regions),
        "Missing baseline, maximum or recovery images",
    )
    require(
        all(
            any(a <= lo <= hi <= b for lo, hi, _ in frames) for a, b in pairwise(bounds)
        ),
        "Missing visual phase",
    )

    def distance(group):
        return median(
            ImageStat.Stat(ImageChops.difference(regions[0][0], img)).mean[0]
            for img in group
        )

    changed, restored = distance(regions[1]), distance(regions[2])
    require(
        changed > 3 and restored < changed / 2,
        "Speed tape change or return unconfirmed",
    )
    summary = {
        "samples": len(rows),
        "frames": len(frames),
        "max_gap_ms": max(gaps),
        "max_frame_bracket_ms": max(h - l for l, h, _ in frames),
        "peak_split_mps": max(d for t, d in measured),
        "first_above_5_ms": crossings[0],
        "last_above_5_ms": crossings[-1],
        "peak_pixel_change": changed,
        "final_pixel_change": restored,
        "epoch_ms": epoch,
        "renderer": info["sim/rendering/gl-renderer"],
    }
    return {"plan": plan, "summary": summary, "rows": rows, "frames": frames}


def report(dest=None):
    cases = library()
    result = verify(dest) if dest else None
    template = (ROOT / "viewer.html.in").read_text(encoding="utf8")
    data = json.dumps(
        {"cases": cases, "sim": result}, allow_nan=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    if result:
        with (dest / "telemetry.csv").open("w", newline="", encoding="utf8") as out:
            w = csv.writer(out)
            w.writerow(
                [
                    "t_ms",
                    "left_input_mps",
                    "right_input_mps",
                    "left_source_mps",
                    "right_source_mps",
                    "groundspeed_mps",
                    "height_agl_m",
                ]
            )
            w.writerows(result["rows"])
        save(dest / "summary.json", result["summary"])
        print(result["summary"])
    target = dest / "Incidents.html" if dest else ROOT / "index.html"
    target.write_text(
        template.replace("/*RECORDS*/", data), encoding="utf8", newline="\n"
    )
    return target


if __name__ == "__main__":
    import sys

    print(report(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
