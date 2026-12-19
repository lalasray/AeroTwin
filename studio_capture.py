"""FlightGear capture for verified Studio plans. No caller-provided executable code."""

import argparse
import csv
import itertools
import json
import math
import os
import shutil
import socket
import sqlite3
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import capture_effects
import crew_video
import details
import display_batch
import encounters
import incident as fg
import live_tracks
import motion_sensors
import movie
import pilot
import rgb_stream
import scenario_bank as bank
import sensors
import world

HOME = fg.BASE / "experiment" / "world"
AI = {
    "A320-200-CFM": "AI/Aircraft/A320/A320-default.xml",
    "777-300ER": "AI/Aircraft/777/77W-Default.xml",
}
ROOT = fg.ROOT
KT = fg.KT


def capability(plan):
    v = plan["settings"]
    if encounters.supported(plan):
        return (
            "Live encounter",
            "Independent point-mass controllers run in FlightGear. Contact uses approximate aircraft envelopes.",
        )
    if plan["adapter"]:
        return (
            "Native A320 display fault",
            "JSBSim drives the departure. The selected display effect runs in the A320 PFD.",
        )
    if v["aircraft"] == bank.AIRBUS and v["phase"] == "departure":
        motion = "Native A320 departure"
    else:
        motion = "Scripted motion"
    effect = capture_effects.specification(v)
    if effect:
        if effect["kind"] == "model switch":
            return motion, "FlightGear model input " + effect[
                "path"
            ] + ". This is a proxy. Check the recorded system response."
        if effect["kind"] == "scene model":
            return (
                motion,
                "FlightGear scenery object with measured slant range in metres. No damage model.",
            )
        if effect["kind"] == "instrument model":
            return (
                motion,
                f"Experimental {v['profile']} channel ({effect['unit']}). Native aircraft instruments and flight dynamics are unchanged.",
            )
        return motion, "A separate virtual sensor uses " + effect[
            "path"
        ] + ". The original instruments remain unchanged."
    if plan["category"] == "Weather":
        return (
            motion,
            "FlightGear weather commands and recorded environment properties. Check the observed values.",
        )
    raise ValueError("Missing FlightGear adapter for " + v["profile"])


def runway(v, cache):
    code = (
        v["destination"]
        if v["phase"] in ("approach", "landing", "descent")
        else v["origin"]
    )
    if not cache.exists():
        raise ValueError("Run FlightGear once to initialize its airport database")
    with sqlite3.connect(cache.as_uri() + "?mode=ro", uri=True) as db:
        for ident in dict.fromkeys([code, world.AIRPORTS[code]["icao"]]):
            if not ident:
                continue
            row = db.execute(
                """SELECT p.ident,p.lat,p.lon,a.elev_m,r.heading FROM positioned a
                JOIN positioned p ON p.airport=a.rowid JOIN runway r ON p.rowid=r.rowid
                WHERE a.ident=? AND r.surface in (1,2) ORDER BY r.length_ft DESC, p.ident LIMIT 1""",
                (ident,),
            ).fetchone()
            if (
                row
                and abs(row[1] - world.AIRPORTS[code]["lat"]) < 0.3
                and abs(row[2] - world.AIRPORTS[code]["lon"]) < 0.3
            ):
                return {
                    "code": ident,
                    "runway": row[0],
                    "lat": row[1],
                    "lon": row[2],
                    "elevation": row[3],
                    "heading": row[4],
                }
    raise ValueError(
        f"No matched paved FlightGear runway at {code}. No alternate airport substituted."
    )


def metar(v, field):
    # Set horizontal wind in runway coordinates. FG parses the atmosphere.
    speed = math.hypot(v["headwind_mps"], v["crosswind_mps"])
    angle = (
        field["heading"]
        + math.degrees(math.atan2(v["crosswind_mps"], v["headwind_mps"]))
    ) % 360
    wind = f"{round(angle) or 360:03d}{round(speed / KT):02d}" if speed else "00000"
    if v["gust_mps"]:
        wind += f"G{round((speed + v['gust_mps']) / KT):02d}"
    sky = ("SKC", "FEW", "FEW", "SCT", "SCT", "BKN", "BKN", "BKN", "OVC")[
        v["cloud_oktas"]
    ]
    if sky != "SKC":
        sky += f"{round(v['cloud_base_m'] / 30.48):03d}"
    wx = {
        "Snow": "SN",
        "Rain": "RA",
        "Fog": "FG",
        "Haze": "HZ",
        "Thunderstorm": "TSRA",
    }.get(v["weather"], "")

    def temp(t):
        return ("M" if t < 0 else "") + f"{abs(t):02d}"

    t = v["temperature_c"]
    return f"{field['code']} 15{v['hour_utc']:02d}00Z {wind}KT {min(v['visibility_m'], 9999):04d} {wx} {sky} {temp(t)}/{temp(t - (1 if wx else 6))} Q{v['pressure_hpa']:04d}"


