"""Offline departure catalog. Angles and knots are confined to FlightGear adapters."""

from datetime import datetime, timedelta

# Threshold latitude and longitude (deg), true heading (deg), usable length cap (m).
# Conservative track limits from the bundled scenery, for simulation checks only.
FIELDS = {
    "PHNL": ("08R", 21.306803, -157.94585, 90.0, 3400),
    "PHTO": ("08", 19.721380, -155.0578595, 90.04, 2900),
    "PHKO": ("35", 19.7236935, -156.04714373, 4.77, 3400),
}
DESTINATIONS = ("PHNL", "PHTO", "PHKO", "PHOG", "PHLI")
OPTIONS = {
    "origin": tuple(FIELDS),
    "destination": DESTINATIONS,
    "hour_hst": (7, 9, 12, 15, 17, 19, 21),
    "visibility_m": (12000, 18000, 26000, 40000),
    "headwind_mps": (0, 1, 2, 3, 4),
    "traffic": (0, 1, 2),
}
# Event dependencies are fixed by the catalog, never by report text or a model.
# Current modes all act downstream of the flight dynamics and air-data inputs.
LOCKS = {"split": {}, "intermittent": {}, "outage": {}}


def streams(stream, seed):
    return {name: stream(seed, "conditions/" + name) for name in OPTIONS}


def draw(mode, rng):
    fixed = LOCKS[mode]
    context = {}
    for name, values in OPTIONS.items():
        if name in fixed:
            context[name] = fixed[name]
            continue
        if name == "origin":
            values = tuple(v for v in values if v != fixed.get("destination"))
        if name == "destination":
            values = tuple(v for v in values if v != context["origin"])
        context[name] = rng[name].choice(values)
    validate(mode, context)
    return context


def validate(mode, c):
    if (
        mode not in LOCKS
        or not isinstance(c, dict)
        or set(c) != set(OPTIONS)
        or any(
            type(c[k]) is not type(values[0]) or c[k] not in values
            for k, values in OPTIONS.items()
        )
        or c["origin"] == c["destination"]
        or any(c[k] != v for k, v in LOCKS[mode].items())
    ):
        raise ValueError("Invalid or incompatible departure conditions")


def departure(c):
    origin = c["origin"] if c else "PHNL"
    return origin + " " + FIELDS[origin][0]


def utc(c):
    return datetime(2025, 6, 15) + timedelta(hours=c["hour_hst"] + 10)


def arguments(c):
    airport = c["origin"]
    runway, _, _, heading, _ = FIELDS[airport]
    return [
        f"--airport={airport}",
        f"--runway={runway}",
        f"--start-date-gmt={utc(c):%Y:%m:%d:%H:%M:%S}",
        f"--wind={round(heading)}@{c['headwind_mps'] * 3600 / 1852:.5f}",
        f"--visibility={c['visibility_m']}",
        "--prop:string:/autopilot/route-manager/destination/airport="
        + c["destination"],
    ]
