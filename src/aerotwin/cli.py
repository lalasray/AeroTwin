import argparse
import json
import os
import platform
import shutil
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path


def doctor():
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
        "flightgear": shutil.which("fgfs"),
        "inference": shutil.which("llama-server"),
        "graphics": "unverified",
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
        choices=["statistical", "public", "local-llm"],
        default="statistical",
    )
    gen.add_argument("--count", type=int, default=20)
    gen.add_argument("--snapshot")
    args = parser.parse_args()
    try:
        from .sources import catalog, ingest

        if args.command == "scenarios":
            from .scenarios import export, generate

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
    except (ValueError, OSError, RuntimeError, KeyError) as e:
        parser.error(str(e))
    if args.command == "doctor":
        print(json.dumps(doctor(), indent=2))
