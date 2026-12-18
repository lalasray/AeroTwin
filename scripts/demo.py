"""Offline baseline acceptance sequence. Uses only local inputs."""

import argparse
import json
from pathlib import Path

from aerotwin.batch import batch, replay
from aerotwin.config import load
from aerotwin.orchestrator import run, save, verify
from aerotwin.recording import AIR
from aerotwin.research import evaluate
from aerotwin.scenarios import generate


def demo(out):
    out.mkdir(parents=True)
    report = {}
    for name in ("smoke", "normal", "abnormal", "multimodal", "camera"):
        job = load("configs/" + name + ".yaml")
        run(job, out / name)
        info = verify(out / name)
        report[name] = dict(id=job.run_id, fidelity=info["fidelity"])
        if name != "smoke":
            report[name].update(replay(out / name))
    from aerotwin.camera import filename

    for seq, expected in ((8, True), (9, False), (14, True)):
        same = (out / "camera" / filename(seq)).read_bytes() == (
            out / "multimodal" / filename(seq)
        ).read_bytes()
        if same != expected:
            raise ValueError("unexpected panel response")
    job = load("configs/normal.yaml")
    job.suite.mounts[0].quat_wxyz = [0.0, 1.0, 0.0, 0.0]
    job.suite.sensors[0].params.noise_std = 0.05
    run(job, out / "remount")
    from aerotwin.recording import stream

    def sig(name, key):
        return [r[key] for r in stream(out / name, AIR)]

    if sig("normal", "altitude_m") != sig("remount", "altitude_m"):
        raise ValueError("mount affected aircraft")
    report["remount"] = {
        name: next(stream(out / name, "observations/sensors/imu_panel.parquet"))[
            "accel_z_mps2"
        ]
        for name in ["normal", "remount"]
    }
    base = load("configs/batch.yaml")
    run(generate(base, 1, "public")[0], out / "taxonomy")
    report["taxonomy"] = replay(out / "taxonomy")
    result = batch(base, out / "batch", 12, 2)
    if any(s["state"] != "completed" for s in result["runs"].values()):
        raise RuntimeError("see batch.json")
    report["benchmark"] = evaluate(out / "batch", out / "batch/benchmark")
    from aerotwin.learned import propose

    cases, model = propose(base, 6, out / "batch")
    save(out / "trained_model.json", model)
    learned = batch(base, out / "learned", 6, 2, cases=cases)
    if any(s["state"] != "completed" for s in learned["runs"].values()):
        raise RuntimeError("learned batch failed")
    report["learned"] = [
        dict(replay(out / "learned" / case.run_id), family=case.events[0].family)
        for case in cases
    ]
    save(out / "report.json", report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("outputs/demo"))
    demo(p.parse_args().out)
