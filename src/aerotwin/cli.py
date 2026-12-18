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
    args = parser.parse_args()
    try:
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
