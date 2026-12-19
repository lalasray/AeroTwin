"""Open the investigation library or record a fresh fictional event."""

import argparse
import os
from datetime import UTC, datetime

from aerotwin.capture.incident import run, scenery_argument
from aerotwin.paths import RUNS
from aerotwin.review import load, report


def completed_flights():
    return [
        p.parent
        for p in RUNS.glob("*/summary.json")
        if not p.parent.is_symlink() and "gear_retracted_ms" in load(p)
    ]


def launch(simulate=False, *, online=True):
    if simulate:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        dest = RUNS / ("A320-" + stamp)
        print(
            "Starting the automatic A320 departure with four views. Allow about a minute for loading and setup. Keep the cockpit view unchanged until FlightGear closes.",
            flush=True,
        )
        run(dest, online=online)
    else:
        completed = completed_flights()
        dest = max(
            completed,
            key=lambda path: (path / "samples.jsonl").stat().st_mtime_ns,
            default=None,
        )
    return report(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulate", action="store_true")
    parser.add_argument("--no-open", action="store_true")
    scenery_argument(parser)
    args = parser.parse_args()
    page = launch(args.simulate, online=args.scenery)
    print(page)
    if not args.no_open:
        os.startfile(page)