def pfd(plan):
    v = plan["settings"]
    mode = plan["adapter"]
    side = 0 if v.get("side") == "left" else 1
    a, b, c, d = [row[0] for row in plan["timeline"][1:5]]
    active = f"me.number=={side} and ((atT>={a} and atT<{b}) or (atT>={c} and atT<{d}))"
    code = """
var atPath="/sim/aerotwin/";
var atSide=me.number==0?"left":"right";
var atNow=int(getprop("/sim/time/elapsed-sec")*1000);
var atEpoch=getprop(atPath~"epoch");
var atT=atEpoch==nil?-10000:atNow-atEpoch;
"""
    gate = "if (dmc.DMController.DMCs[me.number].outputs[0] != nil) {"
    raw = "me.ind_spd = dmc.DMController.DMCs[me.number].outputs[0].getValue();"
    block = "var atRaw=me.ind_spd;\n"
    if mode == "split":
        block += f"if(me.number==0 and atT>={a} and atT<{d}) me.ind_spd+=({v['strength']}/0.51444444)*math.min(1,math.min((atT-{a})/{b - a},({d}-atT)/{d - c}));\n"
    if mode == "intermittent":
        for start, stop, scale in ((a, b, 1), (c, d, 0.65)):
            block += f"if(me.number=={side} and atT>={start} and atT<{stop}) me.ind_spd+=({v['strength'] * scale}/0.51444444)*(1-math.abs(2*(atT-{start})/{stop - start}-1));\n"
    if mode == "outage":
        code += f'if({active}) {{setprop(atPath~atSide~"-ms",atNow);setprop(atPath~atSide~"-valid",0);}}\n'
    cond = (
        gate.replace(" != nil", " != nil and !(" + active + ")")
        if mode == "outage"
        else gate
    )
    block += """
setprop(atPath~atSide~"-valid",1);
setprop(atPath~atSide~"-ms",atNow);
setprop(atPath~atSide~"-raw",atRaw);
setprop(atPath~atSide~"-shown",me.ind_spd);
"""
    src = (fg.BASE / "Aircraft/A320-family" / fg.PFD).read_text(encoding="utf8")
    if src.count(gate) != 1 or src.count(raw) != 1:
        raise ValueError("Unexpected PFD")
    return src.replace(gate, code + cond).replace(raw, raw + "\n" + block)


def aircraft(plan, native, with_pilot=False):
    if plan["settings"]["aircraft"] == bank.BOEING:
        source = fg.BASE / "Aircraft/777"
        folder = HOME / "Aircraft/777"
        if not folder.exists():
            shutil.copytree(source, folder)
        model = Path("Models/777-300ER.xml")
        body = (source / model).read_bytes()
        gate = b"/sim/current-view/internal"
        if body.count(gate) != 1:
            raise ValueError("Unrecognized 777 visibility switch")
        (folder / model).write_bytes(body.replace(gate, b"/sim/aerotwin/hide-shell"))
        return folder
    for name, h in fg.PINS.items():
        if fg.sha(fg.BASE / name) != h:
            raise ValueError("Unexpected FlightGear installation")
    folder = HOME / "Aircraft/A320-family"
    if not folder.exists():
        shutil.copytree(fg.BASE / "Aircraft/A320-family", folder)
    (folder / fg.PFD).write_text(pfd(plan), encoding="utf8")
    src = (fg.BASE / "Aircraft/A320-family" / fg.CONFIG).read_bytes()
    for popup in (
        "updated_dlg.open();",
        "welcome_dlg.open();",
        "RENDERING.check();",
        "ps_loaded_dlg.open();",
    ):
        src = src.replace(popup.encode(), b"# Omit first-run popup")
    begin = b'setprop("/sim/aerotwin/ready",1);'
    if native:
        begin += b"atBegin();"
    src = src.replace(
        b"acconfig.takeoff();", b"settimer(func {acconfig.takeoff();},18);"
    )
    src = src.replace(b"# After Start items.", b"settimer(func {" + begin + b"},25);")
    pilot.install(folder, with_pilot)
    departure = (ROOT / "departure.nas").read_bytes()
    if with_pilot:
        if departure.count(b"controls.gearDown(-1);") != 1:
            raise ValueError("Unexpected gear controller")
        departure = departure.replace(
            b"controls.gearDown(-1);", b'setprop("/sim/aerotwin/pm-request-gear",1);'
        )
    (folder / fg.CONFIG).write_bytes(src + b"\n" + departure)
    return folder


