import json

import pytest

from aerotwin.scenarios import evidence
from aerotwin.scenarios import generator as g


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


def test_pre_package_batch_requires_exact_reproduction(tmp_path):
    dest = tmp_path / "previous"
    meta = g.batch(dest, 3, 51, "all")
    plans = g.load(dest)
    meta["generator"] = (
        "0bc7a075fbad0fb7c74dee1dc20e42852bd2e6d0af998b8a687b73693cd185c3"
    )
    path = dest / "batch.json"
    path.write_text(json.dumps(meta))
    assert g.load(dest) == plans
    meta["seed"] += 1
    path.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="Reproduction failed"):
        g.load(dest)
