import pytest

from aerotwin.config import Config, load
from aerotwin.orchestrator import read, run, save, verify
from aerotwin.recording import AIR, PANEL, stream


def test_full_run(tmp_path):
    path = tmp_path / "complete"
    c = load("configs/normal.yaml")
    assert Config.model_validate(c.model_dump()).run_id == c.run_id
    m = run(c, path)
    assert verify(path)["files"][AIR]["rows"] == 3000
    assert m["files"]["observations/sensors/cabin_baro.parquet"]["rows"] == 300
    assert "ambient_pa" not in next(stream(path, PANEL))
    f = path / PANEL
    original = f.read_bytes()
    f.write_bytes(original + b"corrupt")
    with pytest.raises((ValueError, OSError)):
        verify(path)
    f.unlink()
    with pytest.raises(ValueError):
        verify(path)
    save(path / "status.json", {"state": "running"})
    assert read(path / "status.json")["state"] == "running"
    with pytest.raises(ValueError, match="incomplete"):
        verify(path)


def test_partial(tmp_path, monkeypatch):
    import aerotwin.recording as rec

    def fail(c, *args):
        raise RuntimeError("interrupted")

    monkeypatch.setattr(rec, "simulate", fail)
    with pytest.raises(RuntimeError):
        run(load("configs/normal.yaml"), tmp_path / "bad")
    assert not (tmp_path / "bad").exists()
    assert read(tmp_path / "bad.partial/status.json")["state"] == "failed"
