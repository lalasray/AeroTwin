from aerotwin.config import load
from aerotwin.learned import propose
from aerotwin.orchestrator import run, save, verify
from aerotwin.scenarios import generate


def test_trained_proposals(tmp_path):
    base = load("configs/batch.yaml")
    base.camera = base.proxies = None
    training = generate(base, 6)[1::2]
    for c in training:
        run(c, tmp_path / c.run_id)
    save(
        tmp_path / "batch.json",
        dict(runs={c.run_id: dict(state="completed") for c in training}),
    )
    base.seed = 86
    proposals, model = propose(base, 4, tmp_path)
    assert len({c.events[0].family for c in proposals}) == 3
    assert model["weights"] and proposals == propose(base, 4, tmp_path)[0]
    assert proposals[0].scenario.model.startswith("inverse-rbf-v1/")
    run(proposals[0], tmp_path / "result")
    assert verify(tmp_path / "result")["scenario"]["source_kind"] == "agent_proposed"
