import numpy as np
import pytest

from aerotwin.config import Config, load
from aerotwin.events import EVENTS
from aerotwin.orchestrator import run
from aerotwin.recording import AIR, PANEL, stream


def test_causality(tmp_path):
    c = load("configs/normal.yaml")
    c.simulation.duration_s = 4
    pressure = "observations/sensors/cabin_baro.parquet"

    def traces(family):
        path = tmp_path / family
        cfg = Config.model_validate(
            c.model_dump()
            | {
                "events": [dict(family=family, delta=0.8, start_s=1, end_s=3)]
                if family != "normal"
                else []
            }
        )
        run(cfg, path)
        assert len(list(stream(path, EVENTS))) == int(family != "normal")
        return [
            np.array([r[key] for r in stream(path, f)])
            for f, key in [
                (AIR, "fz_mps2"),
                (PANEL, "altitude_m"),
                (pressure, "pressure_pa"),
            ]
        ]

    normal = traces("normal")
    for family, channel in [
        ("instrument_offset", 1),
        ("pressure_offset", 2),
        ("vertical_wind", 0),
    ]:
        v = traces(family)
        assert np.max(abs(v[channel] - normal[channel])) > 0.1
        if channel:
            assert np.array_equal(normal[0], v[0])
            assert np.array_equal(normal[3 - channel], v[3 - channel])
            assert v[channel][-1] == normal[channel][-1]


def test_reject():
    c = load("configs/abnormal.yaml").model_dump()
    for bad in [
        {"family": "unknown"},
        {"delta": 31},
        {"end_s": 32},
        {"start_s": 17},
        {"property": "path"},
    ]:
        with pytest.raises(ValueError):
            Config.model_validate(c | {"events": [c["events"][0] | bad]})
