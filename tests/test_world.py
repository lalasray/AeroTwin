import pytest

from aerotwin.scenarios import encounters, world
from aerotwin.scenarios import scenario_bank as bank


def test_world_catalog_and_routes():
    assert len(world.AIRPORTS) > 6000
    assert len({a["continent"] for a in world.AIRPORTS.values()}) == 7
    assert len({a["region"] for a in world.AIRPORTS.values()}) >= 230
    assert 5500 < world.distance("KJFK", "EGLL") < 5600
    for model in world.FILTERS:
        for seed in range(200):
            v, options = world.environment(seed, model, None, {})
            assert not options["route"]["warnings"]
            assert v["destination"] != v["origin"]
            assert world.environment(seed, model, None, v) == (v, options)


def test_utc_weather_and_numeric_pins():
    pins = {
        "origin": "FAOR",
        "destination": "YSSY",
        "hour_utc": 23,
        "weather": "Snow",
        "visibility_m": 85,
        "headwind_mps": -7,
        "crosswind_mps": 12,
        "gust_mps": 10,
        "cloud_oktas": 8,
        "cloud_base_m": 40,
        "temperature_c": -9,
        "pressure_hpa": 966,
    }
    for topic in bank.TOPICS:
        if topic == "Weather":
            continue
        plan, _ = bank.create(topic, 42, pins)
        assert pins.items() <= plan["settings"].items()
        assert plan == bank.create(topic, 42, plan["settings"])[0]
    for bad in [
        {"visibility_m": -1},
        {"origin": "ZZZZ"},
        {"hour_utc": 24},
        {"crosswind_mps": True},
        {"pressure_hpa": 0},
        {"temperature_c": 20.5},
        {"weather": "Unknown"},
    ]:
        with pytest.raises(ValueError):
            bank.create("Air data", 1, pins | bad)


def test_restricted_weather_and_runways():
    pins = {
        "profile": "Parallel approach proximity",
        "origin": "RJTT",
        "destination": "KLAX",
    }
    plan, _ = bank.create(encounters.AIR, 3, pins)
    assert plan["settings"]["destination"] == "KLAX"
    with pytest.raises(ValueError, match="parallel"):
        bank.create(encounters.AIR, 3, pins | {"destination": "VABB"})
    with pytest.raises(ValueError, match="visibility"):
        bank.create(
            "Weather", 1, {"profile": "Reduced visibility", "visibility_m": 8500}
        )


def test_visibility_and_grip():
    def run(profile, **pins):
        plan, _ = bank.create(
            "Runway events", 22, dict(profile=profile, traffic=1, **pins)
        )
        return encounters.simulate(plan)

    blind = run(encounters.RUNWAY, visibility_m=0)
    clear = run(encounters.RUNWAY, visibility_m=100000)
    assert blind["result"]["detected_ms"] == [None, None]
    assert any(t is not None for t in clear["result"]["detected_ms"])
    fair = run(encounters.ROLL, weather="Fair", headwind_mps=0)
    snow = run(encounters.ROLL, weather="Snow", headwind_mps=10)
    assert (
        snow["scene"]["actors"][0]["response_accel_mps2"]
        < fair["scene"]["actors"][0]["response_accel_mps2"]
    )
    assert fair["frames"][0][1][3] - snow["frames"][0][1][3] == pytest.approx(10)


def test_traffic_preserves_weather_diversity():
    for constraint in ("traffic", "parallel"):
        presets = set()
        for seed in range(160):
            v, _ = world.environment(seed, bank.AIRBUS, constraint, {})
            presets.add(v["weather"])
            if v["weather"] == "Snow":
                assert all(
                    abs(world.AIRPORTS[v[k]]["lat"]) >= 30
                    for k in ("origin", "destination")
                )
        assert presets == set(list(world.PRESETS)[:7])


def test_round_trip_to_local_preset():
    from aerotwin import studio

    plan, _ = bank.create(
        "Air data",
        5,
        {
            "profile": "Sustained speed disagreement",
            "origin": "KLAX",
            "destination": "KJFK",
            "visibility_m": 80,
        },
    )
    preset, _ = bank.recording_preset(plan)
    assert studio.regenerate(preset)[0] == preset
    assert preset["timeline"] == plan["timeline"]
    assert bank.executable(preset)["context"]["origin"].startswith("PH")
    with pytest.raises(ValueError):
        bank.executable(plan)
