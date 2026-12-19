"""FlightGear experiment. No HTTP commands, only local property and pixel reads."""

import argparse
import hashlib
import io
import itertools
import json
import os
import shutil
import socket
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path

from PIL import Image

from aerotwin.paths import CONFIG_DIR, FLIGHTGEAR
from aerotwin.scenarios import conditions

BASE = Path(os.environ.get("LOCALAPPDATA", ".")) / "FlightGear-Basic"
HOST = "127.0.0.1"
PFD = Path("Models/Instruments/PFD/PFD.nas")
CONFIG = Path("AircraftConfig/acconfig.nas")
PINS = {
    "Aircraft/A320-family/Nasal/controls-override.nas": "a6b51ff70af6fdf941618721cc6142203e01f54bffc4403cfd2dd2a53f12070e",
    "Aircraft/A320-family/Systems/a320-fcs.xml": "d848e00dbd8a8d827fab629cd37dbcc5bf9a855d6748a8348e2d2776884d7f0a",
    "Aircraft/A320-family/AircraftConfig/acconfig.nas": "698349febde690790a2fa3c4621403e139a43ae36612f5aee3d170aa4fe27874",
    "gpu/fgfs.exe": "7de56fb4d17a41f8c7f163d95d66891735a86308b84f59afbaba4712eb6dc7e4",
    "Aircraft/A320-family/A320-200-CFM-set.xml": "44f4afde8ff0bba347a2efa488e478213b673824d046a194ef199fd6b1550224",
    "Aircraft/A320-family/A320-main.xml": "309232da6c41a1c635b8fb512681d20645f113f71945f86c132dcd9aab447bc5",
    "Aircraft/A320-family/"
    + PFD.as_posix(): "9e2377ef084af0f321ff71ad3247d92a08fef2c5ea006ad40af329ee964bc7f2",
}
KT = 1852 / 3600
VIEWS = FLIGHTGEAR / "views.xml"
FRAME_SIZE = (1600, 900)
CAMERAS = ("Chase", "Cockpit", "Left", "Right")
TERRAIN = "sim/rendering/draw-mask/terrain"
SCENERY_CACHE = BASE / "experiment/world/TerraSync"


def camera_state(port, cameras=CAMERAS):
    group = "sim/rendering/camera-group"
    result = {
        "terrain": value(port, TERRAIN),
        "views": [
            value(port, f"{group}/camera[{i}]/name") for i in range(len(cameras))
        ],
    }
    if result["terrain"] is not True or result["views"] != list(cameras):
        raise ValueError("Expected local terrain and all configured cameras")
    return result


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, allow_nan=False, indent=2), encoding="utf8")


def compile_profile(plan):
    if "context" in plan:
        conditions.validate(plan["mode"], plan["context"])
    if plan.get("mode", "split") != "split":
        raise ValueError("Unsupported FlightGear display mode")
    times = plan["bounds_ms"]
    if (
        plan["kind"] != "fictional"
        or plan["side"] != "left"
        or plan["aircraft"] != "A320-200-CFM"
        or len(times) != 6
        or any(type(x) != int for x in times)
        or times[0] != 0
        or times[-1] > 90000
        or any(y - x < 4000 for x, y in itertools.pairwise(times))
        or type(plan["peak_mps"]) != int
        or not 20 <= plan["peak_mps"] <= 30
    ):
        raise ValueError("Not a supported fictional display profile")
    code = (FLIGHTGEAR / "display.nas").read_text(encoding="utf8")
    for name, x in zip(
        ["A", "B", "C", "D", "PEAK"], [*times[1:-1], plan["peak_mps"]], strict=True
    ):
        code = code.replace("@" + name + "@", str(x))
    return code


def background(c):
    code = (FLIGHTGEAR / "traffic.nas").read_text(encoding="ascii")
    _, lat, lon, hdg, _ = conditions.FIELDS[c["origin"]]
    for k, v in zip(
        ("LAT", "LON", "HDG", "COUNT"), (lat, lon, hdg, c["traffic"]), strict=True
    ):
        code = code.replace("@" + k + "@", str(v))
    return code


def scene_inputs():
    return {
        "traffic.nas": sha(FLIGHTGEAR / "traffic.nas"),
        "conditions.py": sha(Path(conditions.__file__)),
        "scene-pins.json": sha(CONFIG_DIR / "scene-pins.json"),
    }


