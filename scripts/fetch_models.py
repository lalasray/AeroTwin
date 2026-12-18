"""Optional provisioning only. Fetch official revision URLs and verify before use."""

import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from urllib.request import urlopen


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(entry, apply):
    dest = Path(entry["local"])
    print(entry["origin"], "->", dest)
    if not apply:
        return
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True, parents=True)
        part = dest.with_suffix(".partial")
        with urlopen(entry["origin"], timeout=120) as response, part.open("wb") as f:
            shutil.copyfileobj(response, f, 1024 * 1024)
        if sha(part) != entry["sha256"]:
            raise ValueError("download mismatch")
        part.rename(dest)
    if sha(dest) != entry["sha256"]:
        raise ValueError("unexpected existing file")
    if dest.suffix == ".zip":
        root = dest.with_suffix("").resolve()
        root.mkdir(exist_ok=True)
        with zipfile.ZipFile(dest) as z:
            for item in z.infolist():
                if not (root / item.filename).resolve().is_relative_to(root):
                    raise ValueError("invalid archive path")
            z.extractall(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    for item in json.loads(Path("models/manifest.json").read_text()):
        fetch(item, args.apply)
