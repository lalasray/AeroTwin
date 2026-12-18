import math
from dataclasses import dataclass

import numpy as np

from .clock import due, rng

AXES = [f"accel_{axis}_mps2" for axis in "xyz"] + [
    f"gyro_{axis}_radps" for axis in "xyz"
]
FIELDS = {"imu6": AXES, "barometer": ["pressure_pa"]}


def rotation(q):
    w, x, y, z = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def cross(a, b):
    x, y, z = a
    i, j, k = b
    return np.array([y * k - z * j, z * i - x * k, x * j - y * i])


@dataclass(frozen=True)
class PhysicalInputs:
    specific: tuple
    omega: tuple
    alpha: tuple
    ambient_pa: float

    @classmethod
    def from_state(cls, s):
        return cls(
            (s.fx_mps2, s.fy_mps2, s.fz_mps2),
            (s.p_radps, s.q_radps, s.r_radps),
            (s.p_radps2, s.q_radps2, s.r_radps2),
            s.ambient_pa,
        )


def imu(p, r, R):
    f = p.specific + cross(p.alpha, r) + cross(p.omega, cross(p.omega, r))
    return np.concatenate((R @ f, R @ p.omega))


def lag(last, value, tau, dt=0.01):
    return value if last is None else value + (last - value) * math.exp(-dt / tau)


def condition(x, p, walk, noise):
    y = x * p.gain + p.bias + walk + noise
    if p.quantum:
        y = np.rint(y / p.quantum) * p.quantum
    return np.clip(y, -p.limit, p.limit)


class Sensor:
    def __init__(self, c, spec):
        self.spec = spec
        self.rng = rng(c, "sensor/" + spec.id)
        self.mount = next(m for m in c.suite.mounts if m.id == spec.mount)
        self.r = np.add(self.mount.xyz_m, c.suite.origin_m)
        self.R = rotation(self.mount.quat_wxyz)
        self.seq = 0
        self.last = 0
        self.pressure = None
        self.fields = FIELDS[spec.plugin]
        self.walk = np.zeros(len(self.fields))
        self.buffer = []

    def sample(self, state, inputs):
        s = self.spec
        p = s.params
        if s.plugin == "imu6":
            x = imu(inputs, self.r, self.R)
            std = [p.noise_std] * 3 + [p.gyro_noise_std] * 3
        else:
            self.pressure = lag(self.pressure, inputs.ambient_pa, p.tau_s)
            x = np.array([self.pressure])
            std = p.noise_std
        self.buffer.append(x)
        if not due(state.tick // 2, s.sample_hz, 100):
            return None
        x = np.mean(self.buffer, axis=0) if len(self.buffer) > 1 else x
        self.buffer.clear()
        dt = (state.t_ns - self.last) / 1e9
        self.last = state.t_ns
        self.walk += self.rng.normal(size=len(x)) * math.sqrt(dt) * p.walk_std
        y = condition(x, p, self.walk, self.rng.normal(size=len(x)) * std)
        valid = self.rng.random() >= p.dropout_p
        row = {
            "run_id": state.run_id,
            "sensor_id": s.id,
            "frame_id": s.mount,
            "seq": self.seq,
            "sample_t_ns": state.t_ns,
            "available_t_ns": state.t_ns + p.latency_ms * 10**6,
            "model_id": s.plugin + "_v1",
            "schema_id": 1,
        }
        self.seq += 1
        return (
            row | dict(zip(self.fields, x.tolist())),
            row
            | {"valid": valid, "quality": "ok" if valid else "dropout"}
            | dict(zip(self.fields, y.tolist() if valid else [None] * len(x))),
        )


def samples(c, states):
    devices = [Sensor(c, s) for s in c.suite.sensors]
    for state in states:
        p = PhysicalInputs.from_state(state)
        for device in devices:
            pair = device.sample(state, p)
            if pair:
                yield pair
