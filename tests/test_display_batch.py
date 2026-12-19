import csv
import io
import json
import zipfile

import pytest

from aerotwin.capture import display_batch as db
from aerotwin.capture import incident, render_queue
from aerotwin.lab import completed_flights
from aerotwin.scenarios import evidence, generator


def test_effects():
    split, pair, loss = generator.generate(evidence.read_index(), 3, 19)[1]
    for p in (split, pair, loss):
        _, a, b, c, d, end = p["bounds_ms"]
        assert (
            db.value(a - 1, 80, p) == db.value(d, 80, p) == db.value(end, 80, p) == 80
        )
        assert db.value((a + b) // 2, 80, p) != 80
        assert db.value((c + d) // 2, 80, p) != 80
    assert db.value(loss["bounds_ms"][1], 80, loss) is None
    assert db.value(split["bounds_ms"][2], 80, split) == 80 + split["peak_mps"]
    with pytest.raises(ValueError, match="Unsupported"):
        incident.compile_profile(pair)


def test_queue_scope(tmp_path):
    dest = tmp_path / "plans"
    generator.batch(dest, 1, 19, "outage")
    with pytest.raises(ValueError, match="Only split"):
        render_queue.render(dest, 1)
    with pytest.raises(ValueError):
        render_queue.render(dest, 0)


def test_measured_baseline(tmp_path):
    flights = completed_flights()
    if not flights:
        pytest.skip("Needs a verified recording")
    flight = max(flights, key=lambda p: (p / "samples.jsonl").stat().st_mtime_ns)
    dest = tmp_path / "plans"
    generator.batch(dest, 6, 19, "all")
    info = db.simulate(dest, flight)
    assert info["sequences"] == 6
    raw = [
        json.loads(line)["properties"]
        for line in (flight / "samples.jsonl").read_bytes().splitlines()
    ]
    with zipfile.ZipFile(dest / "observations.zip") as z:
        for i, p in enumerate(generator.load(dest)):
            records = list(
                csv.DictReader(
                    io.TextIOWrapper(z.open(f"{i:05d}.csv"), encoding="utf8")
                )
            )
            assert len(records) == len(raw)
            other = "left" if p["side"] == "right" else "right"
            for record, s in zip(records, raw, strict=True):
                assert list(record) == db.FIELDS
                assert float(record[other + "_mps"]) == pytest.approx(
                    s[other + "-raw"] * incident.KT, abs=1e-6
                )
                if p["mode"] == "outage":
                    assert (record[p["side"] + "_mps"] == "") == (
                        record[p["side"] + "_valid"] == "0"
                    )
                if p == json.loads((flight / "scenario.json").read_bytes()):
                    assert float(record["left_mps"]) == pytest.approx(
                        s["left-shown"] * incident.KT, abs=0.005
                    )
