import subprocess

import pytest

from aerotwin import agents
from aerotwin.agents import Inbox, Task, decide, rule
from aerotwin.config import Agent, load
from aerotwin.orchestrator import run
from aerotwin.recording import stream


def test_blind():
    def observe(secret):
        q = Inbox()
        q.queue(
            dict(
                sensor_id=secret,
                model_id="barometer_v1",
                run_id=secret,
                hidden=secret,
                sample_t_ns=1,
                available_t_ns=5,
                valid=True,
                pressure_pa=90900,
            )
        )
        panel = dict(t_ns=4, altitude_m=914, speed_mps=48.7, filename=secret)
        assert not q.snapshot(panel, "none")["readings"]
        return q.snapshot(panel | {"t_ns": 5}, "none")

    assert observe("bad") == observe("normal")
    assert rule(observe("normal")).action == "cross_check"


def test_fallback(monkeypatch):
    obs = dict(altitude_m=914, speed_mps=48, readings=[])
    with pytest.raises(ValueError):
        Task.model_validate(
            dict(
                action="maintain",
                confidence=2,
                uncertain=True,
                summary="ok",
                property="anything",
            )
        )
    for err in (subprocess.TimeoutExpired("test", 1), ValueError()):

        def malformed(*args):
            raise err

        monkeypatch.setattr(agents, "local", malformed)
        d = decide(obs, Agent(kind="local-llm"))
        assert d["fallback"] and d["accepted"] == rule(obs).model_dump()


def test_execution(tmp_path):
    c = load("configs/camera.yaml")
    c.camera = c.proxies = None
    path = tmp_path / "run"
    run(c, path)
    tasks = list(stream(path, agents.TASKS))
    assert tasks[1] == dict(
        t_ns=2010000000, action="cross_check", checked=True, discrepancy=True
    )