def live_code(scene, field):
    models = []
    airborne = scene["kind"] == "airborne"
    for i, a in enumerate(scene["actors"]):
        models.append(
            {
                "state": a["position_m"] + a["velocity_mps"],
                "gap": a["track_gap_ms"],
                "bias": a["height_bias_m"],
                "acc": a["response_accel_mps2"],
                "delay": a["delay_ms"] if a["delay_ms"] is not None else -1,
                "r": a["radius_m"],
                "vertical": a["vertical_radius_m"],
                "target": (5, -5, 9)[i],
                "angle": 0,
                "height": field["elevation"]
                + (
                    1400 if airborne else (3.2 if a["aircraft"] == bank.AIRBUS else 5.5)
                ),
            }
        )
    code = (ROOT / "live_traffic.nas").read_text(encoding="ascii")
    for k, x in {
        "MODELS": json.dumps(models),
        "AIRBORNE": int(airborne),
        "ROLL": int(scene["kind"] == "rollout"),
        "RANGE": scene.get("visual_range_m", 1e9),
        "STEP": scene["step_ms"],
        "BOUNDARY": scene.get("boundary_m", 0),
        "WARN": scene.get("warning_margin_m", 0),
        "HORIZON": scene["duration_ms"],
    }.items():
        code = code.replace("@" + k + "@", str(x))
    return code


def trajectories(plan, field, branch, native):
    v = plan["settings"]
    alt = field["elevation"]
    offset = 3.2 if v["aircraft"] == bank.AIRBUS else 5.5
    frames = []
    if branch:
        actors = branch["scene"]["actors"]
        return (
            [AI[a["aircraft"]] for a in actors[1:]],
            [],
            branch["scene"]["duration_ms"],
        )
    end = plan["timeline"][-1][0]
    if not v["traffic"] and native:
        return [], [], end
    for ms in [*range(0, end, 500), end]:
        s = ms / 1000
        dt = (end - ms) / 1000
        phase = v["phase"]
        pitch = 0
        if phase == "ground":
            x, h, speed, vz = 70 + s * 5, 0, 5, 0
        elif phase == "departure":
            speed = min(88, s * 3)
            x = 50 + speed * s - 0.5 * speed**2 / 3
            h = max(0, s - 26) * 10
            vz = 10 if h else 0
            pitch = min(9, max(0, s - 24) * 3)
        elif phase == "cruise":
            x, h, speed, vz = s * 224, 9900, 224, 0
        elif phase == "descent":
            x, h, speed, vz = -dt * 172, 2400 + dt * 7, 172, -7
        else:
            remaining = dt - (9 if phase == "landing" else -24)
            speed = max(45, 74 + min(0, remaining) * 2.5)
            x = 320 - remaining * (74 + speed) / 2
            h = max(0, remaining * 3.65)
            pitch = min(3, h)
            vz = -3.65 if h else 0
        point = [ms, [x, 0, alt + offset + h, 0, pitch, 0, speed, vz]]
        for i in range(v["traffic"]):
            point.append(
                [
                    s * (110 + i * 20) - 1800,
                    (-1) ** i * 2800,
                    alt + 1600 + i * 550,
                    0,
                    0,
                    0,
                    110 + i * 20,
                    0,
                ]
            )
        frames.append(point)
    return [AI[bank.AIRBUS]] * v["traffic"], frames, end


