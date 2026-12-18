import pytest

from aerotwin.aircraft import FT, WIND, JSBSim
from aerotwin.config import load
from aerotwin.orchestrator import simulate


def test_repeat():
    c = load("configs/normal.yaml")
    c.simulation.duration_s = 120
    a = list(simulate(c))
    assert a == list(simulate(c))
    assert len(a) == 12000 and a[-1].t_ns == 120_000_000_000
    assert max(abs(s.altitude_m - 3000 * FT) for s in a) < 2
    assert max(abs(s.speed_mps - 160 * FT) for s in a) < 0.2
    assert a[-1].lat_deg > a[0].lat_deg
    assert a[-1].fz_mps2 == pytest.approx(-9.8, abs=0.1)
    assert 89000 < a[0].ambient_pa < 92000


def test_reset_response():
    c = load("configs/normal.yaml")
    b = JSBSim()
    b.reset(c)
    a = b.step(2, 10**7)
    b.reset(c)
    assert b.step(2, 10**7) == a
    b.f[WIND] = 2
    assert abs(b.step(4, 2 * 10**7).fz_mps2 - a.fz_mps2) > 0.1
    b.close()
