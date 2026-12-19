import json

import pytest

from aerotwin.scenarios import evidence as e


def test_catalog():
    rows = e.read_index()
    meta = json.loads((e.INDEX / "coverage.json").read_bytes())
    assert len(rows) == len({r["url"] for r in rows}) == sum(meta["reports"].values())
    assert meta["patterns"] == e.patterns(rows)
    assert all(r["models"] and r["url"].startswith("https://") for r in rows)
    assert all("indexable_content" not in r for r in rows)
    assert sum(not r["topics"] for r in rows) == meta["unclassified"]


def test_scoping():
    assert e.models("Airbus A320-214, Boeing 737-800") == ["A320", "B737"]
    assert not e.models("Boeing B17G, AS332L, A400M, 7770")
    assert e.matches(e.TOPICS, "pitot tube blockage") == ["Air data"]
    assert e.matches(e.PHASES, "landing gear retracted in climb") == ["departure"]


def test_reject_partial_page(tmp_path):
    (tmp_path / "aaib-0.json").write_text('{"total":2,"start":0,"results":[]}')
    with pytest.raises(ValueError, match="Incomplete"):
        e.collect(tmp_path)


def test_reject_corruption(tmp_path):
    (tmp_path / "coverage.json").write_bytes((e.INDEX / "coverage.json").read_bytes())
    (tmp_path / "reports.jsonl").write_bytes(b"")
    with pytest.raises(ValueError, match="digest"):
        e.read_index(tmp_path)
