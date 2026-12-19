"""Opt-in FlightGear runs. Revalidate each parameter set before launch."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from aerotwin import review
from aerotwin.capture import incident
from aerotwin.paths import RUNS
from aerotwin.scenarios import generator


def publish_capture(dest, folder, plan):
    if review.load(folder / "scenario.json") != plan or plan not in generator.load(
        dest
    ):
        raise ValueError("Unexpected capture plan")
    page = review.report(folder)
    incident.save(
        dest / "renders" / (plan["id"] + ".json"),
        {
            "folder": folder.name,
            "batch_sha256": incident.sha(dest / "batch.json"),
            "plan_sha256": incident.sha(folder / "scenario.json"),
        },
    )
    return page


def render(dest, limit, number=None, *, online=True):
    if limit < 1:
        raise ValueError("Choose a positive flight limit")
    plans = generator.load(dest)
    if number is not None:
        if not 1 <= number <= len(plans) or limit != 1:
            raise ValueError("Select one existing plan by its one-based number")
        plans = [plans[number - 1]]
    eligible = [p for p in plans if p["mode"] == "split"]
    if not eligible:
        raise ValueError("Only split profiles support four-camera recording")
    queue = dest / "renders"
    queue.mkdir(exist_ok=True)
    completed = []
    for plan in eligible:
        marker = queue / (plan["id"] + ".json")
        if marker.exists():
            folder = RUNS / json.loads(marker.read_bytes())["folder"]
            if (
                folder.parent.resolve() != RUNS.resolve()
                or not (folder / "flight.mp4").is_file()
                or review.verify(folder)["plan"] != plan
            ):
                raise ValueError("Previous run needs inspection")
            continue
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        folder = RUNS / f"A320-{stamp}"
        print("Recording", plan["id"], folder, flush=True)
        incident.run(folder, plan, online=online)
        page = publish_capture(dest, folder, plan)
        print(page, flush=True)
        completed.append(page)
        if len(completed) == limit:
            break
    return completed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--number", type=int)
    incident.scenery_argument(parser)
    args = parser.parse_args()
    render(args.batch, args.limit, args.number, online=args.scenery)
