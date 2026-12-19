import hashlib
import json
import math

import pytest

from aerotwin.capture import rgb_stream, supplemental
from aerotwin.capture import studio_capture as capture
from aerotwin.scenarios import scenario_bank as bank
from aerotwin.telemetry import live_tracks, motion_sensors


def packet(i):
    return dict(
        now=i * 100,
        heading=(359 + i * 0.2) % 360,
        roll=0,
        pitch=0,
        gs=0,
        **{"vz-fps": 0, "pressure-inhg": 29.92},
    )


def test_sensors_use_render_time_and_distinguish_modeled_pressure():
    samples = [packet(i) for i in range(20)]
    rows = list(motion_sensors.derive(samples, False))
    assert rows[0]["imu_valid"] == rows[-1]["imu_valid"] == 0
    for r in rows[3:-1]:
        assert r["gyro_z_radps"] == pytest.approx(math.radians(2))
        assert r["accel_z_mps2"] == pytest.approx(-9.80665)
        assert r["cabin_pa"] is None and not r["cabin_valid"]
        assert r["ambient_pa"] == pytest.approx(101320, abs=10)
        assert r["cabin_model_pa"] == r["ambient_pa"]
    for i, s in enumerate(samples):
        s.update(gs=i * 0.1 / capture.KT, track=0, heading=0)
        s["cabin-psi"] = 14.5
        if i >= 10:
            s["now"] += 1000
    rows = list(motion_sensors.derive(samples, True))
    assert rows[5]["accel_x_mps2"] == pytest.approx(1)
    assert rows[5]["cabin_valid"]
    assert rows[5]["cabin_pa"] == pytest.approx(99974, abs=4)
    assert rows[9]["accel_x_mps2"] is None and rows[10]["gyro_x_radps"] is None
    with pytest.raises(ValueError, match="clock"):
        list(motion_sensors.derive(samples[::-1], True))


def test_motion_quality_rejects_stationary_speed_disagreement():
    samples = [{**packet(i), "lat": 1, "lon": 1, "alt-ft": 0} for i in range(21)]
    assert motion_sensors.consistency(samples)["horizontal_median_error_mps"] == 0
    for s in samples:
        s["gs"] = 100
    with pytest.raises(ValueError, match="velocity"):
        motion_sensors.consistency(samples)


def test_timestamp_bracketing_and_discarded_frames(tmp_path):
    stamps = [0, 100, 200, 500, 600]
    frames = []
    for i, t in enumerate([-1, 60, 120, 150, 270, 520]):
        f = tmp_path / f"rgb-{i}.jpg"
        f.write_bytes(str(i).encode())
        frames.append((t * 1000000, f, hashlib.sha256(f.read_bytes()).hexdigest()))
    samples = [(t * 1000000, {"now": t}) for t in stamps]
    assert rgb_stream.align(tmp_path, frames, samples, 100, 400) == 3
    assert len(list((tmp_path / "unmatched").glob("*.jpg"))) == 3
    rows = [json.loads(x) for x in (tmp_path / "frames.jsonl").read_text().splitlines()]
    assert [r["before"]["now"] for r in rows] == [100, 500]
    assert all(r["wall_ns"][0] <= r["capture_ns"] < r["wall_ns"][1] for r in rows)


def test_reference_is_never_the_flightgear_motion_input(tmp_path):
    plan, _ = bank.create(
        "Traffic and separation",
        42,
        {"profile": "Converging tracks", "aircraft": bank.BOEING},
    )
    branch = capture.encounters.simulate(plan)
    field = {"elevation": 10, "heading": 90, "lat": 1, "lon": 2}
    xml = capture.driver(plan, field, branch, False, "a.txt")[0]
    assert "stepTraffic" in xml and "var frames = [];" in xml
    frames = branch["frames"]
    packets = []
    end = branch["result"]
    for t, *actors in frames:
        row = {"now": t}
        for i, state in enumerate(actors):
            prefix = f"agent{i}-"
            row.update({prefix + str(k): state[k] for k in range(6)})
            row[prefix + "response"] = state[6]
            detection = end["detected_ms"][i]
            row[prefix + "detected"] = detection if detection is not None else -1
        packets.append((t, row))
    row["contact-code"] = next(
        k for k, v in live_tracks.CONTACT.items() if v == end["contact"]
    )
    row["terminal-ms"] = end["end_ms"]
    result = live_tracks.export(tmp_path, packets, branch, 0)
    assert result["max_reference_error_m"] == 0
    frames[1][1][0] += 1
    assert capture.driver(plan, field, branch, False, "a.txt")[0] == xml
    with pytest.raises(ValueError, match="mismatch"):
        live_tracks.export(tmp_path, packets, branch, 0)
    row["terminal-ms"] += 1
    with pytest.raises(ValueError, match="termination"):
        live_tracks.export(tmp_path, packets, branch, 0)


def test_model_tables_have_distinct_units_and_valid_fallbacks():
    assert len(supplemental.MODELS) == 32 and len(supplemental.OBJECTS) == 4
    for name in supplemental.MODELS.keys() | supplemental.OBJECTS.keys():
        v = {"aircraft": bank.BOEING, "profile": name, "strength": 3}
        assert supplemental.specification(name)["unit"]
        assert 'at("channel-value"' in supplemental.compile_effect(v)
