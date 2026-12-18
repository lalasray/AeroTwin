import json
import math
from dataclasses import asdict
from pathlib import Path

from .clock import check_grid, rng, timeline
from .config import Config, canonical, digest
from .types import AircraftBackend, AircraftTruth


class Fixture:
    def reset(self, c):
        self.phase = rng(c, "fixture").uniform(0, math.tau)
        self.run_id = c.run_id

    def step(self, tick, t_ns):
        return AircraftTruth(
            self.run_id,
            tick,
            t_ns,
            10 + math.sin(self.phase + t_ns / 1e9),
            1.0,
            "F0_fixture",
        )

    def close(self):
        pass


def simulate(c):
    from .aircraft import JSBSim

    backend: AircraftBackend = Fixture() if c.backend.kind == "fixture" else JSBSim()
    backend.reset(c)
    try:
        for tick, t in timeline(c):
            yield backend.step(tick, t)
    finally:
        backend.close()


def save(path, obj):
    path.write_text(canonical(obj) + "\n", encoding="utf8")


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def record(c, path):
    states = list(simulate(c))
    rows = [asdict(s) for s in states]
    if c.backend.kind == "jsbsim":
        from .sensors import samples

        save(path / "samples.json", list(samples(c, states)))
        save(path / "aircraft.json", rows)
        return {
            "fidelity": "F1",
            "rows": len(rows),
            "sha256": digest(rows),
            "run_id": c.run_id,
        }
    save(path / "fixture.json", rows)
    return {
        "fidelity": "F0",
        "research": False,
        "rows": len(rows),
        "sha256": digest(rows),
        "run_id": c.run_id,
    }


def verify(path):
    path = Path(path)
    c = Config.model_validate(read(path / "resolved_config.json"))
    m = read(path / "manifest.json")
    real = c.backend.kind == "jsbsim"
    rows = read(path / ("aircraft.json" if real else "fixture.json"))
    check_grid(rows, c)
    if (
        m["run_id"] != c.run_id
        or m["sha256"] != digest(rows)
        or m["fidelity"] != ("F1" if real else "F0")
    ):
        raise ValueError("invalid fixture")
    return m


def run(c, out):
    out = Path(out)
    if out.exists():
        raise FileExistsError(out)
    path = out.with_name(out.name + ".partial")
    path.mkdir(parents=True)
    save(path / "resolved_config.json", c.model_dump())
    save(path / "status.json", {"state": "running"})
    try:
        m = record(c, path)
        save(path / "manifest.json", m)
        save(path / "status.json", {"state": "completed"})
        verify(path)
        path.rename(out)
        return m
    except BaseException as e:
        save(path / "status.json", {"state": "failed", "error": str(e)})
        raise
