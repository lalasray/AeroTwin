import math

import numpy as np
import pytest

from aerotwin.config import Params, Suite, load
from aerotwin.orchestrator import simulate
from aerotwin.sensors import PhysicalInputs, condition, imu, lag, rotation, samples


def test_imu():
    h = math.sqrt(0.5)
    p = PhysicalInputs((0, 0, -9.81), (0, 0, 0), (0, 0, 0), 1)
    for q, expect in [
        ([1, 0, 0, 0], [0, 0, -1]),
        ([h, h, 0, 0], [0, 1, 0]),
        ([h, 0, h, 0], [-1, 0, 0]),
    ]:
        assert imu(p, [0, 0, 0], rotation(q))[:3] == pytest.approx(
            np.multiply(expect, 9.81)
        )
        assert rotation(q) == pytest.approx(rotation(np.negative(q)))
    p = PhysicalInputs((1, 0, 0), (0, 0, 2), (0, 0, 3), 1)
    for r in (1, 2):
        assert imu(p, [r, 0, 0], np.eye(3)).tolist() == [1 - 4 * r, 3 * r, 0, 0, 0, 2]


def test_lag_calibration():
    assert lag(None, 10, 1) == lag(10, 10, 1) == 10
    assert lag(0, 1, 0.01) == pytest.approx(1 - math.exp(-1))
    assert condition(
        np.array([1.0, 0.18]), Params(limit=1, quantum=0.1, bias=0.1), 0, 0
    ) == pytest.approx([1, 0.3])


def test_chain():
    c = load("configs/normal.yaml")
    c.simulation.duration_s = 1
    pairs = list(samples(c, simulate(c)))
    assert pairs == list(samples(c, simulate(c))) and len(pairs) == 160
    a, b = pairs[0]
    assert b["available_t_ns"] - b["sample_t_ns"] == 10**7
    assert a["accel_z_mps2"] == pytest.approx(-9.8, abs=0.1)
    c.suite.sensors[0].params.dropout_p = 1
    assert next(samples(c, simulate(c)))[1]["accel_z_mps2"] is None
    for field, value in [
        ("mount", "missing"),
        ("sample_hz", 101),
        ("id", "cabin_baro"),
    ]:
        raw = c.suite.model_dump()
        raw["sensors"][0][field] = value
        with pytest.raises(ValueError):
            Suite.model_validate(raw)