def prepare(plan, export):
    code = compile_profile(plan)
    for name, h in PINS.items():
        if sha(BASE / name) != h:
            raise ValueError(f"Unreviewed build: {name}")
    sandbox = BASE / "experiment"
    folder = sandbox / "A320-family"
    if not folder.exists():
        shutil.copytree(BASE / "Aircraft/A320-family", folder)
    src = (BASE / "Aircraft/A320-family" / PFD).read_bytes()
    line = b"me.ind_spd = dmc.DMController.DMCs[me.number].outputs[0].getValue();"
    if src.count(line) != 1:
        raise ValueError("PFD insert point mismatch")
    (folder / PFD).write_bytes(src.replace(line, line + b"\n" + code.encode("ascii")))
    # The independent test copy omits first-run popups that cover the panel.
    config = (BASE / "Aircraft/A320-family" / CONFIG).read_bytes()
    for dialog in (
        b"updated_dlg.open();",
        b"welcome_dlg.open();",
        b"RENDERING.check();",
        b"ps_loaded_dlg.open();",
    ):
        if dialog not in config:
            raise ValueError("Unrecognized dialog")
        config = config.replace(dialog, b"# AeroTwin: omit setup popup")
    marker = b"# After Start items."
    if config.count(marker) != 1:
        raise ValueError("Model startup hook mismatch")
    config = config.replace(marker, b"settimer(atBegin, 25);")
    startup = b"acconfig.takeoff();"
    if config.count(startup) != 1:
        raise ValueError("Model initialization hook mismatch")
    config = config.replace(
        startup,
        b'settimer(func { setprop("/sim/aerotwin/setup-ms",int(getprop("/sim/time/elapsed-sec")*1000)); acconfig.takeoff(); },18);',
    )
    recorder = (
        (FLIGHTGEAR / "recorder.nas")
        .read_text(encoding="ascii")
        .replace("@OUTPUT@", export)
    )
    driver = (
        (FLIGHTGEAR / "departure.nas").read_text(encoding="ascii") + "\n" + recorder
    )
    if "context" in plan:
        for asset, digest in json.loads(
            (CONFIG_DIR / "scene-pins.json").read_bytes()
        ).items():
            if sha(BASE / "fgdata_2024_1" / asset) != digest:
                raise ValueError(f"Unexpected scene asset {asset}")
        driver += "\n" + background(plan["context"])
    (folder / CONFIG).write_bytes(config + b"\n" + driver.encode("ascii"))
    home = sandbox / "profile"
    home.mkdir(exist_ok=True)
    (home / "downloads").mkdir(exist_ok=True)
    cache = "navdata_2024_1.cache"
    if not (home / cache).exists() and (BASE / "profile" / cache).exists():
        shutil.copyfile(BASE / "profile" / cache, home / cache)
    return folder, home


def fetch(port, route):
    c = HTTPConnection(HOST, port, timeout=15)
    try:
        c.request("GET", route)
        res = c.getresponse()
        if res.status != 200:
            raise ValueError(f"{route} status {res.status}")
        return res.read(6000000)
    finally:
        c.close()


def value(port, prop):
    return json.loads(fetch(port, "/json/" + prop))["value"]


def snapshot(port):
    raw = json.loads(fetch(port, "/json/sim/aerotwin?d=2"))
    return {v["name"]: v["value"] for v in raw["children"]}


def scenery_argument(parser):
    parser.add_argument(
        "--scenery",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Download missing scenery with TerraSync (default). Use --no-scenery for local files only.",
    )


def scenery_options(online):
    if online:
        return ["--enable-terrasync", "--terrasync-dir=" + str(SCENERY_CACHE)]
    options = ["--disable-terrasync", "--proxy=127.0.0.1:1"]
    if (SCENERY_CACHE / "Terrain").is_dir():
        options.append(
            "--fg-scenery="
            + os.pathsep.join(map(str, (SCENERY_CACHE, BASE / "fgdata_2024_1/Scenery")))
        )
    return options


def session(port, folder, home, plan=None, *, online=True):
    c = plan.get("context") if plan else None
    if c is not None:
        conditions.validate(plan["mode"], c)
    return [
        str(BASE / "gpu/fgfs.exe"),
        "--fg-root=" + str(BASE / "fgdata_2024_1"),
        "--aircraft-dir=" + str(folder),
        "--download-dir=" + str(home / "downloads"),
        "--aircraft=A320-200-CFM",
        "--state=takeoff",
        *(
            conditions.arguments(c)
            if c
            else ["--airport=PHNL", "--runway=08R", "--wind=0@0", "--timeofday=noon"]
        ),
        "--launcher=0",
        "--no-default-config",
        "--ignore-autosave",
        "--disable-save-on-exit",
        "--geometry=1600x900",
        "--config=" + str(VIEWS),
        "--prop:double:/sim/view[0]/config/pitch-offset-deg=0",
        "--prop:double:/sim/view[0]/config/x-offset-m=0",
        "--prop:bool:/controls/audio/headset-toggle=true",
        "--disable-fullscreen",
        "--disable-sound",
        *scenery_options(online),
        "--disable-real-weather-fetch",
        "--disable-ai-traffic",
        "--disable-ai-models",
        "--sentry=0",
        "--fgcom=0",
        "--disable-random-buildings",
        "--disable-random-vegetation",
        "--disable-random-objects",
        "--disable-clouds3d",
        "--allow-nasal-from-sockets=0",
        "--prop:bool:/sim/model/occupants=false",
        "--prop:bool:/sim/menubar/visibility=false",
        "--disable-mouse-pointer",
        f"--httpd={HOST}:{port}",
    ]


