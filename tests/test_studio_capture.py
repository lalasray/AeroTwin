import json
from pathlib import Path
from xml.etree import ElementTree

import pytest

from aerotwin.capture import capture_effects
from aerotwin.capture import studio_capture as capture
from aerotwin.paths import ROOT
from aerotwin.scenarios import encounters
from aerotwin.scenarios import scenario_bank as bank
from aerotwin.scenarios.profiles import PROFILES

FIELD = {
    "lat": 21.325,
    "lon": -157.94,
    "heading": 90.0,
    "code": "PHNL",
    "elevation": 4,
    "runway": "08L",
}


def test_every_profile_compiles_for_each_allowed_aircraft():
    seen = set()
    for category, profiles in PROFILES.items():
        for p in profiles:
            for model in [bank.AIRBUS] if p.adapter else [bank.AIRBUS, bank.BOEING]:
                plan, _ = bank.create(
                    category, 5513, {"profile": p.name, "aircraft": model}
                )
                v = plan["settings"]
                branch = (
                    encounters.simulate(plan) if encounters.supported(plan) else None
                )
                native = (
                    model == bank.AIRBUS and v["phase"] == "departure" and not branch
                )
                xml, length, n = capture.driver(
                    plan, FIELD, branch, native, "record.txt"
                )
                assert "pmStep" not in xml
                assert capture.pilot.supported(plan)
                enabled, _, _ = capture.driver(
                    plan, FIELD, branch, native, "record.txt", True
                )
                assert "crewStep(now);" in enabled and "@" not in enabled
                assert f"var pmNative={int(native)};" in enabled
                assert f"var pmBoeing={int(model == bank.BOEING)};" in enabled
                assert ElementTree.fromstring(enabled).findtext("nasal/atStudio/script")
                assert length > 0 and "@" not in xml
                assert n == (
                    len(branch["scene"]["actors"]) - 1 if branch else v["traffic"]
                )
                assert ElementTree.fromstring(xml).findtext("nasal/atStudio/script")
                assert p.cue not in xml
                assert capture.capability(plan)
                if not branch and not plan["adapter"] and category != "Weather":
                    spec = capture_effects.specification(v)
                    assert spec and capture_effects.compile_effect(v).strip()
                    assert "model-switch" in xml or "channel-value" in xml
                seen.add(p.name)
    assert len(seen) == 68


def test_custom_weather_and_flightgear_inputs(tmp_path):
    plan, _ = bank.create(
        "Air data",
        9,
        {
            "profile": "Intermittent speed disagreement",
            "origin": "PHNL",
            "destination": "KLAX",
            "visibility_m": 3456,
            "hour_utc": 23,
            "headwind_mps": 4,
            "crosswind_mps": 0,
            "pressure_hpa": 988,
            "temperature_c": -3,
        },
    )
    v = plan["settings"]
    args = capture.command(50501, Path("model"), tmp_path / "test.xml", v, FIELD)
    assert "--visibility=3456" in args and "--enable-terrasync" in args
    assert "--terrasync-dir=" + str(capture.fg.SCENERY_CACHE) in args
    assert "--disable-terrasync" not in args and not any(
        a.startswith("--proxy=") for a in args
    )
    assert "--start-date-gmt=2025:06:15:23:00:00" in args
    assert "--airport=PHNL" in args and "--runway=08L" in args
    assert any(x.endswith("/destination/airport=KLAX") for x in args)
    assert any("M03/" in x and "Q0988" in x for x in args)
    offline = capture.command(
        50501, Path("model"), tmp_path / "test.xml", v, FIELD, False
    )
    assert "--disable-terrasync" in offline and "--proxy=127.0.0.1:1" in offline
    assert "--enable-terrasync" not in offline
    with pytest.raises(ValueError):
        capture.run(plan | {"timeline": [[0, "modified"]]}, tmp_path / "never")
    assert not (tmp_path / "never").exists()


