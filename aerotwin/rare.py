"""Generate or inspect a local rare-event batch and optionally render flights."""

import argparse
import csv
import hashlib
import io
import json
import os
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from aerotwin import lab
from aerotwin.capture import display_batch, render_queue
from aerotwin.capture.incident import scenery_argument, sha
from aerotwin.paths import RUNS, WEB
from aerotwin.review import load
from aerotwin.scenarios import evidence, generator


def traces(folder, plans):
    meta = load(folder / "simulation.json")
    for name, field in [
        ("batch.json", "batch"),
        ("observations.zip", "archive"),
        ("labels.json", "labels"),
    ]:
        if sha(folder / name) != meta[field + "_sha256"]:
            raise ValueError("Changed simulation files")
    quality = load(folder / "labels.json")
    times = []
    signals = []
    with zipfile.ZipFile(folder / "observations.zip") as archive:
        for q, p in zip(quality, plans, strict=True):
            data = archive.read(q["member"])
            if hashlib.sha256(data).hexdigest() != q["sha256"] or p["id"] != q["plan"]:
                raise ValueError("Mismatched display series")
            series = []
            for i, row in enumerate(csv.DictReader(io.StringIO(data.decode()))):
                if not signals:
                    times.append(int(row["t_ms"]))
                if int(row["t_ms"]) != times[i]:
                    raise ValueError("Sample time mismatch")
                series.extend(
                    round(float(x) * 100) if x else None
                    for x in (row["left_mps"], row["right_mps"])
                )
            if len(series) != 2 * meta["samples_each"]:
                raise ValueError("Short signal")
            signals.append(series)
    return {
        "quality": quality,
        "times": times,
        "signals": signals,
        "source": meta["reference"],
    }


def dashboard(folder):
    plans = generator.load(folder)
    context = {
        "reports": evidence.read_index(),
        "coverage": load(evidence.INDEX / "coverage.json"),
        "plans": plans,
        "decisions": load(folder / "decisions.json"),
        "videos": {},
    }
    if (folder / "simulation.json").exists():
        context.update(traces(folder, plans))
    for marker in (folder / "renders").glob("*.json"):
        entry = load(marker)
        dest = RUNS / entry["folder"]
        if (
            dest.parent.resolve() != RUNS.resolve()
            or sha(dest / "scenario.json") != entry["plan_sha256"]
            or entry["batch_sha256"] != sha(folder / "batch.json")
        ):
            raise ValueError("Unexpected recording")
        if (
            load(dest / "scenario.json")["id"] != marker.stem
            or sha(dest / "flight.mp4") != load(dest / "movie.json")["video_sha256"]
        ):
            raise ValueError("Movie verification failed")
        context["videos"][marker.stem] = os.path.relpath(
            dest / "Incidents.html", folder
        ).replace("\\", "/")
    page = folder / "Rare.html"
    template = (WEB / "rare.html.in").read_text(encoding="utf8")
    page.write_text(
        template.replace(
            "/*DATA*/",
            json.dumps(context, separators=(",", ":"), allow_nan=False).replace(
                "<", "\\u003c"
            ),
        ),
        encoding="utf8",
    )
    return page


def latest():
    return max(
        (p.parent for p in RUNS.glob("*/batch.json")),
        key=lambda d: (d / "batch.json").stat().st_mtime_ns,
        default=None,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new", action="store_true", help="Generate a fresh batch")
    parser.add_argument(
        "--batch", type=Path, help="Specific existing or new batch folder"
    )
    parser.add_argument("--mode", choices=["all", *generator.RULES], default="all")
    parser.add_argument("--count", type=int, default=2000)
    parser.add_argument(
        "--seed", type=int, help="Reproduce a batch with this integer seed"
    )
    parser.add_argument(
        "--reference",
        type=Path,
        help="Verified recording to use for fast display simulation",
    )
    parser.add_argument(
        "--render", type=int, default=0, help="Number of additional full split flights"
    )
    parser.add_argument(
        "--number",
        type=int,
        help="One-based plan number from the unfiltered batch for --render 1",
    )
    parser.add_argument("--no-open", action="store_true")
    scenery_argument(parser)
    args = parser.parse_args()
    folder = args.batch or (None if args.new else latest())
    if args.number is not None and args.render != 1:
        parser.error("Use --number with --render 1")
    if args.render < 0:
        parser.error("Render limit must be nonnegative")
    if args.reference and folder and (folder / "simulation.json").exists():
        parser.error(
            "This batch already has observations. Use --new to select another reference."
        )
    if args.new or folder is None:
        folder = folder or RUNS / (
            "rare-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        )
        seed = args.seed if args.seed is not None else time.time_ns()
        print(generator.batch(folder, args.count, seed, args.mode), flush=True)
        if not args.reference and not args.render:
            args.reference = max(
                lab.completed_flights(),
                key=lambda d: (d / "samples.jsonl").stat().st_mtime_ns,
                default=None,
            )
    if args.render:
        pages = render_queue.render(
            folder, args.render, args.number, online=args.scenery
        )
        if pages and not args.reference and not (folder / "simulation.json").exists():
            args.reference = pages[0].parent
    if args.reference:
        print(display_batch.simulate(folder, args.reference), flush=True)
    page = dashboard(folder)
    print(page)
    if not args.no_open:
        os.startfile(page)


if __name__ == "__main__":
    main()
