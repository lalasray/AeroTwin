"""Offline route selection and synthetic weather for Studio's worldwide plans."""

import json
import math
import random
from functools import cache
from pathlib import Path

CATALOG = Path(__file__).parent / "catalog" / "airports.json"
AIRPORTS = json.loads(CATALOG.read_bytes())["airports"]
PRESETS = {
    # visibility in m, cloud cover in eighths, base in m AGL, temperature in C
    "Fair": ((10000, 60000), (0, 3), (1200, 4500), (0, 36)),
    "Overcast": ((6000, 30000), (7, 8), (200, 1800), (-10, 30)),
    "Haze": ((1000, 8000), (0, 6), (300, 3000), (2, 40)),
    "Fog": ((50, 950), (7, 8), (0, 150), (-5, 20)),
    "Rain": ((800, 12000), (5, 8), (100, 1300), (2, 30)),
    "Thunderstorm": ((500, 8000), (6, 8), (150, 1500), (5, 35)),
    "Snow": ((200, 5000), (6, 8), (60, 1200), (-20, 1)),
    "Changing headwind": ((2000, 40000), (1, 8), (300, 3500), (-10, 38)),
    "Turbulence": ((3000, 50000), (0, 8), (300, 4000), (-15, 38)),
}
LIMITS = {
    "hour_utc": (0, 23),
    "visibility_m": (0, 100000),
    "headwind_mps": (-20, 40),
    "crosswind_mps": (-35, 35),
    "gust_mps": (0, 35),
    "cloud_oktas": (0, 8),
    "cloud_base_m": (0, 15000),
    "temperature_c": (-60, 55),
    "pressure_hpa": (870, 1085),
}
KEYS = {"origin", "destination", "weather", *LIMITS}
# Screening heuristics for randomization only, not dispatch or type performance.
FILTERS = {"A320-200-CFM": (1800, 5600), "777-300ER": (2400, 13000)}


def distance(a, b):
    x, y = AIRPORTS[a], AIRPORTS[b]
    lat1, lat2 = map(math.radians, (x["lat"], y["lat"]))
    dlon = math.radians(x["lon"] - y["lon"])
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    )
    return round(12742 * math.asin(math.sqrt(min(1, h))))


@cache
def pool(model, parallel):
    return tuple(
        k
        for k, r in AIRPORTS.items()
        if r["scheduled"]
        and r["paved_m"] >= FILTERS[model][0]
        and (not parallel or r["parallel"])
    )


def route(model, parallel, rng, pins):
    origin = pins.get("origin")
    dest = pins.get("destination")
    for key in ("origin", "destination"):
        if key in pins and (
            not isinstance(pins[key], str) or pins[key] not in AIRPORTS
        ):
            raise ValueError("Choose an airport from the worldwide list")
    if dest and parallel and not AIRPORTS[dest]["parallel"]:
        raise ValueError("This scenario needs a destination with parallel runways")
    if dest and origin == dest:
        raise ValueError("Choose two different airports")
    if not origin and not dest:
        dest = rng.choice(pool(model, parallel))
    if not origin or not dest:
        candidates = pool(model, bool(origin and parallel))
        other = origin or dest
        for _ in range(160):
            pick = rng.choice(candidates)
            if 100 <= distance(other, pick) <= FILTERS[model][1]:
                break
        else:
            pick = min(
                (k for k in candidates if k != other), key=lambda k: distance(other, k)
            )
        origin, dest = (origin, pick) if origin else (pick, dest)
    km = distance(origin, dest)
    minimum, maximum = FILTERS[model]
    warnings = []
    for code in (origin, dest):
        a = AIRPORTS[code]
        if a["paved_m"] < minimum or not a["scheduled"]:
            warnings.append(
                code + " falls outside the automatic runway or service filter."
            )
    if not 100 <= km <= maximum:
        warnings.append("Distance is outside the automatic route range.")
    return {
        "origin": origin,
        "destination": dest,
        "distance_km": km,
        "warnings": warnings,
    }


def environment(seed, model, constraint, pins):
    def stream(k):
        return random.Random(f"world-v1/{seed}/{k}")

    trip = route(model, constraint == "parallel", stream("route"), pins)
    weather_options = {
        "haze": ["Haze", "Fog"],
        "rain": ["Rain"],
        "wind": ["Changing headwind"],
        "gusts": ["Turbulence"],
    }.get(constraint, list(PRESETS)[:7])
    # A coarse geography screen for automatic draws only. Manual overrides
    # remain available for stress tests, including unusual climate combinations.
    latitude = min(abs(AIRPORTS[trip[k]]["lat"]) for k in ("origin", "destination"))
    pool_weather = [x for x in weather_options if x != "Snow" or latitude >= 30]
    if constraint == "haze" and "visibility_m" in pins:
        default = "Fog" if pins["visibility_m"] in range(1000) else "Haze"
    else:
        default = stream("weather").choice(pool_weather)
    weather = pins.get("weather", default)
    if weather not in weather_options:
        raise ValueError("This event needs " + " or ".join(weather_options))
    vis, cover, base, temp = PRESETS[weather]
    if latitude < 24 and weather != "Snow":
        temp = (max(temp[0], 12), temp[1])
    defaults = {
        "hour_utc": (0, 23),
        "visibility_m": vis,
        "headwind_mps": (2, 14) if constraint == "wind" else (-4, 12),
        "crosswind_mps": (-10, 10),
        "gust_mps": (5, 18)
        if weather in ("Thunderstorm", "Turbulence", "Changing headwind")
        else (0, 6),
        "cloud_oktas": cover,
        "cloud_base_m": base,
        "temperature_c": temp,
        "pressure_hpa": (985, 1035),
    }
    values = {
        "origin": trip["origin"],
        "destination": trip["destination"],
        "weather": weather,
    }
    limits = LIMITS.copy()
    if constraint == "haze":
        limits["visibility_m"] = (0, 8000)
    if constraint == "wind":
        limits["headwind_mps"] = (2, 40)
    for key, (lo, hi) in limits.items():
        value = pins.get(key, stream(key).randint(*defaults[key]))
        if type(value) is not int or not lo <= value <= hi:
            raise ValueError(
                f"{key.replace('_', ' ')} must be a whole number from {lo} to {hi}"
            )
        values[key] = value
    options = {
        "weather": weather_options,
        "limits": limits,
        "parallel": constraint == "parallel",
        "route": trip,
    }
    return values, options
