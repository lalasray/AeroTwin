from xml.etree.ElementTree import parse

import pytest

from aerotwin.config import load
from aerotwin.flightgear import PROTOCOL, check_pose, payload, pose
from aerotwin.orchestrator import simulate


def test_protocol():
    s = vars(next(simulate(load("configs/normal.yaml"))))
    props = pose(s)
    assert [n.text for n in parse(PROTOCOL).findall(".//node")] == [
        "/sim/aerotwin/seq"
    ] + ["/" + k for k in props]
    assert payload(1, s).startswith(b"1,")
    assert props["position/altitude-ft"] == pytest.approx(3000, abs=0.01)
    assert not any(check_pose(s, props).values())
    with pytest.raises(ValueError):
        check_pose(s, props | {"position/altitude-ft": 0})
