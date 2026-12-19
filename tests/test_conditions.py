import pytest

from aerotwin import review
from aerotwin.capture import incident
from aerotwin.lab import completed_flights
from aerotwin.paths import ROOT
from aerotwin.scenarios import conditions as c
from aerotwin.scenarios import evidence
from aerotwin.scenarios import generator as g


def test_environment_independent():
    rows = evidence.read_index()
    plans = g.generate(rows, 500, 6)[1]
    original = g.generate(rows, 500, 6, version=1)[1]
    for key in c.OPTIONS:
        assert {p["context"][key] for p in plans} == set(c.OPTIONS[key])
    for p, q in zip(plans, original, strict=True):
        c.validate(p["mode"], p["context"])
        assert p["bounds_ms"] == q["bounds_ms"] and p["peak_mps"] == q["peak_mps"]
        assert p["context"]["origin"] != p["context"]["destination"]
    assert plans == g.generate(rows, 500, 6)[1]


def test_locks(monkeypatch):
    monkeypatch.setitem(c.LOCKS, "split", {"destination": "PHNL", "headwind_mps": 3})
    rng = c.streams(g.stream, 17)
    for _ in range(100):
        result = c.draw("split", rng)
        assert result["origin"] != "PHNL" and result["headwind_mps"] == 3
    for edit in (
        {"origin": "PHNL"},
        {"headwind_mps": 1},
        {"traffic": True},
        {"traffic": 3},
        {"extra": 0},
    ):
        with pytest.raises(ValueError):
            c.validate("split", result | edit)


def test_offline_adapter():
    for seed in range(12):
        plan = g.generate(evidence.read_index(), 1, seed)[1][0]
        context = plan["context"]
        args = incident.session(44444, ROOT, ROOT, plan, online=False)
        for prefix in (
            "--airport=",
            "--runway=",
            "--wind=",
            "--visibility=",
            "--start-date-gmt=",
        ):
            assert sum(s.startswith(prefix) for s in args) == 1
        assert "--disable-real-weather-fetch" in args and "--disable-ai-traffic" in args
        assert "--disable-terrasync" in args and "--timeofday=noon" not in args
        assert "--airport=" + context["origin"] in args
        assert "@" not in incident.background(context)
    with pytest.raises(ValueError):
        incident.compile_profile(
            plan | {"context": context | {"origin": "--enable-terrasync"}}
        )


def test_rendered_scene():
    candidates = [
        d
        for d in completed_flights()
        if review.load(d / "scenario.json").get("context", {}).get("traffic")
    ]
    if not candidates:
        pytest.skip("Requires a completed randomized flight with traffic")
    for d in candidates:
        cxt = review.load(d / "scenario.json")["context"]
        info = review.load(d / "info.json")
        samples = review.lines(d / "samples.jsonl")
        result = review.verify_scene(cxt, info, samples)
        assert result["moving_models"] == cxt["traffic"]
        for field, value in (
            ("visibility_m", 1),
            ("headwind_mps", 9),
            ("traffic", 0),
            ("hour_hst", (cxt["hour_hst"] + 1) % 24),
        ):
            with pytest.raises(ValueError):
                review.verify_scene(cxt | {field: value}, info, samples)
        samples[0]["properties"]["bg0-registered"] = 0
        with pytest.raises(ValueError):
            review.verify_scene(cxt, info, samples)


def test_night_camera_integrity():
    from PIL import Image

    for brightness in (0, 5, 255):
        with pytest.raises(ValueError, match="blank"):
            review.camera_tiles(
                Image.new("L", incident.FRAME_SIZE, brightness), night=True
            )
