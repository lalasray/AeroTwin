"""Record tested installations, with the wheel RECORD linking to bundled notices."""

import hashlib
import json
from importlib.metadata import distributions
from pathlib import Path

fallback = {
    "colorama": "BSD-3-Clause",
    "editables": "MIT",
    "jsbsim": "LGPL-2.1 (COPYING)",
    "pathspec": "MPL-2.0",
    "trove-classifiers": "Apache-2.0",
}
rows = []
for dist in distributions():
    m = dist.metadata
    if m["Name"].lower() in {"aerotwin", "pip"}:
        continue
    name = m["Name"]
    files = [
        str(f)
        for f in dist.files
        if "license" in str(f).lower() or "copying" in str(f).lower()
    ]
    rows.append(
        {
            "name": name,
            "revision": dist.version,
            "origin": f"https://pypi.org/project/{name}/{dist.version}/",
            "publisher": m.get("Author")
            or m.get("Author-email")
            or name + " contributors",
            "license": (
                m.get("License-Expression")
                or m.get("License")
                or fallback.get(name, "see notices")
            ).splitlines()[0][:160],
            "notices": files,
            "record_sha256": hashlib.sha256(
                dist.read_text("RECORD").encode()
            ).hexdigest(),
            "checked": "2026-12-18",
            "scope": "local dependency",
            "redistributed": False,
        }
    )
Path("licenses/packages.json").write_text(
    json.dumps(sorted(rows, key=lambda r: r["name"]), indent=2) + "\n"
)
