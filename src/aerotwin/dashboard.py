"""Read-only loopback artifact viewer with explicit evaluator route."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .agents import LOG
from .camera import FRAMES, filename
from .cli import doctor
from .config import canonical
from .events import EVENTS
from .orchestrator import read, verify
from .proxies import AUDIO
from .recording import PANEL, stream


def rows(root):
    if (root / "batch.json").exists():
        info = read(root / "batch.json")
        if any(not re.fullmatch("[0-9a-f]{24}", k) for k in info["runs"]):
            raise ValueError("invalid id")
        return info["runs"]
    return {read(root / "manifest.json")["run_id"]: {"state": "completed"}}


def view(path):
    m = verify(path)
    c = read(path / "resolved_config.json")
    traces = {}

    def trace(name, key, title):
        step = max(1, m["files"][name]["rows"] // 1500)
        traces[title] = [
            [r.get("available_t_ns", r.get("t_ns")) / 1e9, r[key]]
            for i, r in enumerate(stream(path, name))
            if i % step == 0
        ]

    trace(PANEL, "altitude_m", "Altitude / m")
    trace(PANEL, "speed_mps", "Airspeed / m s⁻¹")
    for d in c["suite"]["sensors"]:
        key = "accel_z_mps2" if d["plugin"] == "imu6" else "pressure_pa"
        trace(
            "observations/sensors/" + d["id"] + ".parquet",
            key,
            d["id"] + (" / Pa" if key == "pressure_pa" else " / m s⁻²"),
        )
    frames = (
        [[r["t_ns"] / 1e9, r["seq"]] for r in stream(path, FRAMES)]
        if FRAMES in m["files"]
        else []
    )
    logs = [
        json.loads(line)
        for line in (path / LOG).read_text(encoding="utf8").splitlines()
    ]
    return dict(
        traces=traces,
        frames=frames,
        logs=logs,
        quality=read(path / "quality/summary.json"),
        duration=c["simulation"]["duration_s"],
        mounts=c["suite"]["mounts"],
        audio=AUDIO in m["files"],
        camera=c["camera"],
        suite=c["suite"],
        runtime=m["provenance"]["runtime"],
    )


def server(root, port):
    root = root.resolve()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                content, body = self.route()
            except (ValueError, OSError, KeyError, IndexError):
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", content)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def route(self):
            if self.path == "/":
                return "text/html; charset=utf-8", Path(__file__).with_name(
                    "dashboard.html"
                ).read_bytes()
            listing = rows(root)
            if self.path == "/runs":
                obj = dict(runs=listing, health=doctor())
            elif self.path == "/benchmark":
                obj = read(root / "benchmark" / "metrics.json")
            else:
                match = re.fullmatch(
                    r"/([0-9a-f]{24})/(view|truth|audio|frame/\d{1,6})", self.path
                )
                if not match or listing[match[1]]["state"] != "completed":
                    raise ValueError("unknown run")
                path = root / match[1] if (root / "batch.json").exists() else root
                if match[2] == "view":
                    obj = view(path)
                elif match[2] == "truth":
                    obj = list(stream(path, EVENTS))
                else:
                    name = (
                        AUDIO
                        if match[2] == "audio"
                        else filename(int(match[2].split("/")[1]))
                    )
                    if not (path / name).resolve().is_relative_to(root):
                        raise ValueError("invalid media")
                    return ("audio/wav" if name == AUDIO else "image/png"), (
                        path / name
                    ).read_bytes()
            return "application/json", canonical(obj).encode()

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def serve(root, port):
    with server(root, port) as http:
        print(f"http://127.0.0.1:{http.server_port}", flush=True)
        http.serve_forever()