def driver(plan, field, branch, native, export, with_pilot=False):
    v = plan["settings"]
    traffic, frames, end = trajectories(plan, field, branch, native)
    a = v["onset_ms"]
    b = a + v["first_ms"]
    c = b + v["middle_ms"]
    d = c + v["last_ms"]
    start = (
        'settimer(func {controls.autostart();},7); settimer(func {at("ready",1);},35);'
        if v["aircraft"] == bank.BOEING
        else ""
    )
    params = {
        "PILOTCODE": pilot.code(plan) if with_pilot else "",
        "PILOTSTEP": 'if(epoch==nil and getprop(base~"ready")==1)setprop("/sim/max-simtime-per-frame",1/40); crewStep(now);'
        if with_pilot
        else "",
        "LAT": field["lat"],
        "LON": field["lon"],
        "HDG": field["heading"],
        "CLOCK": export + ".clock.txt",
        "LIVECODE": live_code(branch["scene"], field) if branch else "",
        "LIVEUPDATE": "liveMove(ms);return;" if branch else "",
        "ACTORS": json.dumps(traffic),
        "AIRBORNE": int(
            branch["scene"]["kind"] == "airborne"
            if branch
            else v["phase"] in ("cruise", "descent")
        ),
        "FRAMES": json.dumps(frames),
        "STOP": end,
        "NATIVE": int(native),
        "START": start,
        "A": a,
        "B": b,
        "C": c,
        "D": d,
        "END": {"Clears": 0, "Persists": 1, "Partial recovery": 0.4}[v["outcome"]],
        "STRENGTH": v.get("strength", 1),
        "RISE": "1" if v["style"] == "Abrupt" else "(t-@A@)/(@B@-@A@)",
        "MODULATE": {
            "Recurring": "if(t>=@B@ and t<@C@) u=0;",
            "Fluctuating": "u*=0.75+0.25*math.sin(t/500);",
        }.get(v["style"], ""),
        "EFFECT": {
            "Reduced visibility": f'setprop("/environment/visibility-m",{v["visibility_m"]}*(1-u*0.65));',
            "Rain band": 'setprop("/environment/rain-norm",u);',
            "Turbulence encounter": 'setprop("/environment/turbulence/magnitude-norm",u*0.4);',
            "Headwind variation": f'setprop("/environment/wind-speed-kt",{v["headwind_mps"] / KT}+u*8);',
        }.get(v["profile"], capture_effects.compile_effect(v)),
    }
    code = (ROOT / "studio_capture.nas").read_text(encoding="ascii")
    for _ in range(2):
        for k, x in params.items():
            code = code.replace("@" + k + "@", str(x))
    code += "\n" + (ROOT / "recorder.nas").read_text(encoding="ascii").replace(
        "@OUTPUT@", export
    )
    return (
        "<PropertyList><nasal><atStudio><script><![CDATA["
        + code
        + "]]></script></atStudio></nasal></PropertyList>",
        end,
        len(traffic),
    )


def command(port, folder, cfg, v, field, online=False, crew=False):
    args = fg.session(port, folder, HOME)
    views = fg.VIEWS.read_text(encoding="utf8")
    if v["aircraft"] == bank.BOEING:
        views = views.replace(
            "<x>27</x><y>16</y><z>61</z>", "<x>46</x><y>27</y><z>104</z>"
        ).replace("2.1</x>", "3.6</x>")
        args.append("--prop:bool:/sim/aerotwin/hide-shell=false")
    if crew:
        views = pilot.views(views)
        args[args.index("--geometry=1600x900")] = "--geometry=2400x900"
    path = cfg.with_name("views.xml")
    path.write_text(views, encoding="utf8")
    args[args.index("--config=" + str(fg.VIEWS))] = "--config=" + str(path)
    remove = ["--airport=", "--runway=", "--wind=", "--timeofday=", "--aircraft="]
    if v["aircraft"] == bank.BOEING:
        remove.append("--state=")
    if online:
        remove += ["--disable-terrasync", "--proxy="]
    args = [x for x in args if not x.startswith(tuple(remove))]
    args += [
        "--aircraft=" + v["aircraft"],
        "--config=" + str(cfg),
        "--airport=" + field["code"],
        "--runway=" + field["runway"],
        f"--start-date-gmt=2025:06:15:{v['hour_utc']:02d}:00:00",
        "--metar=" + metar(v, field),
        "--visibility=" + str(v["visibility_m"]),
        "--prop:string:/autopilot/route-manager/destination/airport="
        + v["destination"],
    ]
    if online:
        args += ["--enable-terrasync", "--terrasync-dir=" + str(HOME / "TerraSync")]
    elif (HOME / "TerraSync/Terrain").is_dir():
        args += [
            "--fg-scenery="
            + os.pathsep.join(
                str(p) for p in (HOME / "TerraSync", fg.BASE / "fgdata_2024_1/Scenery")
            )
        ]
    return args


