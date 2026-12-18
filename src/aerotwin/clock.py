from hashlib import sha256

import numpy as np

NS = 10**9


def rng(config, name):
    key = int.from_bytes(sha256(name.encode()).digest()[:16], "little")
    return np.random.default_rng(
        np.random.SeedSequence([config.seed, config.index, key])
    )


def due(tick, hz, base):
    if not 0 < hz <= base:
        raise ValueError("infeasible rate")
    return tick * hz // base > (tick - 1) * hz // base


def timeline(config):
    sim = config.simulation
    for tick in range(1, sim.base_rate_hz * sim.duration_s + 1):
        if due(tick, config.backend.physics_rate_hz, sim.base_rate_hz):
            yield tick, tick * NS // sim.base_rate_hz


def check_grid(rows, config):
    for row, (tick, t) in zip(rows, timeline(config), strict=True):
        if row["tick"] != tick or row["t_ns"] != t:
            raise ValueError("gap or clock error")
