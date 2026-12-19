"""Virtual crew wearables evaluated on FlightGear's irregular simulation clock."""

import csv

import numpy as np

from aerotwin.capture import incident as fg
from aerotwin.telemetry.sensors import FOOT_M

ROLES = {"pf": "captain", "pm": "first-officer"}
# Flight deck to aircraft axes. Translate to the airframe origin before rotation.
FLIP = np.array([-1.0, 1.0, -1.0])
DECK = np.array([-16.47411, -0.00015, 0.83109 - 0.09483])
# Approximate fixation points in the flight deck (aft, starboard, up), metres.
POINTS = {
    "left PFD": [-0.575, -0.577, 0.28],
    "right PFD": [-0.575, 0.577, 0.28],
    "centre instruments": [-0.57, 0, 0.27],
    "chronometer": [-0.369, 0.311, 0.482],
    "gear selector": [-0.493, 0.143, 0.105],
}


def rotation(yaw, pitch, roll=0):
    """Local forward/right/down axes as columns in parent coordinates."""
    y, p, r = np.deg2rad(np.broadcast_arrays(yaw, pitch, roll))
    a, b, c = np.cos([y, p, r])
    d, e, f = np.sin([y, p, r])
    return np.stack(
        [
            a * b,
            a * e * f - d * c,
            a * e * c + d * f,
            d * b,
            d * e * f + a * c,
            d * e * c - a * f,
            -e,
            b * f,
            b * c,
        ],
        axis=-1,
    ).reshape(y.shape + (3, 3))


def rotate(matrix, vectors):
    return np.einsum("...ij,...j->...i", matrix, vectors)


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def inertial(t, velocity, offset, orientation):
    """Offset and orientation are in NED. Resolve specific force and angular rate in the band frame."""
    dt = np.diff(t)
    if len(t) < 5 or np.any(dt <= 0):
        raise ValueError("Invalid wearable clock")

    def derivative(a):
        return np.gradient(a, t, axis=0)

    transpose = orientation.swapaxes(-2, -1)
    acceleration = derivative(velocity) + derivative(derivative(offset))
    acc = rotate(transpose, acceleration - [0, 0, 9.80665])
    spin = transpose @ derivative(orientation)
    skew = (spin - spin.swapaxes(-2, -1)) * 0.5
    gyro = skew[:, [2, 0, 1], [1, 2, 0]]
    values = np.column_stack([acc, gyro])
    # Second derivative needs two unbroken samples on each side.
    valid = np.zeros(len(t), bool)
    valid[2:-2] = np.all(
        np.lib.stride_tricks.sliding_window_view(dt, 4) <= 0.25, axis=1
    )
    valid &= np.isfinite(values).all(axis=1)
    return values, valid


def body(samples, key):
    position = np.array([[r[key + "-" + axis] for axis in "xyz"] for r in samples])
    orientation = rotation(
        [r[key + "-yaw"] for r in samples], [r[key + "-pitch"] for r in samples]
    )
    return position, orientation


def timestamps(r, origin, epoch):
    t = r["now"]
    return {"sim_ms": t, "elapsed_ms": t - origin, "event_ms": t - epoch}


def vector(key, xyz, suffix=""):
    return {
        key + "_" + axis + suffix: value for axis, value in zip("xyz", xyz, strict=True)
    }


def deck_origin(info):
    boeing = (info or {}).get("requested", {}).get("aircraft") == "777-300ER"
    return np.array([-28.2881, 0, 0.035]) if boeing else DECK


def wrist_signals(samples, info=None):
    info = info or {}
    driven = not info.get("native", True)
    deck = deck_origin(info)

    def read(key):
        return np.array([r[key] for r in samples])

    t = read("now") / 1000.0
    aircraft = rotation(read("heading"), read("pitch"), read("roll"))
    speed = read("gs") * fg.KT
    # Driven poses set heading and ground speed directly. FG's track property
    # still describes its suspended flight dynamics model.
    track = np.deg2rad(read("heading" if driven else "track"))
    velocity = np.column_stack(
        [speed * np.cos(track), speed * np.sin(track), -read("vz-fps") * FOOT_M]
    )
    for role, name in ROLES.items():
        for side in ("left", "right"):
            elbow, forearm = body(samples, role + "-" + side[0] + "f")
            # The housing is 30 mm proximal to the wrist on the forearm mesh.
            position = elbow + rotate(forearm, [0.235, 0, -0.0425]) * FLIP
            offset = rotate(aircraft, (position + deck) * FLIP)
            values, valid = inertial(t, velocity, offset, aircraft @ forearm)
            if driven:
                # Reject derivatives across the startup repositioning and terminal hold.
                active = np.array(
                    [
                        r["now"] >= info["epoch"] and "terminal-ms" not in r
                        for r in samples
                    ]
                )
                valid[2:-2] &= np.lib.stride_tricks.sliding_window_view(active, 5).all(
                    axis=1
                )
                valid &= read("now") >= info["epoch"] + 250
            yield (name, side), (position, values, valid)


