"""Causal, low-rate virtual instruments derived from a verified A320 recording."""

import csv
import math
from itertools import pairwise
from pathlib import Path
from statistics import median

from aerotwin.capture.incident import KT, save, sha
from aerotwin.paths import CONFIG_DIR
from aerotwin.telemetry.details import states

JS = "/fdm/jsbsim/"
ADR = "/systems/navigation/"
PRESS = "/systems/pressurization/"
BUS = "/systems/electrical/bus/"
PFD = "/sim/aerotwin/"
PSI_PA = 6894.757293168
INHG_PA = 3386.389
FOOT_M = 0.3048
CONFIG = CONFIG_DIR / "sensor_config.json"


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return (y * w - z * v, z * u - x * w, x * v - y * u)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def rotate(matrix, vector):
    return tuple(dot(axis, vector) for axis in matrix)


def rigid(reference, omega, alpha, arm):
    tangent = cross(alpha, arm)
    centripetal = cross(omega, cross(omega, arm))
    return tuple(
        a + b + c for a, b, c in zip(reference, tangent, centripetal, strict=True)
    )


def validate(config):
    def vec(v):
        return len(v) == 3 and all(
            type(x) in (int, float) and math.isfinite(x) for x in v
        )

    m = config["body_to_sensor"]
    r = config["offset_from_jsbsim_eyepoint_frd_m"]
    lag = config["cabin_barometer_lag_s"]
    if config["schema"] != 1 or not vec(r) or len(m) != 3 or not all(vec(v) for v in m):
        raise ValueError("Invalid sensor geometry")
    if (
        any(
            abs(dot(a, b) - int(i == j)) > 1e-7
            for i, a in enumerate(m)
            for j, b in enumerate(m)
        )
        or dot(cross(m[0], m[1]), m[2]) < 0.999999
    ):
        raise ValueError("Sensor axes must be orthonormal and right-handed")
    if type(lag) not in (int, float) or not 0 <= lag <= 60:
        raise ValueError("Invalid sensor lag")


def barometer(prev, pressure, dt, tau):
    if pressure is None or pressure <= 0:
        return None
    if prev is None or tau == 0:
        return pressure
    return prev + (pressure - prev) * (-math.expm1(-dt / tau))


def imu(read, config):
    def triple(template, axes, scale=1):
        vals = tuple(read(JS + template.format(axis), scale) for axis in axes)
        if None in vals:
            raise ValueError("Missing rigid-body input")
        return vals

    omega = triple("velocities/{}i-rad_sec", "pqr")
    earth_relative = triple("velocities/{}-rad_sec", "pqr")
    derivative = triple("accelerations/{}dot-rad_sec2", "pqr")
    planet = tuple(i - e for i, e in zip(omega, earth_relative, strict=True))
    alpha = tuple(d - c for d, c in zip(derivative, cross(omega, planet), strict=True))
    # JSBSim already includes support force and the EYEPOINT lever arm.
    origin = triple("accelerations/a-pilot-{}-ft_sec2", "xyz", FOOT_M)
    acc = rigid(origin, omega, alpha, config["offset_from_jsbsim_eyepoint_frd_m"])
    axes = config["body_to_sensor"]
    # A separate consistency check uses CG force / mass and the structural datum.
    mass = read(JS + "inertia/mass-slugs")
    if not mass or mass <= 0:
        raise ValueError("No mass for motion check")
    cg = triple("inertia/cg-{}-in", "xyz", 0.0254)
    f = triple("forces/fb{}-total-lbs", "xyz", FOOT_M / mass)
    pred = rigid(f, omega, alpha, (cg[0], -cg[1], cg[2]))
    residual = max(abs(p - o) for p, o in zip(pred, origin, strict=True))
    return rotate(axes, acc), rotate(axes, omega), residual


