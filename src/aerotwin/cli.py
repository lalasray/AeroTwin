import argparse
import json
import os
import platform
import shutil
import subprocess
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import yaml


def doctor():
    import hashlib

    from .aircraft import MODEL, ROOT

    def status(p, checksum):
        if not p.is_file():
            return "absent"
        with p.open("rb") as f:
            return (
                "verified"
                if hashlib.file_digest(f, "sha256").hexdigest() == checksum
                else "mismatch"
            )

    def installed(rel, name):
        p = ROOT / rel
        return rel if p.is_file() else shutil.which(name)

    packages = {}
    for name in (
        "aerotwin",
        "numpy",
        "pydantic",
        "pyyaml",
        "jsbsim",
        "pyarrow",
        "pillow",
    ):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    return {
        "python": platform.python_version(),
        "system": platform.platform(),
        "packages": packages,
        "free_bytes": shutil.disk_usage(".").free,
        "writable": os.access(".", os.W_OK),
        "flightgear": installed("assets/flightgear/app/bin/fgfs.exe", "fgfs"),
        "aircraft": status(
            MODEL, json.loads((ROOT / "assets/manifest.json").read_text())[0]["sha256"]
        ),
        "olmo": status(
            ROOT / "models/olmo.gguf",
            json.loads((ROOT / "models/manifest.json").read_text())[0]["sha256"],
        ),
        "inference": installed(
            "outputs/llama/llama-completion.exe", "llama-completion"
        ),
        "graphics": "AT1 CPU panel, FlightGear unverified",
        "lock": Path("requirements.lock").is_file(),
    }


def main():
    parser = argparse.ArgumentParser(prog="aerotwin")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor")
    from .config import load
    from .orchestrator import run, verify

    commands.add_parser("validate-config").add_argument("path", type=Path)
    commands.add_parser("verify-run").add_argument("path", type=Path)
    job = commands.add_parser("run")
    job.add_argument("--config", required=True, type=Path)
    job.add_argument("--out", required=True, type=Path)
    data = (
        commands.add_parser("data").add_subparsers(required=True).add_parser("import")
    )
    data.add_argument("--input", type=Path, required=True)
    data.add_argument("--source", choices=["ntsb", "asrs"], required=True)
    data.add_argument(
        "--approved",
        action="store_true",
        help="attest export terms and mapping reviewed for local use",
    )
    cat = (
        commands.add_parser("catalog").add_subparsers(required=True).add_parser("build")
    )
    cat.add_argument("--sources", type=Path, default=Path("data/normalized"))
    cat.add_argument("--out", type=Path, default=Path("data/catalog"))
    gen = (
        commands.add_parser("scenarios")
        .add_subparsers(required=True)
        .add_parser("generate")
    )
    gen.add_argument("--config", type=Path, required=True)
    gen.add_argument("--out", type=Path, default=Path("outputs/scenarios"))
    gen.add_argument(
        "--generator",
        choices=["statistical", "public", "local-llm", "learned"],
        default="statistical",
    )
    gen.add_argument("--training", type=Path)
    gen.add_argument("--count", type=int, default=20)
    gen.add_argument("--snapshot")
    jobs = commands.add_parser("batch")
    jobs.add_argument("--config", type=Path, required=True)
    jobs.add_argument("--out", type=Path, default=Path("outputs/batch"))
    jobs.add_argument("--runs", type=int, default=12)
    jobs.add_argument("--workers", type=int, default=2)
    jobs.add_argument("--training", type=Path)
    jobs.add_argument("--quota-mb", type=int, default=4096)
    jobs.add_argument(
        "--generator",
        choices=["statistical", "public", "local-llm", "learned"],
        default="statistical",
    )
    commands.add_parser("replay").add_argument("path", type=Path)
    dash = commands.add_parser("dashboard")
    dash.add_argument("--dataset", type=Path, required=True)
    dash.add_argument("--port", type=int, default=8741)
    bench = commands.add_parser("evaluate")
    bench.add_argument("--dataset", type=Path, required=True)
    bench.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        from .sources import catalog, ingest

        if args.command == "evaluate":
            from .research import evaluate

            print(json.dumps(evaluate(args.dataset, args.out)))
        if args.command == "dashboard":
            from .dashboard import serve

            serve(args.dataset, args.port)
        if args.command == "batch":
            from .batch import batch

            model = cases = None
            template = load(args.config)
            if args.generator == "learned":
                from .learned import propose
                from .orchestrator import save

                if not args.training or not 1 <= args.runs <= 1000:
                    parser.error("learned requires --training and 1..1000 runs")
                cases, model = propose(template, args.runs, args.training)
            report = batch(
                template,
                args.out,
                args.runs,
                args.workers,
                args.quota_mb,
                args.generator,
                cases=cases,
            )
            if model:
                save(args.out / "trained_model.json", model)
            print(json.dumps(report))
            if any(r["state"] != "completed" for r in report["runs"].values()):
                raise SystemExit(1)
        if args.command == "replay":
            from .batch import replay

            print(json.dumps(replay(args.path)))
        if args.command == "scenarios":
            from .scenarios import export, generate

            if args.generator == "learned":
                from .learned import propose
                from .orchestrator import save

                if not args.training or args.snapshot or not 1 <= args.count <= 1000:
                    parser.error(
                        "learned requires --training, 1..1000 cases, no snapshot"
                    )
                cases, model = propose(load(args.config), args.count, args.training)
                print(json.dumps(export(cases, args.out)))
                save(args.out / "trained_model.json", model)
                return

            print(
                json.dumps(
                    export(
                        generate(
                            load(args.config), args.count, args.generator, args.snapshot
                        ),
                        args.out,
                    )
                )
            )
        if args.command == "data":
            print(json.dumps(ingest(args.source, args.input, args.approved)))
        if args.command == "catalog":
            print(json.dumps(catalog(args.sources, args.out)))
        if args.command == "validate-config":
            print(load(args.path).model_dump_json(indent=2))
        if args.command == "verify-run":
            print(json.dumps(verify(args.path)))
        if args.command == "run":
            print(json.dumps(run(load(args.config), args.out)))
    except (
        ValueError,
        TypeError,
        OSError,
        RuntimeError,
        KeyError,
        subprocess.SubprocessError,
        yaml.YAMLError,
    ) as e:
        parser.error(str(e))
    if args.command == "doctor":
        print(json.dumps(doctor(), indent=2))