def gaze(samples, role, labels, info=None):
    deck = deck_origin(info)
    neck, head = body(samples, role + "-head")
    eyes = neck + rotate(head, [0.091, 0, -0.126]) * FLIP
    old = np.array([-1.0, 0, 0])
    start = old
    previous = None
    for i, (r, label) in enumerate(zip(samples, labels, strict=True)):
        target = label["target"]
        if previous != target:
            start = old
            previous = target
        # Eyes lead the slower neck motion. Blinks remove the ray and fixation.
        age = r["now"] - r[role + "-look-ms"]
        f = min(1.0, max(0.0, (age - 45) / 95))
        f = f * f * (3 - 2 * f)
        if target.startswith("traffic "):
            # For near passes the pilot's eye can be tens of metres
            # forward of the aircraft reference point.
            point = np.array(
                [
                    -r[role + "-traffic-forward"],
                    r[role + "-traffic-right"],
                    r[role + "-traffic-up"],
                ]
            )
            goal = unit(point - deck - eyes[i])
        elif target == "forward":
            goal = np.array([-1.0, 0, 0])
        else:
            goal = unit(POINTS[target] - eyes[i])
        ray = unit((1 - f) * start + f * goal)
        old = ray
        local = head[i].T @ (FLIP * ray)
        yaw = np.degrees(np.arctan2(local[1], local[0]))
        pitch = np.degrees(np.arcsin(np.clip(-local[2], -1, 1)))
        blink = bool(r[role + "-blink"])
        settled = bool(r[role + "-settled"])
        if blink and label["evidence"]:
            raise ValueError("Pilot used a display during a blink")
        yield {
            "target": target,
            "phase": "blink"
            if blink
            else "saccade"
            if f < 1
            else "fixation"
            if settled
            else "settling",
            "valid": int(not blink),
            "head_settled": int(settled),
            "state": label["state"],
            "evidence": label["evidence"],
            "startle": r[role + "-startle"],
            "head_yaw_deg": r[role + "-head-yaw"],
            "head_pitch_deg": r[role + "-head-pitch"],
            "eye_yaw_deg": None if blink else yaw,
            "eye_pitch_deg": None if blink else pitch,
            **vector("origin", eyes[i], "_m"),
            **vector("ray", [None] * 3 if blink else ray),
        }


def export(dest, samples, origin, epoch, labels, info=None):
    channels = dict(wrist_signals(samples, info))
    looks = {role: gaze(samples, role, labels[role], info) for role in ROLES}
    invalid = [None] * 6
    counts = {}
    with (
        (dest / "wrist-imu.csv").open("w", encoding="utf8", newline="") as fp,
        (dest / "gaze.csv").open("w", encoding="utf8", newline="") as eye,
    ):
        for i, r in enumerate(samples):
            stamp = timestamps(r, origin, epoch)
            for (name, side), (positions, values, valid) in channels.items():
                v = values[i] if valid[i] else invalid
                row = (
                    stamp
                    | {"pilot": name, "wrist": side, "valid": int(valid[i])}
                    | vector("position", positions[i], "_m")
                    | vector("accel", v[:3], "_mps2")
                    | vector("gyro", v[3:], "_radps")
                )
                if i == 0 and not counts:
                    imu = csv.DictWriter(fp, fieldnames=list(row))
                    imu.writeheader()
                imu.writerow(row)
                key = name + "-" + side
                counts[key] = counts.get(key, 0) + int(valid[i])
            for role, name in ROLES.items():
                row = stamp | {"pilot": name} | next(looks[role])
                if i == 0 and role == "pf":
                    tracker = csv.DictWriter(eye, fieldnames=list(row))
                    tracker.writeheader()
                tracker.writerow(row)
    if not all(counts.values()):
        raise ValueError("Missing valid wrist samples")
    return {
        "source": "Synthetic kinematics and modeled gaze from recorded crew poses",
        "imu_rows": len(samples) * 4,
        "imu_valid": counts,
        "gaze_rows": len(samples) * 2,
    }