def record(pid, port, dest, duration, clock, crew=False):
    budget = 310 + duration / (110 if crew else 250)
    deadline = time.monotonic() + budget
    last_now, last_change = None, time.monotonic()
    with rgb_stream.Camera(pid, dest, 2400 if crew else 1600) as camera:
        while time.monotonic() < deadline:
            if camera.errors:
                raise RuntimeError(camera.errors[0])
            if not camera.frames and time.monotonic() > deadline - budget + 15:
                raise ValueError("No RGB frames")
            row = fg.snapshot(port)
            epoch = row.get("epoch")
            now = row.get("now", 0)
            if last_now != now:
                last_now, last_change = now, time.monotonic()
            if time.monotonic() - last_change > 25:
                raise ValueError("Simulator clock stopped. See fg.log")
            if now > 12000 and not camera.frames:
                raise ValueError("No window frames received")
            if now > 12000 and not clock.exists():
                raise ValueError("No per-frame telemetry")
            if epoch is None and now > 145000:
                raise ValueError("No aircraft startup")
            if "terminal-ms" in row:
                duration = int(row["terminal-ms"])
            if epoch is not None and now - epoch > duration + 650:
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("FlightGear capture timed out")
    shutil.copyfile(clock, dest / "clock.txt")
    samples = rgb_stream.parse_clock(dest / "clock.txt")
    rgb_stream.align(dest, camera.frames, samples, epoch, duration)
    return epoch, duration


def run(plan, dest, settings=None, online=False, with_pilot=False):
    if not isinstance(with_pilot, bool) or (with_pilot and not pilot.supported(plan)):
        raise ValueError(
            "The monitoring pilot requires an A320 departure with an airspeed display scenario"
        )
    if bank.create(plan["category"], plan["seed"], plan["settings"])[
        0
    ] != plan or not plan.get("route"):
        raise ValueError("Choose an unmodified worldwide plan")
    v = plan["settings"]
    branch = encounters.simulate(plan, settings) if encounters.supported(plan) else None
    if settings and not branch:
        raise ValueError("Unsupported traffic controls")
    native = not branch and v["phase"] == "departure" and v["aircraft"] == bank.AIRBUS
    if os.name == "nt":
        import ctypes

        api = ctypes.WinDLL("kernel32")
        api.OpenMutexW.restype = ctypes.c_void_p
        handle = api.OpenMutexW(0x100000, False, "org.flightgear.fgfs.primary")
        if handle:
            api.CloseHandle(ctypes.c_void_p(handle))
            raise ValueError("Close the current FlightGear window first")
    HOME.mkdir(exist_ok=True, parents=True)
    for sub in ("downloads", "Export", "TerraSync"):
        (HOME / sub).mkdir(exist_ok=True)
    cache = "navdata_2024_1.cache"
    for source in (fg.BASE / "experiment/profile", fg.BASE / "profile"):
        if not (HOME / cache).exists() and (source / cache).is_file():
            shutil.copyfile(source / cache, HOME / cache)
    field = runway(v, HOME / cache)
    dest = dest.resolve()
    dest.mkdir(parents=True)
    fg.save(dest / "studio-plan.json", plan)
    if branch:
        fg.save(dest / "branch.json", branch)
    folder = aircraft(plan, native, with_pilot)
    export = f"world-{time.time_ns()}.txt"
    xml, duration, count = driver(plan, field, branch, native, export, with_pilot)
    cfg = dest / "driver.xml"
    cfg.write_text(xml, encoding="ascii")
    with socket.socket() as s:
        s.bind((fg.HOST, 0))
        port = s.getsockname()[1]
    args = command(port, folder, cfg, v, field, online, with_pilot)
    cameras = pilot.CAMERAS if with_pilot else fg.CAMERAS
    fg.save(dest / "args.json", args)
    stream = HOME / "Export" / export
    info = {
        "field": field,
        "duration_ms": duration,
        "traffic": count,
        "native": native,
        "pilot": with_pilot,
        "crew": with_pilot,
        "scope": capability(plan),
        "effect": capture_effects.specification(v),
        "plan": plan["id"],
        "requested": v,
        "driver_sha256": fg.sha(cfg),
        "views_sha256": fg.sha(dest / "views.xml"),
    }
    fg.save(dest / "info.json", info)
    print(dest, field, flush=True)
    with (dest / "fg.log").open("wb") as log:
        proc = subprocess.Popen(
            args,
            cwd=fg.BASE,
            env=os.environ | {"FG_HOME": str(HOME)},
            stdout=log,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
        )
        try:
            deadline = time.monotonic() + 210
            while time.monotonic() < deadline and proc.poll() is None:
                try:
                    if (
                        fg.value(port, "sim/signals/fdm-initialized")
                        and fg.elapsed(port) > 1000
                    ):
                        break
                except (OSError, KeyError, ValueError):
                    pass
                time.sleep(0.5)
            else:
                raise RuntimeError(
                    "FlightGear initialization failed. See " + str(dest / "fg.log")
                )
            info["camera"] = fg.camera_state(port, cameras)
            for k in (
                "sim/version/flightgear",
                "sim/aircraft",
                "sim/flight-model",
                "sim/rendering/gl-renderer",
                "systems/acconfig/mismatch-reason",
            ):
                try:
                    info[k] = fg.value(port, k)
                except (KeyError, ValueError):
                    pass
            if info["sim/aircraft"] != v["aircraft"] or (
                v["aircraft"] == bank.AIRBUS
                and info.get("systems/acconfig/mismatch-reason") != "XX"
            ):
                raise ValueError("FlightGear aircraft initialization mismatch")
            fg.save(dest / "info.json", info)
            print(info, flush=True)
            info["epoch"], info["duration_ms"] = record(
                proc.pid,
                port,
                dest,
                duration,
                stream.with_suffix(".txt.clock.txt"),
                with_pilot,
            )
            info["camera_end"] = fg.camera_state(port, cameras)
            info["airport_mesh_found"] = any(
                next((path / "Terrain").glob("*/*/" + field["code"] + ".btg*"), None)
                for path in (HOME / "TerraSync", fg.BASE / "fgdata_2024_1/Scenery")
            )
            fg.save(dest / "info.json", info)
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
    return finish(dest)


