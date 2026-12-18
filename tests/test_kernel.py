import pytest

from aerotwin.clock import check_grid, due, rng
from aerotwin.config import Config, load
from aerotwin.orchestrator import read, run, verify


def test_schedule():
    assert sum(due(t, 17, 200) for t in range(1, 6001)) == 510
    with pytest.raises(ValueError):
        due(1, 201, 200)
    c = load("configs/smoke.yaml")
    assert rng(c, "a").random() == rng(c, "a").random() != rng(c, "b").random()
    for extra in [
        {"unknown": 0},
        {"seed": -1},
        {"experiment_id": "../x"},
        {"simulation": {"duration_s": 0}},
    ]:
        with pytest.raises(ValueError):
            Config.model_validate(c.model_dump() | extra)


def test_fixture(tmp_path):
    c = load("configs/smoke.yaml")
    m = run(c, tmp_path / "a")
    assert m == run(c, tmp_path / "b") == verify(tmp_path / "a")
    assert m["rows"] == 3000 and m["research"] is False
    rows = read(tmp_path / "a" / "fixture.json")
    assert rows[-1]["t_ns"] == 30_000_000_000
    with pytest.raises(ValueError):
        check_grid(rows[:5] + rows[6:], c)
    with pytest.raises(FileExistsError):
        run(c, tmp_path / "a")
