"""Opt-in FlightGear runs. Revalidate each parameter set before launch."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import generator
import incident
import review


def render(dest, limit):
    if limit < 1:
        raise ValueError("Choose a positive flight limit")
    plans = generator.load(dest)
    eligible = [p for p in plans if p["mode"] == "split"]
    if not eligible:
        raise ValueError("Only split profiles support four-camera recording")
    queue = dest / "renders"
    queue.mkdir(exist_ok=True)
    completed = []
    for plan in eligible:
        marker = queue / (plan["id"] + ".json")
        if marker.exists():
            folder = incident.ROOT / "runs" / json.loads(marker.read_bytes())["folder"]
            if (
                folder.parent.resolve() != (incident.ROOT / "runs").resolve()
                or not (folder / "flight.mp4").is_file()
                or review.verify(folder)["plan"] != plan
            ):
                raise ValueError("Previous run needs inspection")
            continue
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        folder = incident.ROOT / "runs" / f"A320-{stamp}"
        print("Recording", plan["id"], folder, flush=True)
        incident.run(folder, plan)
        page = review.report(folder)
        incident.save(
            marker,
            {
                "folder": folder.name,
                "batch_sha256": incident.sha(dest / "batch.json"),
                "plan_sha256": incident.sha(folder / "scenario.json"),
            },
        )
        print(page, flush=True)
        completed.append(page)
        if len(completed) == limit:
            break
    return completed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--limit", type=int, default=1)
    args = parser.parse_args()
    render(args.batch, args.limit)
