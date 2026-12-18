"""Open the investigation library or record a fresh fictional event."""

import argparse
import os
from datetime import UTC, datetime

from incident import ROOT, run
from review import report


def launch(simulate=False):
    runs = ROOT / "runs"
    if simulate:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        dest = runs / ("A320-" + stamp)
        print(
            "Starting the fictional ground test. Leave the cockpit view unchanged until the simulator closes.",
            flush=True,
        )
        run(dest)
    else:
        completed = [
            p.parent
            for p in runs.glob("*/summary.json")
            if p.parent.is_dir() and not p.parent.is_symlink()
        ]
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
    args = parser.parse_args()
    page = launch(args.simulate)
    print(page)
    if not args.no_open:
        os.startfile(page)
