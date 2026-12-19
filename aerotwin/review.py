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

from aerotwin.capture.incident import (
    CAMERAS,
    FRAME_SIZE,
    KT,
    PINS,
    VIEWS,
    compile_profile,
    recording_hashes,
    save,
    scene_inputs,
    sha,
)
from aerotwin.capture.movie import encode
from aerotwin.paths import CATALOG_DIR, FLIGHTGEAR, WEB
from aerotwin.scenarios import conditions
from aerotwin.telemetry import details, sensors


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def library():
    cases = load(CATALOG_DIR / "library.json")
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
    require(0 < r["gs"] * KT < 165 and r.get("wow") in (0, 1), "Invalid motion")
    require(abs(r["roll"]) < 15 and -5 < r["pitch"] < 22, "Unexpected attitude")
    return int(r["now"] - epoch)


def verify_scene(c, info, samples):
    start = info["roll_conditions"]
    end = info["end_conditions"]
    expected_hour = conditions.utc(c).hour
    for state in (start, end):
        hour, minute, sec = map(int, state["sim/time/gmt-string"].split(":"))
        require(
            ((hour - expected_hour) * 3600 + 60 * minute + sec) % 86400 < 600,
            "Unexpected scene clock",
        )
    # Check the boundary layer at roll. The environment may evolve in climb.
    speed = start["environment/wind-speed-kt"] * KT
    require(abs(speed - c["headwind_mps"]) < 0.1, "Unexpected surface wind")
    if speed > 0.1:
        require(
            abs(
                start["environment/wind-from-heading-deg"]
                - conditions.FIELDS[c["origin"]][3]
            )
            < 1,
            "Unexpected wind heading",
        )
    require(
        abs(start["environment/visibility-m"] - c["visibility_m"]) < 100,
        "Unexpected visibility",
    )
    for sample in samples:
        state = sample["properties"]
        require(
            sum(k.endswith("-registered") for k in state) == c["traffic"],
            "Unexpected traffic",
        )
        for index in range(c["traffic"]):
            prefix = f"bg{index}-"
            require(
                state[prefix + "registered"] == 1
                and abs(state["now"] - state[prefix + "ms"]) < 1000,
                "Missing background model or stale track",
            )
    for i in range(c["traffic"]):
        a, b = [s["properties"] for s in (samples[0], samples[-1])]
        prefix = f"bg{i}-"
        distance = 6371000 * math.hypot(
            math.radians(a[prefix + "lat"] - b[prefix + "lat"]),
            math.radians(a[prefix + "lon"] - b[prefix + "lon"])
            * math.cos(math.radians(a[prefix + "lat"])),
        )
        duration = (b[prefix + "ms"] - a[prefix + "ms"]) / 1000
        require(
            duration > 0 and abs(distance / duration - (119 + 8 * i)) < 1,
            "Background motion mismatch",
        )
    return {
        "gmt_at_roll": start["sim/time/gmt-string"],
        "surface_wind_mps": speed,
        "visibility_m": start["environment/visibility-m"],
        "moving_models": c["traffic"],
        "planned_destination": c["destination"],
        "route_manager_destination": start[
            "autopilot/route-manager/destination/airport"
        ],
    }


