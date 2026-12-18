from pathlib import Path

from aerotwin.batch import replay
from aerotwin.orchestrator import verify


def test_recorded_sample():
    p = Path("examples/at1")
    m = verify(p)
    assert m["files"]["observations/cameras/frames.parquet"]["rows"] == 20
    assert replay(p)["actions"] == 3
