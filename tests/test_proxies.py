import numpy as np
from PIL import Image

from aerotwin.config import Proxies, load
from aerotwin.orchestrator import run
from aerotwin.proxies import VIB, Mode, luminance


def test_signal():
    assert Mode(90).advance(0, -9.8) == (bytes(320), [0.0] * 8)
    for drive in (0.5, 0.75):
        m = Mode(90)
        a, v = zip(*(m.advance(drive, -9.8) for _ in range(100)))
        sig = np.frombuffer(b"".join(a), dtype="<i2")
        assert len(sig) == 16000 and abs(sig).max() < 32767
        assert np.argmax(abs(np.fft.rfft(sig))) == 120 * drive
        assert np.argmax(abs(np.fft.rfft(np.ravel(v)))) == 120 * drive
    assert luminance(Image.new("RGB", (8, 8), "black")) == 0
    assert luminance(Image.new("RGB", (8, 8), "white")) == 1


def test_sync(tmp_path):
    c = load("configs/camera.yaml")
    c.proxies = Proxies()
    assert run(c, tmp_path / "proxy")["files"][VIB]["rows"] == 3200
