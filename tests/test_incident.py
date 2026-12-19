import csv
import json
import shutil
from xml.etree import ElementTree

import pytest

from aerotwin.capture.incident import (
    CAMERAS,
    FRAME_SIZE,
    VIEWS,
    compile_profile,
    session,
    sha,
)
from aerotwin.lab import completed_flights
from aerotwin.paths import CONFIG_DIR, ROOT, WEB
from aerotwin.review import check, expected, library, load, verify
from aerotwin.telemetry.details import clock, parse


def test_profile():
    p = json.loads((CONFIG_DIR / "scenario.json").read_text())
    code = compile_profile(p)
    assert "@" not in code and "me.number == 0" in code
    assert 'setprop("/controls' not in code
    for bad in [
        {"peak_mps": "24;print(1)"},
        {"kind": "historic"},
        {"side": "right"},
        {"bounds_ms": [0, 4000, 1, 2, 3, 4]},
    ]:
        with pytest.raises(ValueError):
            compile_profile(p | bad)


def test_local():
    args = session(44000, ROOT, ROOT)
    assert {"--state=takeoff", "--airport=PHNL", "--runway=08R", "--wind=0@0"} <= set(
        args
    )
    assert "--httpd=127.0.0.1:44000" in args
    assert "--enable-terrasync" in args and "--aircraft=A320-200-CFM" in args
    assert not any(a.startswith("--proxy=") for a in args)


