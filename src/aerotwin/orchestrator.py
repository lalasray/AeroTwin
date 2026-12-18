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


def simulate(c, scheduler=None):
    from .events import Scheduler

    scheduler = scheduler or Scheduler(c)
    from .aircraft import JSBSim

    backend: AircraftBackend = Fixture() if c.backend.kind == "fixture" else JSBSim()
    backend.reset(c)
    try:
        for tick, t in timeline(c):
            scheduler.apply(backend, t)
            yield backend.step(tick, t)
    finally:
        backend.close()


def save(path, obj):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(canonical(obj) + "\n", encoding="utf8")
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def record(c, path):
    if c.backend.kind == "jsbsim":
        from .recording import record_flight

        return record_flight(c, path)
    rows = [asdict(s) for s in simulate(c)]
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
    if read(path / "status.json") != {"state": "completed"}:
        raise ValueError("incomplete run")
    c = Config.model_validate(read(path / "resolved_config.json"))
    m = read(path / "manifest.json")
    if c.backend.kind == "jsbsim":
        from .recording import verify_flight

        return verify_flight(c, path, m)
    rows = read(path / "fixture.json")
    check_grid(rows, c)
    if m != {
        "run_id": c.run_id,
        "sha256": digest(rows),
        "fidelity": "F0",
        "research": False,
        "rows": len(rows),
    } or any(r["model_id"] != "F0_fixture" or r["run_id"] != c.run_id for r in rows):
        raise ValueError("invalid fixture")
    return m


def run(c, out):
    c = Config.model_validate(c.model_dump())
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