def motion(rows, onset, origin="PHNL"):
    # Resolve the local tangent plane along and across the selected runway.
    _, lat0, lon0, heading, limit = conditions.FIELDS[origin]
    angle = math.radians(heading)

    def along(r):
        return r[12] * math.sin(angle) + r[13] * math.cos(angle)

    def across(e, n):
        return e * math.cos(angle) - n * math.sin(angle)

    radius = 6371000
    lat, lon = rows[0][7:9]
    e0 = (lon - math.radians(lon0)) * radius * math.cos(lat)
    n0 = (lat - math.radians(lat0)) * radius
    require(
        math.hypot(e0, n0) < 110 and abs(across(e0, n0)) < 17,
        "Unexpected start",
    )
    for r in rows:
        east = (r[8] - lon) * radius * math.cos(lat)
        north = (r[7] - lat) * radius
        r.extend([east, north])
    require(rows[0][11] == 1 and rows[0][5] < 15, "Missing runway roll")
    airborne = next((r for r in rows if r[11] == 0), None)
    require(
        airborne and 10000 < airborne[0] < onset and 0 < along(airborne) < limit,
        "Missing liftoff before discrepancy",
    )
    require(all(r[11] == 0 for r in rows if r[0] >= airborne[0]), "Lost airborne state")
    drift = max(abs(across(r[12], r[13])) for r in rows if r[11])
    require(drift < 18, "Excessive runway drift")
    require(
        all(
            r[11] == 0 and r[6] > 20 and r[5] > 55 and r[4] > 50
            for r in rows
            if r[0] >= onset
        ),
        "Missing sustained flight",
    )
    require(
        rows[-1][6] > 150 and along(rows[-1]) > 3000, "Insufficient climb or travel"
    )
    for a, b in pairwise(rows):
        travel = math.hypot(b[12] - a[12], b[13] - a[13])
        expected_m = (a[5] + b[5]) * (b[0] - a[0]) / 2000
        require(
            abs(travel - expected_m) < 1.5 + 0.15 * expected_m,
            "Position inconsistent with speed",
        )
    return {
        "liftoff_ms": airborne[0],
        "east_m": rows[-1][12],
        "north_m": rows[-1][13],
        "along_runway_m": along(rows[-1]),
        "final_agl_m": rows[-1][6],
        "max_runway_drift_m": drift,
    }


NIGHT_LUMA = [round(255 * math.log1p(x) / math.log(256)) for x in range(256)]


