from aerotwin.batch import batch, replay
from aerotwin.config import load
from aerotwin.scenarios import generate


def test_isolation(tmp_path):
    c = load("configs/batch.yaml")
    c.camera = c.proxies = None
    cases = generate(c, 2)
    out = tmp_path / "b"
    (cases[1].suite.sensors[-1]).params.dropout_p = 1
    cases[1].events[0].family = "pressure_offset"
    report = batch(c, out, 2, 2, cases=cases)
    assert [r["state"] for r in report["runs"].values()] == ["completed", "failed"]
    assert replay(out / cases[0].run_id)["actions"] == 5
    assert all(
        r["state"] == "failed"
        for r in batch(c, tmp_path / "q", 2, 1, 1)["runs"].values()
    )
