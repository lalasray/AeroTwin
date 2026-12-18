import pytest

import evidence
import generator as g


def test_eligibility():
    rows = evidence.read_index()
    assert g.retrieve(rows, "split")[0]["cue"] == "disagreement"
    assert g.retrieve(rows, "intermittent")[0]["cue"] == "temporary"
    with pytest.raises(ValueError, match="Insufficient"):
        g.retrieve([r for r in rows if r["agency"] == "AAIB"], "split")
    with pytest.raises(ValueError, match="Insufficient"):
        g.retrieve([r for r in rows if "g-euxm" not in r["url"]], "intermittent")


def test_diversity():
    rows = evidence.read_index()
    decisions, plans = g.generate(rows, 2000, 12)
    assert set(decisions) == set(g.RULES)
    assert len({p["id"] for p in plans}) == 2000
    assert (
        len(
            {
                (tuple(p["bounds_ms"]), p["side"], p["peak_mps"], p["mode"])
                for p in plans
            }
        )
        == 2000
    )
    assert all(
        [t for t, _ in p["timeline"]] == p["bounds_ms"] and p["bounds_ms"][-2] <= 61000
        for p in plans
    )
    assert g.generate(rows, 10, 12)[1] == plans[:10]
    assert g.generate(rows, 10, 13)[1] != plans[:10]


def test_regeneration(tmp_path):
    dest = tmp_path / "batch"
    g.batch(dest, 30, 51, "all")
    assert len(g.load(dest)) == 30
    with pytest.raises(FileExistsError):
        g.batch(dest, 30, 51, "all")
    (dest / "plans.jsonl").write_text("")
    with pytest.raises(ValueError, match="Changed"):
        g.load(dest)