def camera_tiles(im, night=False):
    require(im.size == FRAME_SIZE, "Incorrect four-camera dimensions")
    w, h = (n // 2 for n in FRAME_SIZE)
    tiles = []
    for i, name in enumerate(CAMERAS):
        x, y = i % 2 * w, i // 2 * h
        tile = im.crop((x, y, x + w, y + h)).convert("L").resize((100, 56))
        if night:
            # Contrast diagnostics only. Keep all recorded pixels unchanged.
            tile = tile.point(NIGHT_LUMA)
        require(ImageStat.Stat(tile).stddev[0] > 5, f"{name} camera blank")
        for other in tiles:
            require(difference(other, tile) > 2, "Repeated camera tile")
        tiles.append(tile)
    return tiles


def difference(a, b):
    return ImageStat.Stat(ImageChops.difference(a, b)).mean[0]


def verify(dest):
    info = load(dest / "info.json")
    camera_state = {"terrain": True, "views": list(CAMERAS)}
    require(
        info.get("camera_start") == info.get("camera_end") == camera_state,
        "Missing camera group or terrain disabled",
    )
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
        and provenance["script_sha256"] == sha(FLIGHTGEAR / "display.nas")
        and provenance.get("driver_sha256") == sha(FLIGHTGEAR / "departure.nas")
        and provenance.get("recorder_sha256") == sha(FLIGHTGEAR / "recorder.nas")
        and provenance.get("views_sha256") == sha(dest / "views.xml") == sha(VIEWS),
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
                math.radians(r["lat"]),
                math.radians(r["lon"]),
                math.radians(r["pitch"]),
                math.radians(r["roll"]),
                r["wow"],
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
    c = plan.get("context")
    flight = motion(rows, bounds[1], c["origin"] if c else "PHNL")
    night = bool(c and c["hour_hst"] >= 19)
    flight["camera_metric"] = "log1p luma" if night else "luma"
    flight["departure"] = conditions.departure(c)
    if c:
        require(provenance.get("scene") == scene_inputs(), "Scene source changed")
        flight["conditions"] = verify_scene(c, info, samples)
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
            require(im.format == "JPEG", "Image format")
            tiles = camera_tiles(im, night)
            for group, (a, b) in zip(
                regions, [bounds[:2], bounds[2:4], bounds[4:]], strict=True
            ):
                if lo >= a and hi <= b:
                    group.append(tiles)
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

    changes = {}
    for i, name in enumerate(CAMERAS):
        values = [
            median(difference(regions[0][0][i], imgs[i]) for imgs in group)
            for group in regions[1:]
        ]
        require(min(values) > 2, f"{name} camera motion unconfirmed")
        changes[name] = {"split": values[0], "recovery": values[1]}
    summary = {
        "samples": len(rows),
        "frames": len(frames),
        "max_gap_ms": max(gaps),
        "max_frame_bracket_ms": max(h - l for l, h, _ in frames),
        "peak_split_mps": max(d for t, d in measured),
        "first_above_5_ms": crossings[0],
        "last_above_5_ms": crossings[-1],
        **flight,
        "terrain": info["camera_end"]["terrain"],
        "camera_changes": changes,
        "epoch_ms": epoch,
        "renderer": info["sim/rendering/gl-renderer"],
    }
    startup = lines(dest / "startup.jsonl")
    require(
        startup and startup[0]["start_ms"] < samples[0]["properties"]["setup-ms"],
        "Missing pre-start images",
    )
    origin = startup[0]["start_ms"]
    early = []
    points = []
    for f in startup:
        lo, hi = f["start_ms"], f["end_ms"]
        require(
            origin <= lo < epoch
            and lo <= hi <= lo + 5000
            and (not early or early[-1][0] < lo - origin <= early[-1][0] + 6000),
            "Startup image gap",
        )
        require(f["file"] == f"startup-{lo:06d}.jpg", "Invalid startup image name")
        path = dest / f["file"]
        require(
            path.is_file() and not path.is_symlink() and sha(path) == f["sha256"],
            "Missing startup image",
        )
        with Image.open(path) as im:
            require(im.format == "JPEG", "Startup image type")
            camera_tiles(im, night)
        early.append(
            [
                lo - origin,
                hi - origin,
                base64.b64encode(path.read_bytes()).decode("ascii"),
            ]
        )
        points.append((lo - origin, path.name))
    shift = epoch - origin
    require(0 < shift + frames[0][0] - early[-1][0] <= 6000, "Startup to roll gap")
    stop = epoch + max(frames[-1][1], rows[-1][0])
    signals = details.collect(dest, origin, epoch, stop)
    points.extend((lo + shift, f"{lo:06d}.jpg") for lo, _, _ in frames)
    frames = early + [[lo + shift, hi + shift, img] for lo, hi, img in frames]
    summary.update(
        frames=len(frames),
        startup_frames=len(early),
        max_frame_bracket_ms=max(b - a for a, b, _ in frames),
        max_image_gap_ms=max(b[0] - a[0] for a, b in pairwise(frames)),
        properties=len(signals["names"]),
        control_paths=signals["control_count"],
        snapshot_count=len(signals["samples"]),
        video_origin_ms=origin,
        video_liftoff_ms=shift + flight["liftoff_ms"],
        duration_ms=stop - origin,
    )
    require(
        load(dest / "recording.json") == recording_hashes(dest), "Raw recording changed"
    )
    summary["gear_retracted_ms"] = details.check_gear(
        signals, summary["video_liftoff_ms"]
    )
    events = details.narrative(signals, summary, rows, bounds)
    return {
        "plan": plan,
        "summary": summary,
        "rows": rows,
        "frames": frames,
        "signals": signals,
        "events": events,
        "points": points,
    }


def report(dest=None):
    cases = library()
    result = verify(dest) if dest else None
    if result:
        signals = result["signals"]
        result["sensors"] = sensors.export(dest, signals, load(sensors.CONFIG))
        details.exports(dest, signals)
        details.flight_log(
            dest, signals, result["events"], result["summary"]["departure"]
        )
        details.write_story(dest, result["events"], signals, result["summary"])
        encode(dest, result.pop("points"), signals["duration_ms"])
    template = (WEB / "viewer.html.in").read_text(encoding="utf8")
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
                    "latitude_rad",
                    "longitude_rad",
                    "pitch_rad",
                    "roll_rad",
                    "main_gear_weight_on_wheels",
                    "east_m",
                    "north_m",
                ]
            )
            w.writerows(result["rows"])
        save(dest / "summary.json", result["summary"])
        print(result["summary"])
    target = dest / "Incidents.html" if dest else WEB / "index.html"
    target.write_text(
        template.replace("/*RECORDS*/", data), encoding="utf8", newline="\n"
    )
    return target


if __name__ == "__main__":
    import sys

    print(report(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
