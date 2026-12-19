import json
import sys

import pytest

from aerotwin import rare
from aerotwin.lab import completed_flights
from aerotwin.paths import WEB
from aerotwin.scenarios import generator


def embedded(page):
    template = (WEB / "rare.html.in").read_text(encoding="utf8")
    before, after = template.split("/*DATA*/")
    actual = page.read_text(encoding="utf8")
    assert actual.startswith(before) and actual.endswith(after)
    return json.loads(actual[len(before) : -len(after)])


def test_clean_clone(tmp_path, monkeypatch):
    batch = tmp_path / "trial"
    monkeypatch.setattr(rare.lab, "completed_flights", list)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rare.py",
            "--new",
            "--batch",
            str(batch),
            "--count",
            "3",
            "--no-open",
            "--seed",
            "14",
        ],
    )
    rare.main()
    data = embedded(batch / "Rare.html")
    assert len(data["plans"]) == 3 and data["reports"]
    assert not data["videos"] and "signals" not in data
    assert not (batch / "observations.zip").exists()


def test_real_archive(tmp_path):
    if not completed_flights():
        pytest.skip("Verified flight required")
    batch = tmp_path / "batch"
    generator.batch(batch, 3, 7, "all")
    rare.display_batch.simulate(batch, completed_flights()[0])
    data = embedded(rare.dashboard(batch))
    assert len(data["signals"]) == 3
    assert len(data["signals"][0]) == len(data["times"]) * 2
    assert None in data["signals"][2] and None not in data["signals"][0]
    (batch / "labels.json").write_text("[]")
    with pytest.raises(ValueError, match="Changed simulation"):
        rare.dashboard(batch)
