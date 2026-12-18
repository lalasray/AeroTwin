import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .agents import LOG, TASKS, Inbox, Task, execute
from .config import Config
from .orchestrator import read, run, save, simulate, verify
from .recording import AIR, PANEL, device_path, require, stream
from .scenarios import generate


def checkpoint(path, data):
    temp = path.with_suffix(".tmp")
    save(temp, data)
    temp.replace(path)


def worker(path, c):
    run(c, path)


def dispatch(out, c):
    # One fresh interpreter per simulation, with no shell or shared FDM objects.
    target = out / c.run_id
    config = out / "plans" / (c.run_id + ".json")
    log = out / "logs" / (c.run_id + ".log")
    try:
        with log.open("w") as f:
            result = subprocess.run(
                [sys.executable, "-m", "aerotwin.batch", str(config), str(target)],
                stdout=f,
                stderr=subprocess.STDOUT,
                timeout=90
                + c.simulation.duration_s
                * (c.agent.timeout_s + 1 if c.agent.kind == "local-llm" else 1),
                env=os.environ | {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"},
            )
        if result.returncode:
            raise RuntimeError(f"worker exit {result.returncode}, see {log.name}")
        m = read(target / "manifest.json")
        return dict(
            state="completed",
            bytes=sum(d["bytes"] for d in m["files"].values()),
            outcome=m["outcome"],
        )
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as ex:
        return dict(state="failed", error=str(ex))


def batch(c, out, count, workers, quota_mb=4096, generator="statistical", cases=None):
    if not 1 <= workers <= 4 or not 1 <= count <= 1000 or quota_mb <= 0:
        raise ValueError("batch bounds")
    cases = cases or generate(c, count, generator)
    if len(cases) != count or len({a.run_id for a in cases}) != count:
        raise ValueError("duplicate or missing plans")
    out.mkdir(parents=True)
    (out / "plans").mkdir()
    (out / "logs").mkdir()
    status = {x.run_id: dict(state="pending") for x in cases}
    report = dict(version=1, requested=count, runs=status)
    available = min(quota_mb * 10**6, shutil.disk_usage(out).free - 100_000_000)
    jobs = []
    for x in cases:
        save(out / "plans" / (x.run_id + ".json"), x.model_dump())
        bound = 2_000_000 + x.simulation.duration_s * (
            250000
            + 50000 * len(x.suite.sensors)
            + (1000000 * x.camera.sample_hz if x.camera else 0)
        )
        if available < bound:
            status[x.run_id] = dict(state="failed", error="quota preflight")
        else:
            jobs.append(x)
            available -= bound
    progress = out / "batch.json"
    checkpoint(progress, report)
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(dispatch, out, x): x.run_id for x in jobs}
            for job in as_completed(futures):
                status[futures[job]] = job.result()
                checkpoint(progress, report)
    finally:
        for key, r in status.items():
            if r["state"] == "pending":
                status[key] = dict(state="interrupted")
        checkpoint(progress, report)
    return report


def replay(path):
    verify(path)
    c = Config.model_validate(read(path / "resolved_config.json"))
    require(c.backend.kind == "jsbsim", "replay requires aircraft run")
    # Bounded to the config maximum. Rebuild delivery FIFOs without reading ideal sensor values.
    inbox = Inbox()
    for spec in c.suite.sensors:
        for row in stream(path, device_path(spec)):
            inbox.queue(row)
    previous = "none"
    logs = iter(
        json.loads(line)
        for line in (path / LOG).read_text(encoding="utf8").splitlines()
    )
    tasks = stream(path, TASKS)
    pending = None
    actions = 0
    for panel, truth, state in zip(
        stream(path, PANEL), stream(path, AIR), simulate(c), strict=True
    ):
        require(truth == vars(state), "numerical replay divergence")
        t = panel["t_ns"]
        if pending:
            task = execute(pending, inbox.snapshot(panel, previous), t)
            require(task == next(tasks), "execution divergence")
            actions += 1
            previous = pending
            pending = None
        if t % 10**9 == 0 and t < c.simulation.duration_s * 10**9:
            line = next(logs)
            require(
                line["observation"] == inbox.snapshot(panel, previous),
                "observation divergence",
            )
            pending = Task.model_validate(line["accepted"]).action
    return dict(run_id=c.run_id, actions=actions, exact_physics=True, inference_calls=0)


if __name__ == "__main__":
    worker(Path(sys.argv[2]), Config.model_validate(read(Path(sys.argv[1]))))
