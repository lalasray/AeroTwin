"""Synthetic local traffic and rollout experiments. All distances in m, times in ms."""

import csv
import hashlib
import io
import json
import math
import random
import zipfile
from collections import Counter
from itertools import combinations
from pathlib import Path

from aerotwin.scenarios import scenario_bank as bank

DT = 200
AIR = "Traffic and separation"
ROLL = "Uneven braking response"
RUNWAY = "Runway occupancy conflict"
WING = "Wingtip clearance alert"
MODES = ("Automatic", "Early", "Delayed", "Unavailable")
OUTCOMES = (
    "Successful recovery",
    "Partial recovery",
    "Unresolved emergency",
    "Near miss",
    "Aircraft damage",
    "Accident",
    "Multi-aircraft collision",
)
# Synthetic center-distance envelopes, not mesh intersections or type data.
RADII = {bank.AIRBUS: 18, bank.BOEING: 32}
COLUMNS = ["east_m", "north_m", "up_m", "east_mps", "north_mps", "up_mps", "response"]
VERSION = "local-encounter-v1"


def supported(p):
    return p["category"] == AIR or p["settings"]["profile"] in (ROLL, RUNWAY, WING)


def controls(p):
    if not supported(p):
        return {}
    v = p["settings"]
    count = 1 if v["profile"] == ROLL else v["traffic"] + 1
    choices = {"response_A": MODES}
    for i in range(1, count):
        key = chr(65 + i)
        choices["model_" + key] = ("Automatic", bank.AIRBUS, bank.BOEING)
        choices["response_" + key] = MODES
    return choices


def random_stream(plan, key):
    return random.Random(
        hashlib.sha256(f"{VERSION}/{plan['seed']}/{key}".encode()).digest()
    )