def test_camera_layout():
    xml = ElementTree.parse(VIEWS)
    assert xml.findtext(".//draw-mask/terrain") == "true"
    assert "--config=" + str(VIEWS) in session(44000, ROOT, ROOT)
    cameras = xml.findall(".//camera-group/camera")
    assert [c.findtext("name") for c in cameras] == list(CAMERAS)
    w, h = (n // 2 for n in FRAME_SIZE)
    for i, c in enumerate(cameras):
        viewport = [
            int(c.findtext("viewport/" + k)) for k in ("x", "y", "width", "height")
        ]
        assert viewport == [i % 2 * w, (1 - i // 2) * h, w, h]
    assert [float(c.findtext("view/heading-deg")) for c in cameras[2:]] == [83, -83]
    assert [float(c.findtext("view/x")) for c in cameras[2:]] == [-2.1, 2.1]


def test_sources():
    cases = library()
    assert {c["agency"] for c in cases} == {"NTSB", "ATSB"}
    assert len(cases) >= 7
    assert set(load(CONFIG_DIR / "scenario.json")["inspiration"]) < {
        c["id"] for c in cases
    }
    assert all(c["timeline"] and c["url"].startswith("https://") for c in cases)


def test_standalone_library():
    template = (WEB / "viewer.html.in").read_text(encoding="utf8")
    page = (WEB / "index.html").read_text(encoding="utf8")
    start, end = template.split("/*RECORDS*/")
    assert page.startswith(start) and page.endswith(end)
    assert json.loads(page[len(start) : -len(end)]) == {"cases": library(), "sim": None}


def test_profile_edges():
    plan = load(CONFIG_DIR / "scenario.json")
    assert [
        expected(t, plan) for t in [0, 35000, 38000, 41000, 52000, 55000, 58000, 68000]
    ] == [0, 0, 12, 24, 24, 12, 0, 0]


def test_invalid_readback():
    p = load(CONFIG_DIR / "scenario.json")
    row = {
        "left-raw": 0,
        "right-raw": 0,
        "left-shown": 0,
        "right-shown": 0,
        "left-ms": 1000,
        "right-ms": 1000,
        "now": 1000,
        "epoch": 1000,
        "gs": 7,
        "wow": 1,
        "pitch": 1,
        "roll": 0,
    }
    for defect in [
        {"left-ms": 700},
        {"right-shown": 8},
        {"gs": 0},
        {"now": float("nan")},
        {"epoch": 0},
    ]:
        with pytest.raises(ValueError):
            check(row | defect, 1000, p)


@pytest.fixture(scope="module")
def recording():
    recorded = max(
        completed_flights(), key=lambda p: p.stat().st_mtime_ns, default=None
    )
    if not recorded:
        pytest.skip("requires a verified local capture")
    evidence = verify(recorded)["summary"]
    assert evidence["frames"] > 0 and evidence["liftoff_ms"] > 0
    return recorded


@pytest.mark.parametrize(
    "corruption",
    [
        "missing",
        "changed",
        "truncated",
        "frozen",
        "gap",
        "parked",
        "no_liftoff",
        "drift",
        "static_camera",
        "startup_missing",
        "readings_truncated",
        "terrain_off",
        "wrong_camera",
        "altered_views",
    ],
)
def test_local_recording(tmp_path, corruption, recording):
    dest = tmp_path / "check"
    shutil.copytree(
        recording,
        dest,
        ignore=shutil.ignore_patterns(
            "*.log", "*.html", "*.csv", "*.mp4", "flight-log.txt"
        ),
    )
    sample = dest / "samples.jsonl"
    first = next(dest.glob("*.jpg"))
    if corruption in {"terrain_off", "wrong_camera"}:
        info = load(dest / "info.json")
        if corruption == "terrain_off":
            info["camera_end"]["terrain"] = False
        else:
            info["camera_start"]["views"][3] = "Left"
        (dest / "info.json").write_text(json.dumps(info))
    if corruption == "altered_views":
        (dest / "views.xml").write_text("<PropertyList/>")
    if corruption == "startup_missing":
        next(dest.glob("startup-*.jpg")).unlink()
    if corruption == "readings_truncated":
        with (dest / "properties.txt").open("ab") as out:
            out.write(b"T\t999999\t0\n")
    if corruption == "static_camera":
        manifest = dest / "frames.jsonl"
        frames = [json.loads(line) for line in manifest.read_text().splitlines()]
        for entry in frames:
            (dest / entry["file"]).write_bytes(first.read_bytes())
            entry["sha256"] = sha(first)
        manifest.write_text("\n".join(map(json.dumps, frames)))
    if corruption == "gap":
        frames = dest / "frames.jsonl"
        rows = frames.read_text().splitlines()
        frames.write_text("\n".join(rows[:1] + rows[len(rows) // 3 :]))
    if corruption in {"parked", "no_liftoff", "drift"}:
        records = [json.loads(line) for line in sample.read_text().splitlines()]
        for item in records:
            state = item["properties"]
            if corruption == "parked":
                state["lon"] = records[0]["properties"]["lon"]
                state["lat"] = records[0]["properties"]["lat"]
            elif corruption == "no_liftoff":
                state["wow"] = 1
            elif item["ms"] > 5000:
                state["lat"] += 0.001
        sample.write_text("\n".join(map(json.dumps, records)))
    if corruption == "missing":
        first.unlink()
    if corruption == "changed":
        first.write_bytes(b"corrupt")
    if corruption == "truncated":
        sample.write_text(sample.read_text().splitlines()[0])
    if corruption == "frozen":
        rows = sample.read_text().splitlines()
        rows[2] = rows[1]
        sample.write_text("\n".join(rows))
    with pytest.raises(ValueError):
        verify(dest)


def test_clock_and_partial_sample(tmp_path):
    assert clock(-567) == "-00:00.567"
    assert clock(61005) == "01:01.005"
    p = tmp_path / "incomplete.txt"
    p.write_text("T\t1000\t0\n")
    with pytest.raises(ValueError):
        parse(p)


def test_movie_timing(recording):
    movie = load(recording / "movie.json")
    summary = load(recording / "summary.json")
    assert sha(recording / "flight.mp4") == movie["video_sha256"]
    assert movie["timestamps_ms"][0] == 0
    assert movie["timestamps_ms"][-1] == summary["duration_ms"]
    assert len(movie["timestamps_ms"]) in {summary["frames"], summary["frames"] + 1}
    assert "Liftoff" in (recording / "timeline.srt").read_text(encoding="utf8")


def test_csv_coverage(recording):
    summary = load(recording / "summary.json")
    for file, key in [
        ("controls.csv", "control_paths"),
        ("readings.csv", "properties"),
    ]:
        with (recording / file).open(encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f)
            headers = next(reader)
            assert len(headers) == summary[key] + 2
            battery = headers.index("/controls/electrical/switches/bat-1")
            rows = 0
            states = set()
            for row in reader:
                assert len(row) == len(headers)
                assert int(row[0]) + summary["video_origin_ms"] == int(row[1])
                states.add(row[battery])
                rows += 1
            assert rows == summary["snapshot_count"] and {"0", "1"} <= states


def test_gear_trace(recording):
    from aerotwin.telemetry.details import check_gear, collect

    s = load(recording / "summary.json")
    d = collect(
        recording,
        s["video_origin_ms"],
        s["epoch_ms"],
        s["video_origin_ms"] + s["duration_ms"],
    )
    assert check_gear(d, s["video_liftoff_ms"]) == s["gear_retracted_ms"]
    i = d["names"].index("/gear/gear[1]/position-norm")
    for _, delta in d["samples"]:
        if i in delta:
            delta[i] = "1"
    with pytest.raises(ValueError):
        check_gear(d, s["video_liftoff_ms"])


def test_story_matches_state(recording):
    from aerotwin.telemetry.details import collect, selected

    s = load(recording / "summary.json")
    d = collect(
        recording,
        s["video_origin_ms"],
        s["epoch_ms"],
        s["video_origin_ms"] + s["duration_ms"],
    )
    off = selected(d, 0)
    on = selected(d, s["video_liftoff_ms"])
    for key in ["/engines/engine/running", "/engines/engine[1]/running"]:
        assert off(key) == "0" and on(key) == "1"
    assert on("/environment/temperature-degc") is not None
    assert clock(s["video_liftoff_ms"]) in (recording / "scenario.md").read_text(
        encoding="utf8"
    )


@pytest.mark.parametrize(
    ("online", "progress", "success"),
    [(True, [25, 50], True), (True, [25, 25], False), (False, [], False)],
)
def test_startup_allows_active_scenery_downloads(
    monkeypatch, online, progress, success
):
    from types import SimpleNamespace

    from aerotwin.capture import incident

    clock = [0.0]

    def sleep(dt):
        clock[0] += dt

    def read(_port, key):
        if key == "sim/signals/fdm-initialized":
            return clock[0] >= 2.5
        assert key == "sim/terrasync/downloaded-kbytes"
        return progress.pop(0)

    monkeypatch.setattr(
        incident, "time", SimpleNamespace(monotonic=lambda: clock[0], sleep=sleep)
    )
    monkeypatch.setattr(incident, "value", read)
    proc = SimpleNamespace(poll=lambda: None)
    if success:
        incident.wait_for_startup(proc, 123, "fg.log", online=online, timeout=1)
    else:
        with pytest.raises(RuntimeError, match="initialization failed"):
            incident.wait_for_startup(proc, 123, "fg.log", online=online, timeout=1)
    assert not progress
