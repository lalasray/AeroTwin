"""Device-model unit tests use analytical inputs only, never exported examples."""

import csv
import json

import numpy as np
import pytest

from aerotwin.capture import incident
from aerotwin.telemetry import instrument_model as model
from aerotwin.telemetry import measurements as m


@pytest.fixture
def cfg():
    return json.loads(m.CONFIG.read_bytes())


def test_interpolation_never_extends_validity():
    t = np.array([20, 40, 60, 80, 205])
    v = np.array([0, 2, np.nan, 8, 9])
    grid = np.array([10, 20, 30, 40, 50, 60, 70, 80, 135, 205, 230])
    y = model.interpolate(t, v, grid, 100)
    np.testing.assert_allclose(
        y, [np.nan, 0, 1, 2, np.nan, np.nan, np.nan, 8, np.nan, 9, np.nan]
    )
    with pytest.raises(ValueError):
        model.interpolate(t[::-1], v, grid, 100)


def test_vibration_depends_on_motion_contact_and_engine_order(cfg):
    t = np.arange(0, 20000, 5)
    n1 = np.zeros((len(t), 2))

    def noise(speed, contact, turbulence=0):
        return model.vibration(
            t,
            np.full(len(t), speed),
            np.full(len(t), contact),
            n1,
            cfg["vibration"],
            42,
            turbulence,
        )

    assert not noise(0, 1).any()
    roll = noise(70, 1)
    climb = noise(70, 0)
    assert np.std(roll[:, 2]) > 5 * np.std(climb[:, 2])
    assert np.std(noise(25, 1)[:, 2]) < np.std(roll[:, 2])
    assert np.std(noise(70, 0, 0.5)[:, 2]) > 2 * np.std(climb[:, 2])
    assert np.std(roll[:, 2]) > np.std(roll[:, 0])
    for rpm in (50, 90):
        n1[:, 0] = rpm
        spectrum = np.abs(np.fft.rfft(noise(0, 1)[:, 2]))
        peak = np.fft.rfftfreq(len(t), 0.005)[spectrum.argmax()]
        assert peak == pytest.approx(rpm * 0.52, abs=2.5)


def test_imu_has_independent_reproducible_errors_and_clipping(cfg):
    t = np.arange(0, 5000, 5)
    base = np.zeros((len(t), 6))
    base[:, 2] = -9.80665
    base[10] = np.nan
    base[-1, 0] = 1000

    def run(device):
        return model.imu(t, base, np.zeros_like(base), cfg, model.stream(21, device))

    y, clipped = run("cockpit")
    assert np.isnan(y[10]).all() and np.isfinite(y[11]).all()
    assert (
        clipped.sum() == 1 and clipped[-1] and y[-1, 0] < cfg["imu"]["accel_range_mps2"]
    )
    assert 0 < np.std(y[12:-1, 0]) < 0.04
    assert np.mean(y[12:, 2]) == pytest.approx(-9.80665, abs=0.15)
    np.testing.assert_equal(y, run("cockpit")[0])
    assert not np.allclose(y[11:], run("left")[0][11:])
    assert base[-1, 0] == 1000


def test_barometer_lag_quantization_and_recovery(cfg):
    t = np.arange(0, 240, 40)
    values = np.array([100000.0, 100100.0, 100100.0, np.nan, 99900.0, 99900.0])
    params = cfg["pressure"] | {"noise_sd": 0, "bias_sd": 0, "walk": 0}
    out = model.scalar(t, values, params, model.stream(7, "ambient"), 100)
    assert values[0] < out[1] < out[2] < values[1]
    assert np.isnan(out[3]) and out[4] == values[4]
    assert np.all(out[:3] % params["step"] == 0)


def test_gaze_error_preserves_blinks_and_unit_vectors(cfg):
    t = np.arange(0, 1000, 25)
    rays = np.tile([-1.0, 0.0, 0.0], (len(t), 1))
    rays[5] = np.nan
    result = model.gaze(t, rays, cfg["gaze"], model.stream(4, "captain"))
    assert np.isnan(result[5]).all()
    np.testing.assert_allclose(np.linalg.norm(result[6:], axis=1), 1)
    assert 0 < np.std(result[6:, 1]) < 0.03


def test_invalid_profile_rejected(cfg):
    with pytest.raises(ValueError):
        m.validate(cfg | {"imu_hz": 100})
    cfg["pressure"]["lag_s"] = 0
    with pytest.raises(ValueError):
        m.validate(cfg)


def test_native_wheels_are_discrete_and_n1_interpolates(tmp_path, cfg):
    t = np.array([0, 25, 50])
    grid = np.arange(0, 51, 5)
    rows = [{"main-wow": int(i == 0), "n1-left": 40 + i, "gs": 10} for i in range(3)]
    _, wheels, n1, turbulence, _ = m.excitation(
        tmp_path, rows, t, grid, {"native": True}, cfg
    )
    assert list(wheels) == [1] * 5 + [0] * 6
    assert np.isnan(n1[:, 1]).all() and n1[3, 0] == pytest.approx(40.6)
    assert np.isnan(turbulence).all()


def test_verified_export_roundtrip_and_missing_cabin(tmp_path):
    info = {
        "epoch": 500,
        "duration_ms": 1000,
        "native": False,
        "field": {"elevation": 0},
        "requested": {"aircraft": "777-300ER"},
        "plan": "unit-test",
    }
    incident.save(tmp_path / "info.json", info)
    with (
        (tmp_path / "clock.txt").open("w") as clock,
        (tmp_path / "sensors.csv").open("w", newline="") as f,
    ):
        w = csv.writer(f)
        w.writerow(
            [
                "sim_ms",
                "elapsed_ms",
                "imu_valid",
                *m.AXES,
                "ambient_pa",
                "cabin_pa",
                "cabin_valid",
            ]
        )
        for i in range(500, 1501, 25):
            print(i / 1000, "now=" + str(i), "gs=150 alt-ft=4000", file=clock)
            w.writerow([i, i - 100, int(i > 750), 0, 0, -9.8, 0, 0, 0, 90000, None, 0])
    hashes = {p.name: incident.sha(p) for p in tmp_path.iterdir()}
    summary = {
        "hashes": hashes,
        "origin_ms": 100,
        "epoch_ms": 500,
        "plan": info["plan"],
    }
    first = m.export(tmp_path, summary)
    assert m.export(tmp_path, summary) == first
    folder = tmp_path / "measurements"
    assert (folder / "signals.html").exists()
    imu = m.read(folder / "imu.csv")
    assert len(imu) == 201 and imu[12]["accel_z_mps2"] == ""
    assert (
        imu[90]["sim_ms"] == "950"
        and imu[90]["event_ms"] == "450"
        and imu[90]["elapsed_ms"] == "850"
    )
    assert all(
        not r["cabin_pa"] and not r["differential_pa"]
        for r in m.read(folder / "pressure.csv")
    )
    assert not (folder / "gaze.csv").exists()
    assert m.export(tmp_path, summary, 8)["folder"] == "measurements-8"
    assert incident.sha(folder / "imu.csv") != incident.sha(
        tmp_path / "measurements-8" / "imu.csv"
    )
    assert all(incident.sha(tmp_path / k) == v for k, v in hashes.items())
    (tmp_path / "clock.txt").write_text("changed")
    with pytest.raises(ValueError, match="Unverified"):
        m.export(tmp_path, summary, 9)
    assert not (tmp_path / "measurements-9").exists()