def load(path):
    return json.loads(path.read_bytes())


def srt(ms):
    return (
        f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    )


def frames_for(dest, info):
    result = []
    previous_capture = -1
    for name in ("startup.jsonl", "frames.jsonl"):
        for line in (dest / name).read_bytes().splitlines():
            f = json.loads(line)
            a, b = f["before"]["now"], f["after"]["now"]
            if "capture_ns" in f:
                left, right = f["wall_ns"]
                if not (
                    left <= f["capture_ns"] < right
                    and right - left <= 250_000_000
                    and previous_capture < f["capture_ns"]
                ):
                    raise ValueError("Bad RGB timestamp bracket")
                previous_capture = f["capture_ns"]
            if not 0 <= b - a <= 3500 or (result and a < result[-1][2]):
                raise ValueError("Bad camera timing")
            if f["file"] != f"{a:08d}.jpg" or fg.sha(dest / f["file"]) != f["sha256"]:
                raise ValueError("RGB file mismatch")
            result.append(((a + b) // 2, a, b, f))
    active = [row for row in result if row[1] >= info["epoch"]]
    if (
        len(active) < 3
        or active[0][1] - info["epoch"] > 3500
        or active[-1][1] < info["epoch"] + info["duration_ms"]
    ):
        raise ValueError("Incomplete camera coverage")
    if max(n[0] - m[0] for m, n in itertools.pairwise(active)) > 3500:
        raise ValueError("Camera gap over 3.5 seconds")
    if (
        len({row[3]["before"]["lon"] for row in active}) < 3
        and len({row[3]["before"]["lat"] for row in active}) < 3
    ):
        raise ValueError("Stationary capture")
    for i in range(info["traffic"]):
        if not active[-1][3]["before"].get(f"traffic{i + 1}-registered"):
            raise ValueError("FlightGear failed to register a traffic model")
    return result


def check_displays(plan, active, epoch):
    """Verify both tapes at their own most recent PFD update, not the JPEG time."""
    p = bank.executable(plan, readouts=True)
    stats = []
    side = p["side"]
    for r in active:
        for name in ("left", "right"):
            t = r[name + "-ms"] - epoch
            raw = r[name + "-raw"] * KT
            measured = r[name + "-shown"] * KT if r[name + "-valid"] else None
            expected = display_batch.value(t, raw, p) if name == side else raw
            if r["now"] - r[name + "-ms"] > 500 or (expected is None) != (
                measured is None
            ):
                raise ValueError("Stale or incorrectly blanked " + name + " airspeed")
            if expected is not None and abs(measured - expected) > 0.0001:
                raise ValueError("Incorrect " + name + " airspeed waveform")
            if name == side and (measured is None or abs(raw - measured) > 0.0001):
                stats.append(t)
    _, a, b, c, d, _ = p["bounds_ms"]
    windows = [(a, d)] if plan["adapter"] == "split" else [(a, b), (c, d)]
    if any(not any(first <= t < last for t in stats) for first, last in windows):
        raise ValueError("Display episode missing from the camera stream")
    return len(stats)


def finish(dest):
    plan = load(dest / "studio-plan.json")
    info = load(dest / "info.json")
    epoch = info["epoch"]
    if info.get("camera") != info.get("camera_end"):
        raise ValueError("Camera layout changed during capture")
    frames = frames_for(dest, info)
    origin = frames[0][0]
    duration = frames[-1][2] - origin
    motion = tracks = monitoring = None
    if "capture_ns" in frames[0][3] and not (dest / "clock.txt").is_file():
        raise ValueError("Missing simulator clock for captured images")
    if (dest / "clock.txt").is_file():
        packets = rgb_stream.parse_clock(dest / "clock.txt")
        motion = motion_sensors.export(dest, packets, info, origin)
        if info.get("pilot"):
            monitoring = pilot.export(dest, packets, info, origin, frames[-1][2])
        if (dest / "branch.json").is_file():
            tracks = live_tracks.export(
                dest, packets, load(dest / "branch.json"), epoch
            )
    names, kinds, samples = details.parse(dest / "properties.txt")
    controls = sum(x.startswith("/controls/") for x in names)
    if (
        not controls
        or samples[0][0] > epoch
        or samples[-1][0] < epoch + info["duration_ms"] - 2000
    ):
        raise ValueError("Missing cockpit coverage")
    data = {
        "names": names,
        "types": kinds,
        "units": [details.unit(k) for k in names],
        "origin_ms": origin,
        "samples": [(t - origin, d) for t, d in samples],
    }
    details.exports(dest, data)
    native = info["native"]
    if native:
        readings = sensors.export(dest, data, load(sensors.CONFIG))
        if plan["adapter"] == "outage":
            # The PFD retains its last numeric backing value when hidden.
            # Remove that value from the derived readout for invalid samples.
            rows = readings["rows"]
            side = plan["settings"]["side"]
            valid = names.index("/sim/aerotwin/" + side + "-valid")
            for row, (_, state) in zip(
                rows, details.states(len(names), data["samples"]), strict=True
            ):
                if state[valid] != "1":
                    row[side + "_display_mps"] = None
            with (dest / "sensors.csv").open("w", encoding="utf8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            meta = load(dest / "sensor-info.json")
            meta["csv_sha256"] = fg.sha(dest / "sensors.csv")
            fg.save(dest / "sensor-info.json", meta)
    keys = [
        "lat",
        "lon",
        "alt-ft",
        "gs",
        "pitch",
        "roll",
        "heading",
        "pressure-inhg",
        "temperature-c",
        "wind-kt",
        "visibility",
        "cue-level",
        "channel-source",
        "channel-valid",
        "channel-value",
        "model-switch",
        "object-lat",
        "object-lon",
        "object-alt-ft",
        "object-registered",
        "left-raw",
        "left-shown",
        "left-valid",
        "right-raw",
        "right-shown",
        "right-valid",
    ]
    with (dest / "alignment.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "file",
                "elapsed_ms",
                "event_ms",
                "before_ms",
                "after_ms",
                "nearest_properties_ms",
                *keys,
            ]
        )
        for mid, a, b, frame in frames:
            row = frame["before"]
            w.writerow(
                [
                    frame["file"],
                    mid - origin,
                    mid - epoch,
                    a - origin,
                    b - origin,
                    min(samples, key=lambda item: abs(item[0] - mid))[0] - origin,
                    *[
                        row.get(k)
                        if not (
                            k == "channel-value"
                            and row.get("channel-valid") == 0
                            or k.endswith("-shown")
                            and row.get(k.replace("-shown", "-valid")) == 0
                        )
                        else None
                        for k in keys
                    ],
                ]
            )
    active = [row[3]["before"] for row in frames if row[1] >= epoch]
    observed = {
        k: [
            min(r[k] for r in active if r.get(k) != None),
            max(r[k] for r in active if r.get(k) != None),
        ]
        for k in (
            "visibility",
            "wind-kt",
            "pressure-inhg",
            "temperature-c",
            "gs",
            "alt-ft",
            "roll",
            "pitch",
        )
        if any(r.get(k) != None for r in active)
    }
    if info.get("effect"):
        spec = info["effect"]
        if spec["kind"] == "scene model":
            distances = [
                r["channel-value"]
                for r in active
                if r.get("object-registered") and r.get("channel-valid")
            ]
            if len(set(distances)) < 3:
                raise ValueError("No moving proximity measurements")
            observed["minimum_slant_range_m"] = min(distances)
            affected = len(distances)
        elif spec["kind"] == "model switch":
            affected = sum(bool(r.get("model-switch")) for r in active)
        else:
            affected = sum(
                r.get("channel-valid") == 0
                or abs(r.get("channel-source", 0) - r.get("channel-value", 0)) > 1e-7
                for r in active
            )
        if not affected:
            raise ValueError(
                "No captured samples of selected effect on " + spec["path"]
            )
        observed["affected_frames"] = affected
    if plan["adapter"]:
        observed["affected_frames"] = check_displays(plan, active, epoch)
    if not native and any(
        abs(r[k] - r["command-" + k]) > 0.00001 for k in ("lat", "lon") for r in active
    ):
        raise ValueError("Command and observed simulator pose differ")
    if (dest / "branch.json").is_file():
        events = load(dest / "branch.json")["events"]
    else:
        events = plan["timeline"]
    events = [
        [0, "FlightGear startup"],
        *[[t + epoch - origin, text] for t, text in events],
    ]
    if monitoring:
        events.extend(
            [e["elapsed_ms"], e["text"]] for e in load(dest / "pilot-events.json")
        )
        events.sort(key=lambda e: e[0])
    fg.save(dest / "timeline.json", events)
    captions = []
    for i, (t, text) in enumerate(events):
        stop = events[i + 1][0] if i + 1 < len(events) else duration
        if stop > t:
            captions.append(
                f"{len(captions) + 1}\n{srt(t)} --> {srt(stop)}\n{text}\n\n"
            )
    (dest / "timeline.srt").write_text("".join(captions), encoding="utf8")
    movie.encode(
        dest, [(mid - origin, row["file"]) for mid, _, _, row in frames], duration
    )
    if info.get("crew"):
        crew_video.encode(dest, frames, pilot.RECTS)
        crew_video.review(dest)
    summary = {
        "camera_rect_xywh": pilot.RECTS
        if info.get("crew")
        else {
            name: [i % 2 * 800, i // 2 * 450, 800, 450]
            for i, name in enumerate(fg.CAMERAS)
        },
        "plan": plan["id"],
        "scope": info["scope"],
        "frames": len(frames),
        "epoch_ms": epoch,
        "origin_ms": origin,
        "event_zero_ms": epoch - origin,
        "duration_ms": duration,
        "properties": len(names),
        "event_camera_fps": round(
            (len(active) - 1) * 1000 / (active[-1]["now"] - active[0]["now"]), 3
        ),
        "controls": controls,
        "property_snapshots": len(samples),
        "observed": observed,
        "effect": info.get("effect"),
        "airport_mesh_found": info.get("airport_mesh_found"),
        "notes": "Elapsed time uses the first frame midpoint. Event time is relative to the motion trigger. Raw FlightGear inputs can differ from requested conditions. "
        + (
            "Image timing uses adjacent simulator clock samples around the Windows capture timestamp. Rendering latency is unknown."
            if motion
            else "Legacy HTTP camera request brackets."
        ),
        "live_motion": tracks,
        "motion_sensor": motion,
        "pilot": monitoring,
        "distinct_event_images": len(
            {frame["sha256"] for _, a, _, frame in frames if a >= epoch}
        ),
        "max_event_frame_gap_ms": max(
            b["now"] - a["now"] for a, b in itertools.pairwise(active)
        ),
        "sensors": "A320 simulated sensors"
        if native
        else "Motion-derived IMU and outside pressure. The underlying aircraft model inertial inputs do not describe the driven pose.",
        "hashes": {
            k: fg.sha(dest / k)
            for k in (
                "studio-plan.json",
                "info.json",
                "properties.txt",
                "frames.jsonl",
                "startup.jsonl",
                "alignment.csv",
                "flight.mp4",
                "readings.csv",
                "controls.csv",
                *[
                    k
                    for k in (
                        "clock.txt",
                        "sensors.csv",
                        "sensor-info.json",
                        "motion-sensors.csv",
                        "motion-sensor-info.json",
                        "pilot.csv",
                        "pilot-events.json",
                        "wrist-imu.csv",
                        "gaze.csv",
                        "crew-cameras.csv",
                        "crew-review.html",
                        "captain.mp4",
                        "first-officer.mp4",
                        "branch.json",
                        "live-tracks.csv",
                        "timeline.srt",
                        "timeline.json",
                        "driver.xml",
                        "views.xml",
                    )
                    if (dest / k).is_file()
                ],
            )
        },
    }
    fg.save(dest / "capture.json", summary)
    return summary


def destination():
    return ROOT / "runs" / ("FG-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="Studio Download JSON or saved plan")
    parser.add_argument(
        "--scenery",
        action="store_true",
        help="Allow FlightGear TerraSync to fetch scenery",
    )
    parser.add_argument(
        "--pilot", action="store_true", help="Enable the A320 monitoring pilot"
    )
    args = parser.parse_args()
    plan = load(args.plan)
    settings = plan.pop("participant_settings", {})
    for key in ("title", "notes"):
        plan.pop(key, None)
    print(
        json.dumps(
            run(plan, destination(), settings, args.scenery, args.pilot), indent=2
        )
    )


if __name__ == "__main__":
    main()
