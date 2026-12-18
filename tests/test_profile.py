from aerotwin.config import load
from aerotwin.orchestrator import simulate


def test_profile():
    c = load("configs/profile.yaml")
    states = list(simulate(c))
    assert states == list(simulate(c))
    assert all(s.climb_mps > 0.25 for s in states[2000:5000])
    assert all(s.climb_mps < -0.2 for s in states[7000:10000])
    assert 935 < max(s.altitude_m for s in states) < 938
    assert abs(states[-1].altitude_m - 914.4) < 3
    assert all(abs(s.speed_mps - 48.768) < 1 for s in states)
