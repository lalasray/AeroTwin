"""Acceptance requires real JSON responses on both interfaces. Never count a fallback."""

import argparse
import json
from pathlib import Path

from aerotwin.agents import LOG, MODEL
from aerotwin.batch import replay
from aerotwin.config import load
from aerotwin.orchestrator import run, save
from aerotwin.scenarios import export, generate


def qualify(path):
    path.mkdir(parents=True)
    c = load("configs/batch.yaml")
    c.agent.timeout_s = 90
    proposals = generate(c, 1, "local-llm")
    export(proposals, path / "plans")
    run(proposals[0], path / "proposed")
    run(load("configs/agent.yaml"), path / "pilot")
    logs = [
        json.loads(line) for line in (path / "pilot" / LOG).read_text().splitlines()
    ]
    if not logs or any(
        r["fallback"] or r["model"] != MODEL or not r["requested"] for r in logs
    ):
        raise RuntimeError(
            "model qualification failed, see pilot/agents/decisions.jsonl"
        )
    result = dict(
        model=MODEL,
        scenario=proposals[0].scenario.model_dump(),
        accepted=len(logs),
        actions=[r["accepted"] for r in logs],
        times=[r["wall_s"] for r in logs],
        pilot=replay(path / "pilot"),
        proposal=replay(path / "proposed"),
    )
    save(path / "qualification.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    qualify(p.parse_args().out)
