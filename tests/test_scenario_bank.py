import json
from collections import Counter
from itertools import pairwise

import pytest

from aerotwin.scenarios import conditions
from aerotwin.scenarios import scenario_bank as bank


def test_default_folder_preserves_earlier_collection(tmp_path, monkeypatch):
    folder = tmp_path / "collection-world"
    monkeypatch.setattr(bank, "DEFAULT", folder)
    assert bank.default_folder() == folder
    folder.mkdir()
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps({"inputs": bank.fingerprint()}))
    assert bank.default_folder() == folder
    manifest.write_text('{"inputs": {"world.py": "old"}}')
    new_folder = bank.default_folder()
    assert new_folder.parent == folder.parent and new_folder != folder
    assert bank.default_folder() == new_folder
    with pytest.raises(ValueError, match="inputs changed"):
        bank.Bank(folder)


def test_all_categories(tmp_path):
    folder = tmp_path / "plans"
    manifest = bank.build(folder)
    store = bank.Bank(folder)
    ids = set()
    adapters = Counter()
    assert len(bank.TOPICS) == 17
    for topic in bank.TOPICS:
        assert set(manifest["categories"][topic]["profiles"].values()) == {500}
        assert manifest["categories"][topic]["distinct_without_timing"] > 900
        rows = [
            json.loads(line)
            for line in (folder / bank.filename(topic)).read_bytes().splitlines()
        ]
        assert store.get(topic, 1) == rows[0] and store.get(topic, 2000) == rows[-1]
        assert len({bank.signature(p["settings"]) for p in rows}) == 2000
        for p in rows:
            v = p["settings"]
            assert p["category"] == topic and p["kind"] == "fictional"
            assert (
                v["aircraft"] in {bank.AIRBUS, bank.BOEING}
                and v["origin"] != v["destination"]
            )
            assert all(a[0] < b[0] for a, b in pairwise(p["timeline"]))
            assert p["sources"] and p["status"] == "plan"
            if topic == "Traffic and separation":
                assert v["traffic"] >= 1
            ids.add(p["id"])
            if p["adapter"]:
                adapters[p["adapter"]] += 1
                assert p["schema"] == "aerotwin.studio/2"
                display = bank.executable(p, readouts=True)
                assert "context" not in display
                preset = bank.recording_preset(p)[0]
                assert preset["timeline"] == p["timeline"]
                flight = bank.executable(preset)
                conditions.validate(flight["mode"], flight["context"])
                assert flight["bounds_ms"][-2] <= 61000
    assert len(ids) == 34000
    assert adapters == {"split": 500, "intermittent": 500, "outage": 500}
    (folder / bank.filename(bank.TOPICS[0])).write_text("")
    with pytest.raises(ValueError, match="Damaged"):
        bank.Bank(folder)


def test_custom_controls_and_replay():
    topic = "Weather"
    pins = {
        "profile": "Reduced visibility",
        "aircraft": bank.BOEING,
        "phase": "landing",
        "origin": "PHNL",
        "visibility_m": 3000,
        "onset_ms": 12000,
    }
    plan, _ = bank.create(topic, 42, pins)
    assert plan == bank.create(topic, 42, plan["settings"])[0]
    assert pins.items() <= plan["settings"].items()
    assert plan["settings"]["weather"] == "Haze"
    with pytest.raises(ValueError):
        bank.executable(plan)
    for bad in (
        {"phase": "cruise"},
        {"origin": "ZZZZ"},
        {"destination": "PHNL"},
        {"traffic": False},
        {"weather": "Rain"},
        {"onset_ms": 0},
        {"arbitrary": 1},
    ):
        with pytest.raises(ValueError):
            bank.create(topic, 42, pins | bad)


def test_bounds_and_tamper():
    plan = next(bank.collection("Air data", 1, 9))
    with pytest.raises(ValueError, match="FlightGear departure preset"):
        bank.executable(plan)
    assert bank.executable(bank.recording_preset(plan)[0])["mode"] == "split"
    with pytest.raises(ValueError):
        bank.executable(plan | {"adapter": "outage"})
    with pytest.raises(ValueError):
        bank.create(
            "Air data", 1, {"profile": plan["settings"]["profile"], "side": "right"}
        )
    with pytest.raises(ValueError):
        bank.create(
            "Air data",
            1,
            {
                "profile": plan["settings"]["profile"],
                "onset_ms": 42500,
                "first_ms": 8000,
                "middle_ms": 11000,
            },
        )