def derive(data, config):
    validate(config)
    indices = {k: i for i, k in enumerate(data["names"])}
    results = []
    errors = []
    prev_time = None
    cabin = None
    for t, state in states(len(indices), data["samples"]):

        def read(key, scale=1.0, row=state):
            if key not in indices or row[indices[key]] in (None, ""):
                return None
            try:
                x = float(row[indices[key]]) * scale
            except ValueError:
                return None
            return x if math.isfinite(x) else None

        dt = 0 if prev_time is None else t - prev_time
        if dt <= 0 and prev_time is not None:
            raise ValueError("Non-increasing sample clock")
        prev_time = t
        acc, gyro, error = imu(read, config)
        errors.append(error)
        out = {"elapsed_ms": t, "interval_ms": dt or None}
        for axis, a, g in zip("xyz", acc, gyro, strict=True):
            out[f"accel_{axis}_mps2"] = a
            out[f"gyro_{axis}_radps"] = g
        cabin = barometer(
            cabin,
            read(PRESS + "cabinpsi", PSI_PA),
            dt / 1000,
            config["cabin_barometer_lag_s"],
        )
        outside = read(PRESS + "ambientpsi", PSI_PA)
        outside = outside if outside and outside > 0 else None
        out.update(
            cabin_pa=cabin,
            ambient_pa=outside,
            differential_pa=cabin - outside if cabin and outside else None,
            cabin_valid=int(cabin is not None),
        )
        for i in (1, 2, 3):
            out[f"total_{i}_pa"] = read(ADR + f"probes/pitot-{i}", INHG_PA)
            out[f"static_{i}_pa"] = read(ADR + f"probes/static-{i}", INHG_PA)
            out[f"cas_{i}_mps"] = read(ADR + f"adr/output/cas-{i}", KT)
            out[f"aoa_{i}_rad"] = read(ADR + f"probes/aoa-{i}", math.pi / 180)
        for key in ("ac-1", "ac-2", "dc-1", "dc-2", "ac-ess"):
            out[key.replace("-", "_") + "_v"] = read(BUS + key)
        for key in ("latitude", "longitude"):
            out[key + "_rad"] = read(f"/position/{key}-deg", math.pi / 180)
        for key in ("pitch", "roll", "heading"):
            out[key + "_rad"] = read(f"/orientation/{key}-deg", math.pi / 180)
        out["altitude_m"] = read("/position/altitude-ft", FOOT_M)
        out["ground_speed_mps"] = read("/velocities/groundspeed-kt", KT)
        out["vertical_speed_mps"] = read("/velocities/vertical-speed-fps", FOOT_M)
        for side in ("left", "right"):
            out[side + "_display_mps"] = read(PFD + side + "-shown", KT)
        results.append(out)
    gaps = [b["elapsed_ms"] - a["elapsed_ms"] for a, b in pairwise(results)]
    if not gaps or max(errors) > 0.25:
        raise ValueError("Rigid-body consistency check failed")
    return results, {
        "max_reference_error_mps2": max(errors),
        "median_interval_ms": median(gaps),
        "max_interval_ms": max(gaps),
        "samples": len(results),
        "invalid_cabin_ms": [v["elapsed_ms"] for v in results if not v["cabin_valid"]],
    }


def export(dest, data, config):
    rows, quality = derive(data, config)
    target = dest / "sensors.csv"
    with target.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    save(
        dest / "sensor-info.json",
        {
            "config": config,
            "quality": quality,
            "source_sha256": sha(dest / "properties.txt"),
            "csv_sha256": sha(target),
            "implementation_sha256": sha(Path(__file__)),
            "clock": "Original nonuniform property snapshots in ms relative to camera start. Negative times are pre-roll.",
            "validity": "Blank if missing. Cabin pressure must be positive. Values are simulator measurements or model-derived, without added noise.",
            "imu": "F1 uncalibrated rigid mount. FRD axes. JSBSim EYEPOINT specific force translated by angular acceleration and centripetal terms. Inertial angular rates.",
            "barometer": "F1 simulated shared cabin pressure from /systems/pressurization, separate from outside static. Optional exact first-order sensor response.",
            "air_data": "F1 /systems/navigation/probes and adr/output. Three simulated channels share a model. Display inputs are measured after the adapter.",
            "electrical": "F1 simulated /systems/electrical/bus voltages.",
            "telemetry": "F1 simulator navigation reference from position, orientation, velocities. Angles in radians. No GNSS errors modeled.",
        },
    )
    return {"quality": quality, "rows": rows}
