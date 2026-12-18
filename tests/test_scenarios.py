import pytest

from aerotwin.config import Config, load
from aerotwin.scenarios import Proposal, export, generate


def test_generation(tmp_path):
    b = load("configs/batch.yaml")
    cases = generate(b, 12)
    assert cases == generate(b, 12)
    assert len({c.run_id for c in cases}) == 12
    assert export(cases, tmp_path / "gen")["counts"]["normal"] == 6
    public = generate(b, 1, "public")[0]
    assert public.events[0].family == "vertical_wind"
    with pytest.raises(ValueError):
        Config.model_validate(
            public.model_dump() | {"scenario": {"source_kind": "public_informed"}}
        )
    with pytest.raises(ValueError):
        generate(b, 2, "public", "bad")
    with pytest.raises(ValueError):
        Proposal.model_validate({"family": "fcs/throttle", "property": "path"})
    with pytest.raises(ValueError):
        generate(b, 2, "rate-study")
