import json
import shutil

import pytest

from incident import ROOT, compile_profile, session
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
    assert "--httpd=127.0.0.1:44000" in args
    assert "--disable-terrasync" in args and "--aircraft=A320-200-CFM" in args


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
        expected(t, plan) for t in [0, 8000, 11000, 14000, 25000, 28000, 31000, 41000]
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
        "gs": 0,
    }
    for defect in [
        {"left-ms": 700},
        {"right-shown": 8},
        {"gs": 7},
        {"now": float("nan")},
        {"epoch": 0},
    ]:
        with pytest.raises(ValueError):
            check(row | defect, 1000, p)


@pytest.mark.parametrize(
    "corruption", ["missing", "changed", "truncated", "frozen", "gap"]
)
def test_local_recording(tmp_path, corruption):
    recorded = next((m.parent for m in (ROOT / "runs").glob("*/summary.json")), None)
    if not recorded:
        pytest.skip("requires a verified local capture")
    dest = tmp_path / "check"
    shutil.copytree(recorded, dest, ignore=shutil.ignore_patterns("*.log", "*.html"))
    assert verify(dest)["summary"]["frames"] > 0
    sample = dest / "samples.jsonl"
    first = next(dest.glob("*.jpg"))
    if corruption == "gap":
        frames = dest / "frames.jsonl"
        rows = frames.read_text().splitlines()
        frames.write_text("\n".join(rows[:1] + rows[5:]))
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