def setup(plan, overrides):
    opts = controls(plan)
    if (
        not opts
        or not isinstance(overrides, dict)
        or any(k not in opts or v not in opts[k] for k, v in overrides.items())
    ):
        raise ValueError("Unsupported encounter or participant settings")
    v = plan["settings"]
    profile = v["profile"]
    airborne = plan["category"] == AIR
    rollout = profile == ROLL
    count = 1 if rollout else 1 + v["traffic"]
    rng = random_stream(plan, "geometry")
    crossing = rng.uniform(12, 24) if airborne else rng.uniform(20, 28)
    angle = math.radians(
        rng.uniform(14, 30)
        if profile == "Parallel approach proximity"
        else rng.uniform(70, 112)
    )
    conditions = {
        "Fair": 1.0,
        "Rain": 0.72,
        "Haze": 0.9,
        "Fog": 0.85,
        "Overcast": 1.0,
        "Thunderstorm": 0.65,
        "Snow": 0.48,
    }
    grip = conditions[v["weather"]]
    scene = {
        "kind": "rollout" if rollout else "airborne" if airborne else "surface",
        "duration_ms": 40000,
        "onset_ms": v["onset_ms"],
        "actors": [],
    }
    if "hour_utc" in v:
        scene["environment"] = {k: v[k] for k in sorted(bank.world.KEYS)}
        if scene["kind"] == "surface":
            scene["visual_range_m"] = v["visibility_m"]
    if rollout:
        scene["boundary_m"] = round(rng.uniform(820, 1650), 1)
        scene["impact_threshold_mps"] = 14
    else:
        scene["near_margin_m"] = 110 if airborne else 26
        scene["warning_margin_m"] = 240 if airborne else 60
    for i in range(count):
        key = chr(65 + i)
        stream = random_stream(plan, key)
        default_model = (
            stream.choice([bank.AIRBUS, bank.BOEING]) if i else v["aircraft"]
        )
        model = overrides.get("model_" + key, "Automatic")
        if i == 0:
            model = v["aircraft"]
        elif model == "Automatic":
            model = default_model
        response = overrides.get("response_" + key, "Automatic")
        # A separate random draw for each delayed controller. Changing policy
        # never changes placement, initial velocity or other controllers.
        delay = round((stream.uniform(0, 10) + v["strength"] * 1.3) * 1000 / DT) * DT
        delay = {"Early": 400, "Delayed": 14000, "Unavailable": None}.get(
            response, delay
        )
        if rollout:
            speed = stream.uniform(50, 71) - v["headwind_mps"]
            pos = [0.0, 0.0, 0.0]
            vel = [speed, 0.0, 0.0]
            accel = grip * stream.uniform(2.1, 3.8)
        else:
            speed = stream.uniform(72, 106) if airborne else stream.uniform(5, 10)
            if profile == RUNWAY and i == 0:
                speed = stream.uniform(33, 55)
            if profile == WING:
                speed = stream.uniform(3.5, 7.5)
            direction = (0, angle, -angle)[i]
            east, north = math.cos(direction), math.sin(direction)
            delta = 0 if i == 0 else stream.uniform(-1, 1) * (2.2 if airborne else 6)
            if i == 2:
                delta += stream.choice([-1, 1]) * 5
            miss = 0 if i == 0 else stream.uniform(-1, 1) * (130 if airborne else 42)
            height = 0
            if airborne and i:
                height = stream.uniform(-1, 1) * stream.choice([6, 12, 30, 95])
            pos = [
                -speed * (crossing + delta) * east - miss * north,
                -speed * (crossing + delta) * north + miss * east,
                height,
            ]
            vel = [speed * east, speed * north, 0.0]
            accel = (
                stream.uniform(1.1, 2.0)
                if airborne
                else grip * stream.uniform(1.3, 3.1)
            )
        sensor_delay = 0
        if i == 0 and profile == "Traffic track dropout":
            sensor_delay = v["first_ms"]
        bias = 0
        if i == 0 and profile == "Altitude report discrepancy":
            bias = stream.choice([-1, 1]) * v["strength"] * 20
        scene["actors"].append(
            {
                "id": key,
                "aircraft": model,
                "policy": response,
                "delay_ms": delay,
                "track_gap_ms": sensor_delay,
                "height_bias_m": bias,
                "position_m": pos,
                "velocity_mps": vel,
                "response_accel_mps2": accel,
                "radius_m": RADII[model],
                "vertical_radius_m": 6 if model == bank.AIRBUS else 9,
            }
        )
    # Rewind the entire scene if any pair would start in or immediately
    # enter the largest supported contact envelope. Keep the geometry intact.
    actors = scene["actors"]
    for lead in range(0, 31000, 5000):
        if all(
            sweep(
                difference(a["position_m"], b["position_m"]),
                [6 * x for x in difference(a["velocity_mps"], b["velocity_mps"])],
                64,
                18,
            )
            is None
            for a, b in combinations(actors, 2)
        ):
            scene["duration_ms"] += lead
            break
        for a in actors:
            a["position_m"] = [
                x - 5 * v
                for x, v in zip(a["position_m"], a["velocity_mps"], strict=True)
            ]
    else:
        raise ValueError("Unable to initialize separated participants")
    scene["version"] = VERSION
    scene["step_ms"] = DT
    return scene


def closest(r, d, scale):
    """Minimum scaled squared distance and first envelope crossing on one segment."""
    x, y, z = r[0], r[1], r[2] * scale
    u, v, w = d[0], d[1], d[2] * scale
    a = u * u + v * v + w * w
    b = x * u + y * v + z * w
    start = x * x + y * y + z * z
    t = max(0.0, min(1.0, -b / a)) if a else 0.0
    return (x + u * t) ** 2 + (y + v * t) ** 2 + (z + w * t) ** 2, t, a, b, start


def sweep(r, d, radius, vertical):
    dist, t, a, b, start = closest(r, d, radius / vertical)
    if start <= radius**2:
        return 0.0
    if dist > radius**2 or t == 0:
        return None
    return min(
        1.0, max(0.0, (-b - math.sqrt(max(0.0, b * b - a * (start - radius**2)))) / a)
    )


