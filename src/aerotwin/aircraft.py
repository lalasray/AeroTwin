"""AT1 adapter. Property access is fixed here, never supplied by an agent."""

import hashlib
import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

from .types import AircraftTruth

FT = 0.3048
PSF = 47.88025898033584
ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "assets/aircraft/AT1/AT1.xml"
PROPERTIES = {
    "altitude_m": ("position/h-sl-ft", FT),
    "speed_mps": ("velocities/vt-fps", FT),
    "lat_deg": ("position/lat-geod-deg", 1),
    "lon_deg": ("position/long-gc-deg", 1),
    "roll_rad": ("attitude/phi-rad", 1),
    "pitch_rad": ("attitude/theta-rad", 1),
    "yaw_rad": ("attitude/psi-rad", 1),
    "ambient_pa": ("atmosphere/P-psf", PSF),
    "drive": ("at/drive", 1),
    "climb_mps": ("velocities/h-dot-fps", FT),
    **{a + "_mps": ("velocities/" + a + "-fps", FT) for a in "uvw"},
    **{a + "_radps": ("velocities/" + a + "-rad_sec", 1) for a in "pqr"},
    **{a + "_radps2": ("accelerations/" + a + "dot-rad_sec2", 1) for a in "pqr"},
}
FORCES = ["forces/fb" + a + "-total-lbs" for a in "xyz"]
IC = {
    "ic/h-sl-ft": 3000,
    "ic/vt-fps": 160,
    "ic/alpha-deg": 1.7,
    "ic/gamma-deg": 0,
    "at/drive": 0.62,
}
ELEVATOR = "fcs/elevator-cmd-norm"
AILERON = "fcs/aileron-cmd-norm"
WIND = "atmosphere/wind-down-fps"
MASS = "inertia/mass-slugs"


@dataclass(frozen=True, kw_only=True)
class State(AircraftTruth):
    lat_deg: float
    lon_deg: float
    roll_rad: float
    pitch_rad: float
    yaw_rad: float
    ambient_pa: float
    drive: float
    climb_mps: float
    u_mps: float
    v_mps: float
    w_mps: float
    p_radps: float
    q_radps: float
    r_radps: float
    p_radps2: float
    q_radps2: float
    r_radps2: float
    fx_mps2: float
    fy_mps2: float
    fz_mps2: float


def clamp(value, lo=-1, hi=1):
    return min(hi, max(lo, value))


class JSBSim:
    def reset(self, c):
        os.environ["JSBSIM_DEBUG"] = "0"
        import jsbsim

        if (
            hashlib.sha256(MODEL.read_bytes()).hexdigest()
            != json.loads((ROOT / "assets/manifest.json").read_text())[0]["sha256"]
        ):
            raise ValueError("aircraft asset changed")
        self.run_id = c.run_id
        self.profile = c.simulation.segment == "profile"
        f = self.f = jsbsim.FGFDMExec(None)
        f.set_aircraft_path(str(MODEL.parents[1]))
        if not f.load_model("AT1"):
            raise RuntimeError("AT1 load failed")
        catalog = dict(s.split(" ") for s in f.get_property_catalog())
        for key in [*(v[0] for v in PROPERTIES.values()), *FORCES, MASS]:
            if "R" not in catalog.get(key, ""):
                raise RuntimeError("missing read property " + key)
        for key in [*IC, ELEVATOR, AILERON, WIND]:
            if "W" not in catalog.get(key, ""):
                raise RuntimeError("missing write property " + key)
        f.set_dt(1 / c.backend.physics_rate_hz)
        for key, val in IC.items():
            f[key] = val
        if not f.run_ic():
            raise RuntimeError("initialization failed")

    def control(self):
        f = self.f
        t = f.get_sim_time()
        # Original AT1-only profile. Smoothly changing virtual altitude reference.
        target = 3000.0
        if self.profile:
            target += max(0, min(100, 5 * (t - 5), 5 * (75 - t)))
        reference = (
            0.03
            + 0.0006 * (target - f["position/h-sl-ft"])
            - 0.009 * f["velocities/h-dot-fps"]
        )
        f[ELEVATOR] = clamp(
            2 * (f["attitude/theta-rad"] - reference) + 0.9 * f["velocities/q-rad_sec"]
        )
        f[AILERON] = clamp(-f["attitude/phi-rad"] - 0.3 * f["velocities/p-rad_sec"])
        f["at/drive"] = clamp(0.62 + 0.025 * (160 - f["velocities/vt-fps"]), 0, 1)

    def step(self, tick, t_ns):
        f = self.f
        self.control()
        if not f.run() or abs(f.get_sim_time() - t_ns / 1e9) > 1e-8:
            raise RuntimeError("physics step or clock failure")
        v = {k: f[p] * scale for k, (p, scale) in PROPERTIES.items()}
        v.update(
            {"f" + a + "_mps2": f[p] / f[MASS] * FT for a, p in zip("xyz", FORCES)}
        )
        if (
            not all(map(math.isfinite, v.values()))
            or abs(v["altitude_m"] - 914.4) > 50
            or abs(v["speed_mps"] - 48.768) > 8
            or max(abs(v[k]) for k in ("pitch_rad", "roll_rad")) > 0.35
        ):
            raise RuntimeError("outside AT1 model envelope")
        return State(run_id=self.run_id, tick=tick, t_ns=t_ns, model_id="AT1_v1", **v)

    def close(self):
        self.f = None
