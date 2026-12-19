"""Reproducible synthetic device signals. All times in milliseconds, values in SI."""

import hashlib

import numpy as np


def stream(seed, label):
    # A new device or field must not change an existing device's noise sequence.
    key = hashlib.sha256(f"aerotwin-instruments-v1/{seed}/{label}".encode()).digest()
    return np.random.Generator(np.random.PCG64(int.from_bytes(key[:16], "big")))


def interpolate(t, values, grid, max_gap):
    """Linear interpolation within valid adjacent samples only. Never extrapolate."""
    if not len(t) or np.any(np.diff(t) <= 0):
        raise ValueError("Invalid source clock")
    j = np.searchsorted(t, grid)
    hi = np.minimum(j, len(t) - 1)
    lo = np.where(t[hi] == grid, hi, np.maximum(0, j - 1))
    span = t[hi] - t[lo]
    good = (grid >= t[0]) & (grid <= t[-1]) & (span <= max_gap)
    fraction = ((grid - t[lo]) / np.maximum(span, 1)).reshape(
        (-1,) + (1,) * (values.ndim - 1)
    )
    result = values[lo] + fraction * (values[hi] - values[lo])
    result[~good] = np.nan
    return result


def lowpass(t, values, tau, gap_ms):
    """First-order instrument response, reset after dropouts or long gaps."""
    out = values.copy()
    for i, dt in enumerate(np.diff(t), 1):
        if dt <= gap_ms:
            prev = out[i - 1]
            out[i] += np.where(
                np.isfinite(prev), np.exp(-dt / (1000 * tau)) * (prev - out[i]), 0
            )
    return out


def resonator(t, frequency, width, rng):
    """Unit variance quadrature oscillator with exponentially decaying coherence."""
    dt = np.diff(t) * 0.001
    phase = 2 * np.pi * np.broadcast_to(frequency, t.shape)[1:] * dt
    pole = np.exp((-2 * np.pi * width * dt) + 1j * phase)
    noise = rng.normal(size=(len(t), 3, 2))
    z = noise[:, :, 0] + 1j * noise[:, :, 1]
    z[1:] *= np.sqrt(1 - np.abs(pole) ** 2)[:, None]
    for i, a in enumerate(pole, 1):
        z[i] += a * z[i - 1]
    return z.real


def vibration(t, speed, wheels, n1, cfg, seed, turbulence=0):
    """Shared aircraft-frame vibration from motion and available engine signals."""

    def mode(name, hz, width):
        return resonator(t, hz, width, stream(seed, name))

    # Speed is a proxy for airflow. Ground energy follows moving, loaded wheels.
    v = np.abs(speed)
    rolling = np.clip(v / 65, 0, 1) * wheels
    airborne = (
        np.clip(v / 100, 0, 1.6) * (1 - wheels) * (1 + 3 * np.clip(turbulence, 0, 1))
    )
    runway = mode("surface", cfg["runway_hz"], 3.0)
    airflow = mode("airflow", 1.6, 0.5)
    acc = runway * cfg["runway_rms_mps2"] * rolling[:, None]
    acc += airflow * cfg["airflow_rms_mps2"] * airborne[:, None]
    angular = mode("mount", 8, 2) * (0.004 * rolling + 0.0007 * airborne)[:, None]
    # Approximate two low-spool tones. No contribution from an unknown engine.
    for i, rpm in enumerate(n1.T):
        fraction = np.clip(np.nan_to_num(rpm) / 100, 0, 1.15)
        engine = mode(f"engine-{i}", fraction * cfg["engine_full_hz"], 0.65)
        acc += engine * cfg["engine_rms_mps2"] * fraction[:, None] / np.sqrt(2)
        angular += engine * fraction[:, None] * 0.00045
    return np.column_stack((acc, angular))


def imu(t, reference, shake, config, rng):
    cfg = config["imu"]

    def axes(a, g):
        return np.repeat([cfg[a], cfg[g]], 3)

    dt = np.diff(t, prepend=t[0])[:, None] / 1000
    bounds = axes("accel_range_mps2", "gyro_range_radps")
    step = bounds / 2 ** (cfg["bits"] - 1)
    bias = rng.normal(size=6) * axes("accel_bias_sd_mps2", "gyro_bias_sd_radps")
    walk = axes("accel_walk_mps2_sqrt_s", "gyro_walk_radps_sqrt_s")
    drift = np.cumsum(rng.normal(size=reference.shape) * np.sqrt(dt) * walk, axis=0)
    density = axes("accel_density_mps2_sqrt_hz", "gyro_density_radps_sqrt_hz")
    white = rng.normal(size=reference.shape) * density * np.sqrt(config["imu_hz"] / 2)
    raw = reference + shake + bias + drift + white
    raw[~np.isfinite(raw).all(axis=1)] = np.nan
    signal = lowpass(
        t, raw, 1 / (2 * np.pi * cfg["bandwidth_hz"]), config["max_interpolation_ms"]
    )
    quantized = np.rint(signal / step) * step
    limited = np.clip(quantized, -bounds, bounds - step)
    clipped = np.any((limited != quantized) & np.isfinite(quantized), axis=1)
    return limited, clipped


def scalar(t, values, cfg, rng, gap_ms):
    dt = np.diff(t, prepend=t[0]) / 1000
    if np.any(dt < 0):
        raise ValueError("Invalid instrument clock")
    bias = rng.normal() * cfg["bias_sd"]
    drift = np.cumsum(rng.normal(size=len(t)) * np.sqrt(dt) * cfg["walk"])
    signal = lowpass(t, values, cfg["lag_s"], gap_ms)
    signal += bias + drift + rng.normal(size=len(t)) * cfg["noise_sd"]
    return np.rint(signal / cfg["step"]) * cfg["step"]


def gaze(t, rays, cfg, rng):
    """Small rotation errors on the unit sphere, preserving invalid rays."""
    dt = np.diff(t, prepend=t[0])[:, None] / 1000
    offset = rng.normal(size=3) * cfg["bias_sd_deg"]
    drift = np.cumsum(rng.normal(size=rays.shape) * np.sqrt(dt), axis=0)
    angle = offset + drift * cfg["walk_deg_sqrt_s"]
    angle += rng.normal(size=rays.shape) * cfg["noise_sd_deg"]
    observed = rays + np.cross(np.deg2rad(angle), rays)
    return observed / np.linalg.norm(observed, axis=1, keepdims=True)
