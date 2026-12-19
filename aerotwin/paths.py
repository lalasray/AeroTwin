"""Resolve bundled resources and local data independently of the working directory."""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent
CATALOG_DIR = ROOT / "catalog"
RUNS = ROOT / "runs"
CONFIG_DIR = PACKAGE / "config"
FLIGHTGEAR = PACKAGE / "flightgear"
WEB = PACKAGE / "web"
