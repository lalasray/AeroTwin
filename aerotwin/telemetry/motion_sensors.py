"""Virtual co-located cockpit IMU from rendered state, in forward/right/down axes."""

import csv

import numpy as np

from aerotwin.capture import incident as fg
from aerotwin.telemetry.sensors import FOOT_M, INHG_PA, PSI_PA


def derive(samples, native, field_pa=None):
    def read(k):
        return np.array([r.get(k, np.nan) for r in samples], dtype=float)

    t = read("now") / 1000
    if len(t) < 4 or np.any(np.diff(t) <= 0):
        raise ValueError("Non-increasing motion clock")
    heading, pitch, roll = np.deg2rad([read(k) for k in ("heading", "pitch", "roll")])
    track = np.deg2rad(read("track")) if native else heading
    speed = read("gs") * fg.KT
    velocity = np.stack(
        (speed * np.cos(track), speed * np.sin(track), -read("vz-fps") * FOOT_M), axis=1
    )

    def derivative(v):
        return np.gradient(v, t, axis=0)

    # Rows of the NED-to-body rotation matrix, yaw then pitch then roll.
    h, p, r = map(np.cos, (heading, pitch, roll))
    a, b, c = map(np.sin, (heading, pitch, roll))
    rot = np.array(
        [
            [p * h, p * a, -b],
            [c * b * h - r * a, c * b * a + r * h, c * p],
            [r * b * h + c * a, r * b * a - c * h, r * p],
        ]
    ).transpose(2, 0, 1)
    specific = derivative(velocity) - np.array([0, 0, 9.80665])
    acc = np.einsum("nij,nj->ni", rot, specific)
    dp, dr, dh = (
        derivative(np.unwrap(pitch)),
        derivative(np.unwrap(roll)),
        derivative(np.unwrap(heading)),
    )
    gyro = np.column_stack([dr - b * dh, r * dp + c * p * dh, -c * dp + r * p * dh])
    outside = read("pressure-inhg") * INHG_PA
    cabin = read("cabin-psi") * PSI_PA
    # Separate research channel. Its initial condition uses field pressure when
    # available. This never fills a missing native cabin property.
    model = None
    valid = np.all(np.isfinite(acc), axis=1) & np.all(np.isfinite(gyro), axis=1)
    bad = np.diff(t) > 0.25
    valid[:-1] &= ~bad
    valid[1:] &= ~bad
    valid[[0, -1]] = False
    # No derivatives across insertion, capture gaps or terminal holds.
    valid &= t - t[0] >= 0.25
    valid &= ~np.isfinite(read("terminal-ms"))
    if not np.any(valid) or not np.any(np.isfinite(outside) & (outside > 0)):
        raise ValueError("Insufficient IMU or barometer inputs")
    for i, row in enumerate(samples):
        usable = bool(valid[i])
        values = {"sim_ms": row["now"], "imu_valid": int(usable)}
        for j, key in enumerate("xyz"):
            values[f"accel_{key}_mps2"] = acc[i, j] if usable else None
            values[f"gyro_{key}_radps"] = gyro[i, j] if usable else None
        values["ambient_pa"] = outside[i] if outside[i] > 0 else None
        values["cabin_pa"] = cabin[i] if cabin[i] > 0 else None
        values["cabin_valid"] = int(cabin[i] > 0)
        modeled = None
        if outside[i] > 0:
            if field_pa is None:
                field_pa = outside[i]
            target = outside[i] + min(55000, max(0, 0.75 * (field_pa - outside[i])))
            if model is None:
                model = target
            else:
                dt = t[i] - t[i - 1]
                model += np.clip((target - model) * dt / (dt + 4), -30 * dt, 30 * dt)
            modeled = model
        values["cabin_model_pa"] = modeled
        yield values


def export(dest, packets, info, origin):
    samples = [
        s
        for _, s in packets
        if info["epoch"] <= s["now"] <= info["epoch"] + info["duration_ms"]
    ]
    initial = [
        r["pressure-inhg"] * INHG_PA
        for _, r in packets
        if r["now"] < info["epoch"] and r.get("pressure-inhg", 0) > 0
    ]
    rows = [
        {"elapsed_ms": r["sim_ms"] - origin, **r}
        for r in derive(samples, info["native"], initial[-1] if initial else None)
    ]
    target = dest / ("motion-sensors.csv" if info["native"] else "sensors.csv")
    with target.open("w", encoding="utf8", newline="") as out:
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    meta = {
        "cabin_model": "Separate synthetic pressure schedule. Target ambient plus 75% of field-to-ambient pressure drop capped at 55 kPa. Four second lag, 30 Pa/s rate limit. No aircraft calibration.",
        "kinematics": consistency(samples),
        "file": target.name,
        "sha256": fg.sha(target),
        "rows": len(rows),
        "imu_valid": sum(r["imu_valid"] for r in rows),
        "cabin_valid": sum(r["cabin_valid"] for r in rows),
        "method": "Kinematic estimate at the driven pose reference. NED velocities differentiated on simulator time, gravity removed, rotated into FRD. Gyro from Euler rates. No lever arm, vibration, Earth rotation or noise model. Ambient simulator pressure. Missing cabin pressure is blank.",
        "source_sha256": fg.sha(dest / "clock.txt"),
    }
    fg.save(
        dest / ("motion-sensor-info.json" if info["native"] else "sensor-info.json"),
        meta,
    )
    return meta


def consistency(samples):
    """Compare simulator velocity to one-second displacement, independent of IMU."""
    horizontal = []
    vertical = []
    start = 0
    for i, b in enumerate(samples):
        a = samples[start]
        dt = (b["now"] - a["now"]) / 1000
        if dt < 1:
            continue
        phi0, phi1 = np.deg2rad([a["lat"], b["lat"]])
        dl = np.deg2rad(b["lon"] - a["lon"])
        hav = (
            np.sin((phi1 - phi0) / 2) ** 2
            + np.cos(phi0) * np.cos(phi1) * np.sin(dl / 2) ** 2
        )
        distance = 12742000 * np.arcsin(np.sqrt(min(1, hav)))
        delta_z = (b["alt-ft"] - a["alt-ft"]) * FOOT_M
        horizontal.append(abs(distance / dt - 0.5 * fg.KT * (a["gs"] + b["gs"])))
        vertical.append(abs(delta_z / dt - 0.5 * FOOT_M * (a["vz-fps"] + b["vz-fps"])))
        start = i
    if not horizontal:
        raise ValueError("Not enough motion for an independent velocity check")
    h, v = float(np.median(horizontal)), float(np.median(vertical))
    if not np.isfinite(h + v) or h > 2 or v > 1:
        raise ValueError(f"Motion and velocity disagree ({h:.3f}, {v:.3f} m/s)")
    return {
        "intervals": len(horizontal),
        "horizontal_median_error_mps": h,
        "vertical_median_error_mps": v,
    }
