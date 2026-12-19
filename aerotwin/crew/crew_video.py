"""Track each rendered head within its own FlightGear seat camera."""

import csv
import json
import math
import re
import subprocess
from xml.etree import ElementTree as ET

import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

from aerotwin.crew import wearables
from aerotwin.paths import WEB

WIDTH, HEIGHT = 480, 360


def projected_heads(rows, role, view, boeing=False):
    # Camera offsets relative to the pinned centre eye in the deck frame.
    def field(name):
        return float(view.findtext(name))

    camera = np.array(
        [
            (0.21 if boeing else 0.28111) + field("view/z"),
            (0 if boeing else 0.00015) + field("view/x"),
            (0.765 if boeing else 0.66674) + field("view/y"),
        ]
    )
    axes = wearables.rotation(-field("view/heading-deg"), field("view/pitch-deg"))
    neck, head = wearables.body(rows, role + "-head")
    centre = neck + wearables.rotate(head, [0.028, 0, -0.13]) * wearables.FLIP
    local = ((centre - camera) * wearables.FLIP) @ axes
    if np.any(local[:, 0] <= 0):
        raise ValueError("Pilot behind camera")
    focal = 225 / math.tan(math.radians(field("perspective/fovy-deg") / 2))
    pixels = local[:, 1:] * focal / local[:, :1] + [400, 225]
    if not np.all((pixels >= 0) & (pixels < [800, 450])):
        raise ValueError("Pilot head outside seat camera")
    return pixels


def windows(centres, ticks):
    focus = centres[0]
    last = ticks[0]
    for centre, t in zip(centres, ticks, strict=True):
        focus = focus + (centre - focus) * (1 - math.exp(-(t - last) / 100.0))
        last = t
        corner = np.clip(focus - [WIDTH / 2, 115], 0, [800 - WIDTH, 450 - HEIGHT])
        x, y = 2 * np.rint(corner / 2).astype(int)
        yield int(x), int(y)


def encode(dest, frames, rects):
    """Extract moving windows with no frame interpolation. Verify every decoded PTS."""
    boeing = (
        json.loads((dest / "info.json").read_bytes())["requested"]["aircraft"]
        == "777-300ER"
    )
    cameras = ET.parse(dest / "views.xml").findall(".//camera-group/camera")
    clock = json.loads((dest / "movie.json").read_bytes())["timestamps_ms"]
    samples = [f[3]["before"] for f in frames]
    ticks = [f[0] - frames[0][0] for f in frames]
    if ticks != clock[: len(ticks)]:
        raise ValueError("Unexpected crew camera clock")
    ffmpeg = get_ffmpeg_exe()

    def run(*args):
        try:
            return subprocess.run(
                [ffmpeg, "-nostdin", "-hide_banner", *args],
                cwd=dest,
                check=True,
                capture_output=True,
                text=True,
                encoding="utf8",
                errors="replace",
            ).stderr
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(exc.stderr[-1500:]) from exc

    with (dest / "crew-cameras.csv").open("w", encoding="utf8", newline="") as fp:
        out = csv.writer(fp)
        out.writerow(
            [
                "file",
                "elapsed_ms",
                "pilot",
                "head_x",
                "head_y",
                "crop_x",
                "crop_y",
                "width",
                "height",
            ]
        )
        for role, camera in zip(wearables.ROLES, cameras[4:], strict=True):
            name = wearables.ROLES[role]
            x0, y0, _, _ = rects[camera.findtext("name")]
            centres = projected_heads(samples, role, camera, boeing)
            commands = []
            prior = None
            for t, centre, (x, y), frame in zip(
                ticks, centres, windows(centres, ticks), frames, strict=True
            ):
                x += x0
                y += y0
                if prior != (x, y):
                    commands.append(f"{t / 1000:.3f} crop x {x},crop y {y};")
                    prior = x, y
                out.writerow(
                    [
                        frame[3]["file"],
                        t,
                        name,
                        round(centre[0] + x0, 2),
                        round(centre[1] + y0, 2),
                        x,
                        y,
                        WIDTH,
                        HEIGHT,
                    ]
                )
            script = dest / (name + ".cmds")
            script.write_text("\n".join(commands) + "\n", encoding="ascii")
            temp = dest / (name + ".tmp.mp4")
            try:
                run(
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    "flight.mp4",
                    "-map",
                    "0:v",
                    "-map",
                    "0:s",
                    "-vf",
                    f"sendcmd=f={script.name},crop={WIDTH}:{HEIGHT}:{x0}:{y0}",
                    "-fps_mode",
                    "vfr",
                    "-enc_time_base",
                    "1:1000",
                    "-video_track_timescale",
                    "1000",
                    "-c:v",
                    "libx264",
                    "-threads",
                    "4",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "16",
                    "-bf",
                    "0",
                    "-c:s",
                    "copy",
                    "-movflags",
                    "+faststart",
                    temp.name,
                )
                decoded = run(
                    "-xerror",
                    "-i",
                    temp.name,
                    "-map",
                    "0:v",
                    "-vf",
                    "settb=1/1000,showinfo",
                    "-f",
                    "null",
                    "-",
                )
                actual = [
                    int(v)
                    for v in re.findall(
                        r"showinfo.*?\bn:\s*\d+\s+pts:\s*(\d+)", decoded
                    )
                ]
                if actual != clock:
                    raise ValueError("Tracking camera changed frame timestamps")
                temp.replace(dest / (name + ".mp4"))
            finally:
                script.unlink(missing_ok=True)


def review(dest):
    """Embed the recorded traces for a local, offline player."""

    signals = {}
    with (dest / "wrist-imu.csv").open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            key = (r["sim_ms"], r["pilot"], r["wrist"])
            signals[key] = (
                round(
                    math.hypot(*(float(r[f"gyro_{axis}_radps"]) for axis in "xyz")), 4
                )
                if r["valid"] == "1"
                else None
            )
    samples = {}
    with (dest / "gaze.csv").open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            t = r["sim_ms"]
            sample = samples.setdefault(
                t, [int(r["elapsed_ms"]), int(r["event_ms"]), None, None]
            )
            label = (
                "Blink" if r["phase"] == "blink" else r["target"] + " · " + r["phase"]
            )
            state = r["state"] if float(r["startle"]) < 0.1 else "startle response"
            sample[2 if r["pilot"] == "captain" else 3] = [
                label,
                state,
                *(signals[t, r["pilot"], s] for s in ("left", "right")),
            ]
    events = json.loads((dest / "pilot-events.json").read_bytes())
    data = json.dumps(
        {"samples": list(samples.values()), "events": events},
        allow_nan=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    html = (WEB / "crew-review.html").read_text(encoding="utf8")
    (dest / "crew-review.html").write_text(
        html.replace("__TELEMETRY__", data), encoding="utf8"
    )
