import json
import math
from statistics import median

import pytest

from aerotwin.lab import completed_flights
from aerotwin.telemetry.details import collect
from aerotwin.telemetry.sensors import (
    CONFIG,
    barometer,
    derive,
    rigid,
    rotate,
    validate,
)


def test_specific_force_and_rotation():
    zero = (0, 0, 0)
    support = (0, 0, -9.80665)
    assert rigid(support, zero, zero, (16.2, 0, 0.1)) == support
    assert rotate([[1, 0, 0], [0, 0, 1], [0, -1, 0]], support) == (0, -9.80665, 0)
    assert rotate([[0, 0, -1], [0, 1, 0], [1, 0, 0]], support) == (9.80665, 0, 0)
    assert rigid((3, 0, -9.8), (0, 0, 2), (0, 0, 3), (1, 0, 0)) == (-1, 3, -9.8)
    assert rigid((3, 0, -9.8), (0, 0, 2), (0, 0, 3), (2, 0, 0)) == (-5, 6, -9.8)


def test_sensor_config():
    c = json.loads(CONFIG.read_text())
    validate(c)
    for invalid in [
        {"body_to_sensor": [[1, 0, 0], [0, 1, 0], [0, 0, -1]]},
        {"offset_from_jsbsim_eyepoint_frd_m": [1, math.nan, 1]},
        {"cabin_barometer_lag_s": -1},
    ]:
        with pytest.raises(ValueError):
            validate(c | invalid)


def test_pressure_response():
    assert barometer(None, 100000, 0, 1) == 100000
    assert barometer(100000, 100000, 1, 1) == 100000
    assert barometer(100000, 90000, 2, 2) == pytest.approx(90000 + 10000 / math.e)
    assert barometer(100000, 90000, 0.5, 0) == 90000
    assert barometer(100000, 0, 1, 1) is None
    assert barometer(100000, None, 1, 1) is None


def test_sensor_recording():
    p = max(completed_flights(), key=lambda p: p.stat().st_mtime_ns, default=None)
    if p is None:
        pytest.skip("Requires a verified departure")
    s = json.loads((p / "summary.json").read_text())
    config = json.loads(CONFIG.read_text())
    start = s["video_origin_ms"]
    data = collect(p, start, s["epoch_ms"], start + s["duration_ms"])
    rows, q = derive(data, config)
    assert [x["elapsed_ms"] for x in rows] == [t for t, _ in data["samples"]]
    assert q["max_reference_error_mps2"] < 0.25
    assert median(
        r["accel_z_mps2"] for r in rows if r["elapsed_ms"] < 10000
    ) == pytest.approx(-9.8, abs=0.25)
    assert all(r["cabin_pa"] is None for r in rows if not r["cabin_valid"])
    assert rows[-1]["cabin_pa"] > rows[-1]["ambient_pa"]
    assert rows[-1]["differential_pa"] == pytest.approx(
        rows[-1]["cabin_pa"] - rows[-1]["ambient_pa"]
    )
    assert max(
        abs(r["left_display_mps"] - r["right_display_mps"])
        for r in rows
        if r["left_display_mps"] is not None and r["right_display_mps"] is not None
    ) == pytest.approx(s["peak_split_mps"], abs=0.1)
    assert not any("control" in k or "epoch" in k or "event" in k for k in rows[0])
