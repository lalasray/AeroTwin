from aerotwin.config import load
from aerotwin.orchestrator import run, save
from aerotwin.research import evaluate, metrics
from aerotwin.scenarios import generate


def test_split(tmp_path):
    c = load("configs/batch.yaml")
    c.camera = c.proxies = None
    cases = generate(c, 4)
    for case in cases:
        run(case, tmp_path / case.run_id)
    save(
        tmp_path / "batch.json",
        dict(runs={a.run_id: dict(state="completed") for a in cases}),
    )
    result = evaluate(tmp_path, tmp_path / "benchmark")
    assert result["prevalence"] == 0.5
    assert not set(result["train"]) & set(result["test"])
    assert result["metrics"]["sensors"]["recall"] == 1
    assert "camera" not in result["metrics"]
    assert (
        metrics([dict(event=True, delay_s=None, alerts=0, seconds=4)])["mean_delay_s"]
        is None
    )