def difference(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def advance(scene, actor, state, active, index):
    x, y, z, vx, vy, vz = state
    dt = DT / 1000
    accel = actor["response_accel_mps2"]
    if scene["kind"] == "airborne":
        # The three controllers have distinct target vertical rates.
        target = (5, -5, 9)[index] if active else 0
        new_vz = vz + max(-accel * dt, min(accel * dt, target - vz))
        return [x + vx * dt, y + vy * dt, z + (vz + new_vz) * dt / 2, vx, vy, new_vz]
    roll = scene["kind"] == "rollout"
    speed = math.hypot(vx, vy)
    decel = accel if active else 0.48 if roll else 0
    end_speed = max(0.0, speed - decel * dt)
    factor = end_speed / speed if speed else 0.0
    dx, dy = vx * factor, vy * factor
    if roll:
        # Small synthetic lateral drift from the unequal response, damped
        # once the fallback channel is active.
        dy = min(end_speed * 0.03, vy + 0.13 * dt) if not active else vy * 0.78
        dx = math.sqrt(max(0.0, end_speed**2 - dy**2))
    return [x + (vx + dx) * dt / 2, y + (vy + dy) * dt / 2, 0.0, dx, dy, 0.0]


def run(scene, trace=True):
    """The integrator sees only geometry and controller parameters, never a requested ending."""
    actors = scene["actors"]
    states = [a["position_m"] + a["velocity_mps"] for a in actors]
    pairs = list(combinations(range(len(actors)), 2))
    roll = scene["kind"] == "rollout"
    detected = [None] * len(actors)
    active = [False] * len(actors)
    events = []
    frames = []
    nearest = math.inf
    closest_pair = None
    closest_ms = 0
    hit = None
    t = 0

    def event(text):
        events.append([t, text])

    def record():
        if trace:
            frames.append(
                [
                    t,
                    *[
                        [round(x, 5) for x in s] + [int(flag)]
                        for s, flag in zip(states, active, strict=True)
                    ],
                ]
            )

    event("Uneven braking begins" if roll else "Traffic encounter begins")
    while t < scene["duration_ms"]:
        for i, a in enumerate(actors):
            if detected[i] is None and t >= a["track_gap_ms"]:
                for j, other in enumerate(actors):
                    if i == j:
                        continue
                    r = difference(states[i], states[j])
                    v = difference(states[i][3:], states[j][3:])
                    den = v[0] ** 2 + v[1] ** 2
                    tau = -(r[0] * v[0] + r[1] * v[1]) / den if den else -1
                    if (
                        0 < tau <= 15
                        and math.hypot(r[0], r[1])
                        <= scene.get("visual_range_m", math.inf)
                        and math.hypot(r[0] + tau * v[0], r[1] + tau * v[1])
                        < a["radius_m"] + other["radius_m"] + scene["warning_margin_m"]
                        and abs(r[2] + tau * v[2] + a["height_bias_m"]) < 80
                    ):
                        detected[i] = t
                        break
                if roll:
                    detected[i] = t
                if detected[i] is not None:
                    event(
                        a["id"] + " detects a conflict"
                        if not roll
                        else "A detects reduced deceleration"
                    )
            if (
                not active[i]
                and detected[i] is not None
                and a["delay_ms"] is not None
                and t >= detected[i] + a["delay_ms"]
            ):
                active[i] = True
                event(a["id"] + " responds")
        record()
        future = [
            advance(scene, a, states[i], active[i], i) for i, a in enumerate(actors)
        ]
        fraction = 1.0
        if roll:
            x = states[0][0]
            if future[0][0] >= scene["boundary_m"]:
                fraction = (scene["boundary_m"] - x) / (future[0][0] - x)
                hit = "A / boundary"
        else:
            measures = []
            for i, j in pairs:
                a, b = actors[i], actors[j]
                r = difference(states[i], states[j])
                delta = difference(difference(future[i], future[j]), r)
                radius = a["radius_m"] + b["radius_m"]
                vertical = a["vertical_radius_m"] + b["vertical_radius_m"]
                contact = sweep(r, delta, radius, vertical)
                pair = a["id"] + " / " + b["id"]
                if contact is not None and contact <= fraction:
                    fraction = contact
                    hit = pair
                measures.append((r, delta, radius, vertical, pair))
            for r, delta, radius, vertical, pair in measures:
                dist, where, *_ = closest(
                    r, [d * fraction for d in delta], radius / vertical
                )
                margin = math.sqrt(dist) - radius
                if margin < nearest:
                    nearest = margin
                    closest_pair = pair
                    closest_ms = t + round(where * fraction * DT)
        if hit:
            states = [
                [x + (y - x) * fraction for x, y in zip(s, f, strict=True)]
                for s, f in zip(states, future, strict=True)
            ]
            t += max(1, round(fraction * DT))
            break
        states = future
        t += DT
        if all(math.hypot(s[3], s[4]) < 0.01 for s in states):
            break
    record()
    result = {"end_ms": t, "contact": hit, "detected_ms": detected}
    if roll:
        residual = math.hypot(*states[0][3:5])
        remaining = scene["boundary_m"] - states[0][0]
        result.update(speed_mps=round(residual, 4), remaining_m=round(remaining, 3))
        if hit:
            outcome = (
                "Accident"
                if residual >= scene["impact_threshold_mps"]
                else "Aircraft damage"
            )
            event("Boundary contact at " + str(round(residual, 1)) + " m/s")
        elif residual >= 0.01:
            outcome = "Unresolved emergency"
        else:
            outcome = "Partial recovery" if remaining < 120 else "Successful recovery"
    else:
        result.update(
            closest_pair=closest_pair,
            closest_ms=closest_ms,
            scaled_margin_m=round(max(0, nearest), 4),
        )
        if hit:
            outcome = "Multi-aircraft collision"
            event("Contact envelopes meet for " + hit)
        elif nearest < scene["near_margin_m"]:
            outcome = "Near miss"
        elif nearest < scene["warning_margin_m"]:
            outcome = "Partial recovery"
        else:
            outcome = "Successful recovery"
        if not hit:
            events.append([closest_ms, "Closest approach for " + closest_pair])
    event(outcome)
    result["outcome"] = outcome
    return {
        "scene": scene,
        "columns": COLUMNS,
        "frames": frames,
        "events": sorted(events, key=lambda row: row[0]),
        "result": result,
    }


def simulate(plan, overrides=None, trace=True):
    run_data = run(setup(plan, {} if overrides is None else overrides), trace)
    return {
        "plan_id": plan["id"],
        "profile": plan["settings"]["profile"],
        "settings": overrides or {},
        **run_data,
    }


def telemetry(data):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(["t_ms", "actor", *COLUMNS])
    for t, *states in data["frames"]:
        for actor, state in zip(data["scene"]["actors"], states, strict=True):
            writer.writerow([t, actor["id"], *state])
    return stream.getvalue()


def key(store):
    return bank.digest([store.meta, bank.incident.sha(Path(__file__))])[:24]


def batch(store, archive=None):
    entries = []
    for topic in ("Runway events", AIR, "Contact and collision"):
        for n, line in enumerate(
            (store.root / bank.filename(topic)).read_bytes().splitlines(), 1
        ):
            plan = json.loads(line)
            if not supported(plan):
                continue
            data = simulate(plan, trace=archive is not None)
            result = data["result"]
            total = len(data["scene"]["actors"])
            entry = {
                "category": topic,
                "number": n,
                "aircraft": total,
                "outcome": result["outcome"],
                "id": plan["id"],
            }
            if archive is not None:
                name = plan["id"]
                archive.writestr(name + "/telemetry.csv", telemetry(data))
                del data["frames"]
                archive.writestr(name + "/encounter.json", json.dumps(data))
            entries.append(entry)
    return {
        "version": VERSION,
        "key": key(store),
        "counts": dict(Counter(e["outcome"] for e in entries)),
        "entries": entries,
        "scope": "Synthetic motion, independent responses and approximate contact envelopes in a local east/north/up frame. Times in ms since the first cue. No FlightGear video or post-impact dynamics.",
    }


def export(store, path):
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as z:
        index = batch(store, z)
        z.writestr("manifest.json", json.dumps(index))
    with zipfile.ZipFile(path) as z:
        if z.testzip() or len(z.namelist()) != 1 + 2 * len(index["entries"]):
            raise ValueError("Encounter archive verification failed")
    return index