def test_timing_and_tampering(tmp_path):
    info = {"epoch": 100, "duration_ms": 400, "traffic": 0}
    (tmp_path / "startup.jsonl").write_bytes(b"")
    frames = []
    for t in (100, 300, 500):
        name = f"{t:08d}.jpg"
        path = tmp_path / name
        path.write_bytes(str(t).encode())
        frames.append(
            {
                "before": {"now": t, "lon": t, "lat": 0},
                "after": {"now": t + 100},
                "file": name,
                "sha256": capture.fg.sha(path),
            }
        )
    log = tmp_path / "frames.jsonl"
    log.write_text("\n".join(map(json.dumps, frames)))
    assert [r[0] for r in capture.frames_for(tmp_path, info)] == [150, 350, 550]
    with pytest.raises(ValueError, match="traffic"):
        capture.frames_for(tmp_path, info | {"traffic": 1})
    path.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="RGB"):
        capture.frames_for(tmp_path, info)


def test_independent_virtual_and_model_inputs():
    v = {"profile": "Heading drift", "strength": 5, "aircraft": bank.BOEING}
    script = capture_effects.compile_effect(v)
    assert (
        "channel-source" in script
        and "channel-value" in script
        and "setprop" not in script
    )
    v["profile"] = "DC distribution interruption"
    assert capture_effects.specification(v)["kind"] == "instrument model"
    assert "/systems/failures/electrical/dc-1-bus" in capture_effects.compile_effect(
        v | {"aircraft": bank.AIRBUS}
    )


def test_rejects_flat_intermittent_and_wrong_side():
    plan, _ = bank.create(
        "Air data",
        20,
        {"profile": "Intermittent speed disagreement", "side": "right", "strength": 12},
    )
    _, a, b, c, d, _ = [row[0] for row in plan["timeline"]]

    def frame(t, offset):
        return {
            "now": t,
            "left-ms": t,
            "right-ms": t,
            "left-raw": 150,
            "left-shown": 150,
            "right-raw": 151,
            "right-shown": 151 + offset / capture.KT,
            "left-valid": 1,
            "right-valid": 1,
        }

    rows = [
        frame(a, 0),
        frame((a + b) // 2, 12),
        frame(b, 0),
        frame((c + d) // 2, 7.8),
        frame(d, 0),
    ]
    assert capture.check_displays(plan, rows, 0) == 2
    with pytest.raises(ValueError, match="waveform"):
        capture.check_displays(plan, [frame(a, 12), *rows[1:]], 0)
    with pytest.raises(ValueError, match="waveform"):
        capture.check_displays(plan, [rows[0] | {"left-shown": 152}, *rows[1:]], 0)
    with pytest.raises(ValueError, match="episode"):
        capture.check_displays(plan, rows[:3], 0)


def test_scenery_cli_and_cached_fallback(tmp_path, monkeypatch):
    import os
    import sys

    cache = tmp_path / "scenery"
    (cache / "Terrain").mkdir(parents=True)
    monkeypatch.setattr(capture.fg, "SCENERY_CACHE", cache)
    assert capture.fg.scenery_options(True) == [
        "--enable-terrasync",
        "--terrasync-dir=" + str(cache),
    ]
    offline = capture.fg.scenery_options(False)
    assert (
        "--fg-scenery="
        + str(cache)
        + os.pathsep
        + str(capture.fg.BASE / "fgdata_2024_1/Scenery")
        in offline
    )
    args = []
    monkeypatch.setattr(
        capture,
        "run",
        lambda plan, dest, settings, online, crew: args.append((online, crew)),
    )
    plan = ROOT / "docs/examples/at-4cde0290ba04d5948dcf.json"
    for flags in ([], ["--no-scenery"], ["--scenery", "--no-pilot"], ["--pilot"]):
        monkeypatch.setattr(sys, "argv", ["studio_capture.py", str(plan), *flags])
        capture.main()
    assert args == [(True, True), (False, True), (True, False), (True, True)]