def observed(port):
    return {
        k: value(port, k)
        for k in (
            "sim/time/gmt-string",
            "environment/wind-speed-kt",
            "environment/wind-from-heading-deg",
            "environment/visibility-m",
            "autopilot/route-manager/destination/airport",
            "sim/time/elapsed-sec",
        )
    }


def wait_for_startup(proc, port, log, *, online, timeout, wait_for_clock=False):
    """Keep the startup timeout for stalls while allowing cold scenery downloads."""
    deadline = time.monotonic() + timeout
    downloaded = 0
    while proc.poll() is None:
        now = time.monotonic()
        try:
            if value(port, "sim/signals/fdm-initialized") and (
                not wait_for_clock or elapsed(port) > 1000
            ):
                return
        except (OSError, ValueError, KeyError):
            pass
        if now >= deadline:
            # TerraSync can hold the simulator clock at zero until the initial
            # tiles arrive. Extend only on measured progress, never on busy alone.
            if not online:
                break
            try:
                current = value(port, "sim/terrasync/downloaded-kbytes")
            except (OSError, ValueError, KeyError):
                break
            if not isinstance(current, (float, int)) or current <= downloaded:
                break
            downloaded = current
            deadline = now + timeout
            print(
                f"Waiting for FlightGear startup. TerraSync downloaded {downloaded:,.0f} KiB.",
                flush=True,
            )
        time.sleep(0.5)
    raise RuntimeError("FlightGear initialization failed. See " + str(log))


