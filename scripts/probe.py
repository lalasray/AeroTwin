from aerotwin.config import load
from aerotwin.orchestrator import simulate

c = load("configs/normal.yaml")
c.simulation.duration_s = 120
rows = list(simulate(c))
for key in ["altitude_m", "speed_mps", "ambient_pa", "fz_mps2", "drive"]:
    series = [getattr(s, key) for s in rows]
    print(key, min(series), max(series))
print("exact repeat", rows == list(simulate(c)))
