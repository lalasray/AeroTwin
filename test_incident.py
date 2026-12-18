import json
import shutil
from xml.etree import ElementTree

import pytest

from incident import CAMERAS, FRAME_SIZE, ROOT, VIEWS, compile_profile, session, sha
from lab import completed_flights
from review import check, expected, library, load, verify


def test_profile():
    p = json.loads((ROOT / "scenario.json").read_text())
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
    assert "--disable-terrasync" in args and "--aircraft=A320-200-CFM" in args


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
    assert set(load(ROOT / "scenario.json")["inspiration"]) < {c["id"] for c in cases}
    assert all(c["timeline"] and c["url"].startswith("https://") for c in cases)


def test_standalone_library():
    template = (ROOT / "viewer.html.in").read_text(encoding="utf8")
    page = (ROOT / "index.html").read_text(encoding="utf8")
    start, end = template.split("/*RECORDS*/")
    assert page.startswith(start) and page.endswith(end)
    assert json.loads(page[len(start) : -len(end)]) == {"cases": library(), "sim": None}


def test_profile_edges():
    plan = load(ROOT / "scenario.json")
    assert [
        expected(t, plan) for t in [0, 35000, 38000, 41000, 52000, 55000, 58000, 68000]
    ] == [0, 0, 12, 24, 24, 12, 0, 0]


def test_invalid_readback():
    p = load(ROOT / "scenario.json")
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
        "terrain_off",
        "wrong_camera",
        "altered_views",
    ],
)
def test_local_recording(tmp_path, corruption, recording):
    dest = tmp_path / "check"
    shutil.copytree(recording, dest, ignore=shutil.ignore_patterns("*.log", "*.html"))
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
