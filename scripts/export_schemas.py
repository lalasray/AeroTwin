"""Publish the machine-readable v1 contracts."""

import json
from pathlib import Path

from aerotwin.agents import Task
from aerotwin.config import Config, load
from aerotwin.recording import schemas
from aerotwin.scenarios import Proposal

root = Path("docs/schemas")
root.mkdir(exist_ok=True, parents=True)
for cls in [Config, Task, Proposal]:
    (root / (cls.__name__ + "-v1.json")).write_text(
        json.dumps(cls.model_json_schema(), indent=2) + "\n",
        encoding="utf8",
        newline="\n",
    )
sample = schemas(load("configs/camera.yaml"))
(root / "parquet-v1.json").write_text(
    json.dumps(
        {k: {f.name: str(f.type) for f in sch} for k, sch in sample.items()}, indent=2
    )
    + "\n",
    encoding="utf8",
    newline="\n",
)
