import numpy as np
import pytest
from PIL import Image

from aerotwin.camera import FRAMES, filename
from aerotwin.config import Config, load
from aerotwin.orchestrator import run, verify
from aerotwin.recording import stream


def test_visual(tmp_path):
    c = load("configs/camera.yaml")
    out = tmp_path / "camera"
    run(c, out)
    rows = list(stream(out, FRAMES))
    assert len(rows) == 20 and rows[9]["t_ns"] == 2_000_000_000
    a, b = [np.array(Image.open(out / filename(i))) for i in (8, 9)]
    assert (a[100:300, 240:400] != b[100:300, 240:400]).sum() > 100
    (out / filename(1)).write_bytes(b"invalid png")
    with pytest.raises(ValueError):
        verify(out)
    with pytest.raises(ValueError, match="FlightGear"):
        Config.model_validate(c.model_dump() | {"camera": {"backend": "flightgear"}})
