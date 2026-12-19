"""Encode original four-camera captures on their measured, irregular timeline."""

import json
import re
import subprocess
from itertools import pairwise
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe

from aerotwin.capture.incident import save, sha


def encode(dest, points, duration):
    if not points or points[0][0] != 0 or points[-1][0] > duration:
        raise ValueError("Invalid movie endpoints")
    entries = ["ffconcat version 1.0"]
    for (start, name), (end, _) in pairwise(points + [(duration, None)]):
        if not re.fullmatch(r"(?:startup-)?\d+\.jpg", name) or end < start:
            raise ValueError("Invalid frame entry")
        entries.extend(
            [
                f"file '{name}'",
                "option framerate 1000",
                f"duration {(end - start) / 1000:.3f}",
            ]
        )
    # The final hold ends at the last bracket. No generated motion.
    ticks = [t for t, _ in points]
    if ticks[-1] < duration:
        entries.extend([f"file '{points[-1][1]}'", "option framerate 1000"])
        ticks.append(duration)
    manifest = dest / "frames.ffconcat"
    manifest.write_text("\n".join(entries) + "\n", encoding="ascii")
    ffmpeg = get_ffmpeg_exe()
    out = dest / "flight.mp4"
    cache = dest / "movie.json"
    inputs = {
        p.name: sha(p)
        for p in [
            manifest,
            dest / "timeline.srt",
            dest / "startup.jsonl",
            dest / "frames.jsonl",
        ]
    }
    if out.is_file() and cache.is_file():
        old = json.loads(cache.read_text())
        if old["inputs"] == inputs and old["video_sha256"] == sha(out):
            return

    def run(*args):
        return subprocess.run(
            [ffmpeg, "-nostdin", "-hide_banner", *args],
            check=True,
            cwd=dest,
            capture_output=True,
            text=True,
            encoding="utf8",
            errors="replace",
        )

    try:
        run(
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            manifest.name,
            "-i",
            "timeline.srt",
            "-map",
            "0:v",
            "-map",
            "1:s",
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
            "-bf",
            "0",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-c:s",
            "mov_text",
            "-metadata:s:s:0",
            "language=eng",
            "-disposition:s:0",
            "default",
            "-movflags",
            "+faststart",
            "flight.tmp.mp4",
        )
        decoded = run(
            "-xerror",
            "-i",
            "flight.tmp.mp4",
            "-map",
            "0:v",
            "-vf",
            "settb=1/1000,showinfo",
            "-f",
            "null",
            "-",
        ).stderr
        actual = [
            int(v) for v in re.findall(r"showinfo.*?\bn:\s*\d+\s+pts:\s*(\d+)", decoded)
        ]
        if ticks != actual or "mov_text" not in decoded:
            raise ValueError(
                f"Incorrect video timestamps or captions ({len(ticks)} expected, {len(actual)} decoded)"
            )
        (dest / "flight.tmp.mp4").replace(out)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(exc.stderr[-1200:]) from exc
    save(
        cache,
        {
            "inputs": inputs,
            "video_sha256": sha(out),
            "timestamps_ms": ticks,
            "ffmpeg_sha256": sha(Path(ffmpeg)),
            "codec": "CPU libx264, mov_text, variable frame rate",
        },
    )
