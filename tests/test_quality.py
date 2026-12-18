import numpy as np
import pytest

from aerotwin.agents import Task
from aerotwin.config import Config, load
from aerotwin.orchestrator import run, simulate, verify
from aerotwin.recording import device_path, stream
from aerotwin.scenarios import Proposal
from aerotwin.sensors import samples


def test_noise_filter():
    c = load("configs/normal.yaml")
    c.suite.sensors = c.suite.sensors[:1]
    c.suite.sensors[0].sample_hz = 37
    values = list(samples(c, simulate(c)))
    assert len(values) == 1110
    delta = np.array(
        [row["accel_x_mps2"] - ideal["accel_x_mps2"] for ideal, row in values]
    )
    assert delta.std() == pytest.approx(0.025, abs=0.002)
    assert abs(delta.mean()) < 0.003
    data = c.model_dump()
    data["suite"]["mounts"][0]["quat_wxyz"] = [1, 2, 3, 4]
    with pytest.raises(ValueError):
        Config.model_validate(data)


def test_nulls_and_privacy(tmp_path):
    c = load("configs/normal.yaml")
    c.simulation.duration_s = 2
    s = c.suite.sensors[0]
    s.params.dropout_p = 1
    p = tmp_path / "gaps"
    run(c, p)
    assert all(r["accel_z_mps2"] is None for r in stream(p, device_path(s)))
    (p / "observations/hidden.json").write_text("{}")
    with pytest.raises(ValueError):
        verify(p)


def test_local_schemas():
    with pytest.raises(ValueError):
        Task.model_validate_json(
            '{"action":"maintain","confidence":0.2,"uncertain":true,"summary":"ok","property":"secret"}'
        )
    with pytest.raises(ValueError):
        Proposal(
            family="pressure_offset",
            intensity="small",
            duration_s=30,
            suite="standard",
            weather="still",
            rationale="/controls/illegal",
        )
