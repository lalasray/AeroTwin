"""Experimental FlightGear 2024.1 pose and pixel qualification, outside research runs."""

import io
import json
import math
import os
import socket
import subprocess
import time
from hashlib import sha256
from http.client import HTTPConnection

from PIL import Image

from .aircraft import FT, ROOT
from .orchestrator import save, verify
from .recording import AIR, require, stream

HOST = "127.0.0.1"
FG = ROOT / "assets/flightgear"
DATA = FG / "data"
BIN = FG / "app/bin/fgfs.exe"
PROTOCOL = ROOT / "assets/protocol/at1-v1.xml"


def pose(row):
    return {
        "position/latitude-deg": row["lat_deg"],
        "position/longitude-deg": row["lon_deg"],
        "position/altitude-ft": row["altitude_m"] / FT,
        "orientation/roll-deg": math.degrees(row["roll_rad"]),
        "orientation/pitch-deg": math.degrees(row["pitch_rad"]),
        "orientation/heading-deg": math.degrees(row["yaw_rad"]) % 360,
        "velocities/airspeed-kt": row["speed_mps"] * 3600 / 1852,
    }


def payload(i, row):
    return (
        str(i) + "," + ",".join(format(x, ".12g") for x in pose(row).values()) + "\n"
    ).encode("ascii")


def port(kind):
    with socket.socket(socket.AF_INET, kind) as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


def fetch(http, url):
    conn = HTTPConnection(HOST, http, timeout=5)
    try:
        conn.request("GET", url)
        r = conn.getresponse()
        require(r.status == 200, "FlightGear readback failed")
        return r.read(4_000_000)
    finally:
        conn.close()


def value(http, prop):
    return json.loads(fetch(http, "/json/" + prop))["value"]


def check_pose(row, observed):
    errors = {}
    for k, target in pose(row).items():
        error = abs(observed[k] - target)
        if "heading" in k:
            error = abs((observed[k] - target + 180) % 360 - 180)
        require(
            error < (0.1 if k.endswith(("-ft", "-kt")) else 0.0001),
            "FG pose mismatch " + k,
        )
        errors[k] = error
    return errors


def capture(http, udp, row, seq):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.sendto(payload(seq, row), (HOST, udp))
    time.sleep(0.3)
    require(value(http, "sim/aerotwin/seq") == seq, "sequence not acknowledged")

    def observe():
        return check_pose(row, {k: value(http, k) for k in pose(row)})

    before = observe()
    start = time.time_ns()
    pixels = fetch(http, "/screenshot?type=png")
    stop = time.time_ns()
    after = observe()
    require(value(http, "sim/aerotwin/seq") == seq, "sequence changed")
    with Image.open(io.BytesIO(pixels)) as im:
        im.load()
        require(
            im.format == "PNG"
            and im.size == (640, 480)
            and im.convert("L").getextrema()[0] != im.convert("L").getextrema()[1],
            "invalid pixels",
        )
    return pixels, dict(
        seq=seq,
        requested_ns=row["t_ns"],
        wall_start_ns=start,
        wall_end_ns=stop,
        before_errors=before,
        after_errors=after,
        sha256=sha256(pixels).hexdigest(),
        clock_verified=False,
        gauge_verified=False,
        eligible=False,
    )


def probe(run, out):
    """Only run with a locally reviewed aircraft and data tree. No labels promoted."""
    verify(run)
    require(
        (DATA / "Aircraft/c172p/c172p-set.xml").is_file(),
        "missing reviewed FlightGear root/c172p",
    )
    require(
        (DATA / "Protocol/at1-v1.xml").read_bytes() == PROTOCOL.read_bytes(),
        "install AT1 protocol under reviewed FG_ROOT",
    )
    udp, http = port(socket.SOCK_DGRAM), port(socket.SOCK_STREAM)
    out.mkdir(parents=True)
    home = out.resolve() / "fg-home"
    home.mkdir()
    args = [
        str(BIN),
        "--fg-root=" + str(DATA),
        "--no-default-config",
        "--aircraft=c172p",
        "--fdm=null",
        "--geometry=640x480",
        "--disable-terrasync",
        "--disable-real-weather-fetch",
        "--disable-sound",
        "--disable-ai-models",
        "--disable-ai-traffic",
        "--disable-splash-screen",
        "--disable-save-on-exit",
        f"--generic=socket,in,100,{HOST},{udp},udp,at1-v1",
        f"--httpd={HOST}:{http}",
    ]
    save(out / "args.json", args)
    with (out / "fg.log").open("wb") as logs:
        proc = subprocess.Popen(
            args,
            cwd=out,
            env=os.environ | {"FG_HOME": str(home)},
            stdout=logs,
            stderr=subprocess.STDOUT,
        )
        try:
            end = time.monotonic() + 90
            while time.monotonic() < end and proc.poll() is None:
                try:
                    if value(http, "sim/signals/fdm-initialized"):
                        break
                except (OSError, ValueError, KeyError):
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError("FlightGear readiness failed, see fg.log")
            shots = []
            for i, row in enumerate(stream(run, AIR)):
                if i % 100 == 0:
                    pixels, meta = capture(http, udp, row, len(shots) + 1)
                    (out / f"{i:06d}.png").write_bytes(pixels)
                    shots.append(meta)
                    if len(shots) == 5:
                        break
            save(out / "qualification.json", shots)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
