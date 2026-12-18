"""Uncalibrated forward models for a fixed panel installation."""

import math
import wave

import numpy as np
from PIL import Image

from .camera import filename, ticks

AUDIO = "observations/audio/panel.wav"
BLOCKS = "observations/audio/blocks.parquet"
VIB = "observations/sensors/panel_mode.parquet"
LIGHT = "observations/sensors/panel_light.parquet"
TYPES = {
    BLOCKS: dict(first_sample=int, length=int, rate_hz=int),
    VIB: dict(accel_mps2=float),
    LIGHT: dict(relative=float),
}


def luminance(im):
    rgb = np.asarray(im.convert("RGB"), dtype=float) / 255
    linear = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return float(np.mean(linear @ np.array([0.2126, 0.7152, 0.0722])))


class Mode:
    def __init__(self, hz):
        self.w = math.tau * hz
        self.x = self.v = self.phase = self.low = 0.0

    def advance(self, drive, fz):
        freq = drive * 120
        angle = self.phase + math.tau * freq * np.arange(160) / 16000
        source = 0.3 * drive * (np.sin(angle) + 0.2 * np.sin(2 * angle))
        pcm = []
        for y in source:
            self.low += 0.24 * (y - self.low)
            pcm.append(self.low)
        vib = []
        for t in angle[::20]:
            u = drive * math.sin(t) + 0.05 * (fz + 9.8)
            a = u - 0.16 * self.w * self.v - self.w**2 * self.x
            self.v += a / 800
            self.x += self.v / 800
            vib.append(float(a))
        self.phase = (self.phase + math.tau * freq / 100) % math.tau
        return np.rint(np.clip(pcm, -1, 1) * 32767).astype("<i2").tobytes(), vib


class Proxies:
    def __init__(self, c, path, stack):
        self.mode = Mode(c.proxies.resonance_hz)
        (path / AUDIO).parent.mkdir(exist_ok=True, parents=True)
        self.wave = stack.enter_context(wave.open(str(path / AUDIO), "wb"))
        self.wave.setparams((1, 2, 16000, 0, "NONE", "NONE"))

    def sample(self, w, state):
        i = state.tick // 2 - 1
        pcm, accel = self.mode.advance(state.drive, state.fz_mps2)
        self.wave.writeframesraw(pcm)
        w.add(
            BLOCKS,
            dict(
                t_ns=i * 10**7,
                first_sample=i * 160,
                length=160,
                rate_hz=16000,
                valid=True,
            ),
        )
        for j, a in enumerate(accel):
            w.add(VIB, dict(t_ns=i * 10**7 + j * 1250000, accel_mps2=a, valid=True))


def light(w, path, seq, t):
    with Image.open(path / filename(seq)) as im:
        w.add(LIGHT, dict(t_ns=t, relative=luminance(im), valid=True))


def verify_proxy(c, path, name, rows):
    duration = c.simulation.duration_s
    if name == BLOCKS:
        with wave.open(str(path / AUDIO), "rb") as wav:
            if (
                wav.getparams()[:4] != (1, 2, 16000, 16000 * duration)
                or len(wav.readframes(16000 * duration)) != 32000 * duration
            ):
                raise ValueError("PCM duration")
    times = (
        ticks(c)
        if name == LIGHT
        else range(0, duration * 10**9, 10**7 if name == BLOCKS else 1250000)
    )
    for i, (t, row) in enumerate(zip(times, rows, strict=True)):
        if (
            row["t_ns"] != t
            or not row["valid"]
            or not all(math.isfinite(x) for x in row.values())
        ):
            raise ValueError("proxy clock or signal")
        if name == LIGHT and not 0 <= row["relative"] <= 1:
            raise ValueError("luminance")
        if name == BLOCKS and (row["first_sample"], row["rate_hz"], row["length"]) != (
            160 * i,
            16000,
            160,
        ):
            raise ValueError("PCM gap")
