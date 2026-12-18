from pathlib import Path

import pytest

from aerotwin.sources import catalog, ingest


def test_export(tmp_path):
    for name in ("ntsb.csv", "asrs.json"):
        info = ingest(name.split(".")[0], Path("tests/fixtures") / name, root=tmp_path)
        assert not info["approved"]
        assert info["counts"]["atmospheric_disturbance"] == 1
        if name.startswith("ntsb"):
            assert info["duplicates"] == 1 and len(info["review"]) == 2
    src = tmp_path / "normalized"
    assert all("excluded" not in p.read_text() for p in src.glob("*"))
    assert not any(e["eligible"] for e in catalog(src, tmp_path / "out")["entries"])
    bad = tmp_path / "bad.csv"
    bad.write_text("EventId,bad\n1,x")
    with pytest.raises(ValueError):
        ingest("ntsb", bad, root=tmp_path)
