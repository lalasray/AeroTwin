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
    args = parser.parse_args()
    if args.command == "doctor":
        print(json.dumps(doctor(), indent=2))
