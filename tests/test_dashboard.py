import json
from threading import Thread
from urllib.request import urlopen

from aerotwin.config import load
from aerotwin.dashboard import server
from aerotwin.orchestrator import run


def test_view(tmp_path):
    c = load("configs/camera.yaml")
    path = tmp_path / "run"
    run(c, path)
    with server(path, 0) as s:
        t = Thread(target=s.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{s.server_port}/"
            assert b"Run viewer" in urlopen(base).read()
            prefix = base + c.run_id + "/"
            assert b"instrument_offset" not in urlopen(prefix + "view").read()
            assert (
                json.load(urlopen(prefix + "truth"))[0]["family"] == "instrument_offset"
            )
            assert urlopen(prefix + "frame/0").read().startswith(b"\x89PNG")
        finally:
            s.shutdown()
            t.join()