def run(dest, plan=None, *, online=True):
    if os.name == "nt":
        import ctypes

        api = ctypes.WinDLL("kernel32", use_last_error=True)
        api.OpenMutexW.restype = ctypes.c_void_p
        handle = api.OpenMutexW(0x100000, False, "org.flightgear.fgfs.primary")
        if handle:
            api.CloseHandle(ctypes.c_void_p(handle))
            raise RuntimeError(
                "Close the existing FlightGear window before the experiment."
            )
    if plan is None:
        plan = json.loads((CONFIG_DIR / "scenario.json").read_text(encoding="utf8"))
    compile_profile(plan)
    dest.mkdir(parents=True)
    save(dest / "scenario.json", plan)
    shutil.copyfile(VIEWS, dest / "views.xml")
    export = f"aerotwin-{time.time_ns()}.txt"
    folder, home = prepare(plan, export)
    stream = home / "Export" / export
    with socket.socket() as s:
        s.bind((HOST, 0))
        port = s.getsockname()[1]
    if online:
        SCENERY_CACHE.mkdir(parents=True, exist_ok=True)
    args = session(port, folder, home, plan, online=online)
    save(dest / "args.json", args)
    with (dest / "fg.log").open("wb") as log:
        proc = subprocess.Popen(
            args,
            cwd=BASE,
            env=os.environ | {"FG_HOME": str(home)},
            stdout=log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
        try:
            wait_for_startup(proc, port, dest / "fg.log", online=online, timeout=150)
            info = {
                k: value(port, k)
                for k in [
                    "sim/version/flightgear",
                    "sim/aircraft",
                    "sim/flight-model",
                    "sim/rendering/gl-renderer",
                    "sim/aircraft-dir",
                ]
            }
            info["camera_start"] = camera_state(port)
            print(info, flush=True)
            save(dest / "info.json", info)
            if (
                info["sim/aircraft"] != "A320-200-CFM"
                or info["sim/flight-model"] != "jsb"
                or Path(info["sim/aircraft-dir"]) != folder
            ):
                raise ValueError("Unexpected aircraft")
            save(
                dest / "provenance.json",
                {
                    "build": PINS,
                    **({"scene": scene_inputs()} if "context" in plan else {}),
                    "recorder_sha256": sha(FLIGHTGEAR / "recorder.nas"),
                    "views_sha256": sha(dest / "views.xml"),
                    "script_sha256": sha(FLIGHTGEAR / "display.nas"),
                    "driver_sha256": sha(FLIGHTGEAR / "departure.nas"),
                    "profile_sha256": sha(dest / "scenario.json"),
                    "pfd_sha256": sha(folder / PFD),
                    "config_sha256": sha(folder / CONFIG),
                },
            )
            prelude(port, dest, stream)
            if "context" in plan:
                info["roll_conditions"] = observed(port)
                save(dest / "info.json", info)
                print(info["roll_conditions"], flush=True)
            record(port, dest, plan)
            if "context" in plan:
                info["end_conditions"] = observed(port)
            info["camera_end"] = camera_state(port)
            save(dest / "info.json", info)
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            if stream.is_file():
                shutil.copyfile(stream, dest / "properties.txt")
                stream.unlink()
            if (home / "fgfs.log").exists():
                shutil.copyfile(home / "fgfs.log", dest / "runtime.log")

    save(dest / "recording.json", recording_hashes(dest))


def recording_hashes(dest):
    return {
        key: sha(dest / key)
        for key in [
            "properties.txt",
            "startup.jsonl",
            "samples.jsonl",
            "frames.jsonl",
            "info.json",
        ]
    }


def elapsed(port):
    return round(value(port, "sim/time/elapsed-sec") * 1000)


def prelude(port, dest, stream):
    deadline = time.monotonic() + 180
    next_notice = 0
    with (dest / "startup.jsonl").open("w", encoding="utf8") as out:
        while time.monotonic() < deadline:
            t = elapsed(port)
            if t > 12000 and (not stream.exists() or not stream.stat().st_size):
                raise RuntimeError("No aircraft recorder data. Inspect the Nasal log.")
            if t >= next_notice:
                print(f"Startup | {t} ms", flush=True)
                next_notice = t + 5000
            try:
                status = snapshot(port)
            except (ValueError, KeyError):
                status = {}
            if status.get("gs", 0) > 0.3 or "epoch" in status:
                return
            start = time.time_ns()
            pixels = fetch(port, "/screenshot?type=jpg")
            stop = time.time_ns()
            end = elapsed(port)
            p = dest / f"startup-{t:06d}.jpg"
            if not p.exists():
                p.write_bytes(pixels)
                row = {
                    "file": p.name,
                    "start_ms": t,
                    "end_ms": end,
                    "wall_ns": [start, stop],
                    "sha256": sha(p),
                }
                out.write(json.dumps(row) + "\n")
                out.flush()
            time.sleep(0.15)
    raise RuntimeError("Aircraft startup timed out")


def capture(port, dest, r):
    start = time.time_ns()
    pixels = fetch(port, "/screenshot?type=jpg")
    stop = time.time_ns()
    after = snapshot(port)
    with Image.open(io.BytesIO(pixels)) as im:
        im.load()
        if im.size != FRAME_SIZE or im.format != "JPEG":
            raise ValueError("Invalid framebuffer")
    name = f"{r['now'] - r['epoch']:06d}.jpg"
    (dest / name).write_bytes(pixels)
    return {
        "file": name,
        "wall_ns": [start, stop],
        "before": r,
        "after": after,
        "sha256": sha(dest / name),
    }


def record(port, dest, plan):
    deadline = time.monotonic() + 320
    due = 0
    next_update = 0
    last = -1
    pending = None

    def finish():
        frame = pending.result()
        index.write(json.dumps(frame, allow_nan=False) + "\n")
        index.flush()

    with (
        (dest / "samples.jsonl").open("w", encoding="utf8") as out,
        (dest / "frames.jsonl").open("w", encoding="utf8") as index,
        ThreadPoolExecutor(1) as worker,
    ):
        while time.monotonic() < deadline:
            if pending and pending.done():
                finish()
                pending = None
            try:
                r = snapshot(port)
                if "epoch" not in r and r.get("now", -1) >= next_update:
                    print(
                        f"Preparing A320 for automatic departure | {r['now'] // 1000} simulator seconds",
                        flush=True,
                    )
                    next_update = r["now"] + 5000
                t = r["now"] - r["epoch"]
            except (ValueError, KeyError):
                if last >= 0:
                    raise
                time.sleep(0.3)
                continue
            if t <= last:
                time.sleep(0.04)
                continue
            last = t
            out.write(json.dumps({"ms": t, "properties": r}, allow_nan=False) + "\n")
            out.flush()
            if t >= due and not pending:
                pending = worker.submit(capture, port, dest, r)
                due = t + 215
                print(
                    t,
                    "ms | ground kt",
                    round(r["gs"], 1),
                    "| AGL ft",
                    round(r["agl"]),
                    "| display kt",
                    round(r["left-shown"], 1),
                    round(r["right-shown"], 1),
                    flush=True,
                )
            if t >= plan["bounds_ms"][-1]:
                if pending:
                    finish()
                return
            time.sleep(0.07)
    raise RuntimeError("Incomplete instrument timeline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dest", type=Path)
    scenery_argument(parser)
    args = parser.parse_args()
    run(args.dest.resolve(), online=args.scenery)
