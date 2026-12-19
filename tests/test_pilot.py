"""The simulated inputs below exercise the controller only. Never used by capture."""

import csv
import json
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np
import pytest

from aerotwin.capture import studio_capture as capture
from aerotwin.crew import pilot
from aerotwin.paths import ROOT

PLAN = capture.load(ROOT / "docs/examples/at-4cde0290ba04d5948dcf.json")


def test_limits_and_no_event_schedule(tmp_path):
    assert pilot.supported(PLAN)
    for field, value in (("aircraft", "777-300ER"), ("phase", "cruise")):
        invalid = PLAN | {"settings": PLAN["settings"] | {field: value}}
        assert not pilot.supported(invalid)
        with pytest.raises(ValueError, match="monitoring pilot"):
            capture.run(invalid, tmp_path, with_pilot=True)
    assert not pilot.supported(PLAN | {"adapter": None})
    brain = pilot.code(PLAN)
    assert brain == pilot.code({"seed": PLAN["seed"]})
    assert not any(key in brain for key in ("epoch", "cue-", "-raw", "@PMSEED@"))
    assert brain != pilot.code({"seed": PLAN["seed"] + 1})


def test_rig():
    rig = ET.fromstring(pilot.model())
    for name in (
        "Head",
        "Torso",
        "Larm",
        "Lforearm",
        "Lhand",
        "Rarm",
        "Rforearm",
        "Rhand",
    ):
        transforms = [
            a.findtext("property").rsplit("-", 1)[1]
            for a in rig.findall("animation")
            if "PM" + name in [n.text for n in a.findall("object-name")]
        ]
        assert transforms == [
            "z",
            "y",
            "x",
            "roll" if name == "Torso" else "yaw",
            "pitch",
        ]
    joints = np.array([[1.0, 0.0, 3.0], [0.0, 0.0, 2.0]])
    np.testing.assert_allclose(
        pilot.segment(joints, *joints, 0.3), [[0, 0, 0], [-0.3, 0, 0]], atol=1e-9
    )


def test_local_asset_install_and_reset(tmp_path):
    if not all((pilot.fg.BASE / f).is_file() for f in pilot.PINS):
        pytest.skip("Local FlightGear assets required")
    (tmp_path / "Models").mkdir()
    pilot.install(tmp_path, True)
    assert (
        ET.parse(tmp_path / pilot.INTERIOR).findtext("model[last()]/name")
        == "FlyingPilot"
    )
    assert (tmp_path / "Models/AeroTwin/crew.ac").read_text().count("OBJECT poly") == 18
    pilot.install(tmp_path, False)
    assert (tmp_path / pilot.INTERIOR).read_bytes() == (
        pilot.fg.BASE / "Aircraft/A320-family" / pilot.INTERIOR
    ).read_bytes()


def test_observations_and_export(tmp_path):
    r = {
        "now": 100,
        "pm-state": 0,
        "pm-target": 2,
        "pm-settled": 1,
        "pm-evidence": 0,
        "pm-task": 0,
        "pm-gear-action": 0,
        "pm-gear-request": 0,
        "pm-chrono-press": 0,
        "left-ms": 95,
        "right-ms": 95,
        "left-shown": 140,
        "right-shown": 150,
        "left-valid": 1,
        "right-valid": 1,
    }
    for side in "lr":
        for part, x in zip("ufh", (0, 0.323, 0.588), strict=True):
            for axis in "xyz":
                r[f"pm-{side}{part}-{axis}"] = x if axis == "x" else 0
    with pytest.raises(ValueError, match="arm length"):
        pilot.check_pose(r | {"pm-lh-y": 0.2})
    reading = r | {"now": 125, "pm-evidence": 1, "pm-state": 1}
    assert pilot.observations(reading)["evidence"] == "speed disagreement"
    for bad in (
        {"pm-settled": 0},
        {"pm-target": 0},
        {"left-shown": 149},
        {"now": 500},
        {"left-ms": -70},
        {"pm-evidence": 2},
    ):
        with pytest.raises(ValueError):
            pilot.observations(reading | bad)
    blank = reading | {"pm-evidence": 2, "right-valid": 0}
    assert pilot.observations(blank)["right_kt"] is None

    def export(second):
        return pilot.export(tmp_path, [(1, r), (2, second)], {"epoch": 110}, 95, 130)

    with pytest.raises(ValueError, match="reach"):
        export(r | {"now": 125, "pm-chrono-press": 1, "pm-chrono-reach": 0.6})
    assert export(reading)["cross_checks"] == 1
    with (tmp_path / "pilot.csv").open() as fp:
        assert [int(x["event_ms"]) for x in csv.DictReader(fp)] == [-10, 15]
    assert (
        json.loads((tmp_path / "pilot-events.json").read_bytes())[0]["elapsed_ms"] == 30
    )


# Standalone Nasal lacks FlightGear's property tree and math extensions.
HARNESS = """
math.mod=math.fmod;
math.max=func(a,b){return a>b?a:b;};
math.min=func(a,b){return a<b?a:b;};
math.abs=func(a){return a<0?-a:a;};
var base="/sim/aerotwin/";
var props={"/position/altitude-agl-ft":500,"/velocities/groundspeed-kt":145,
 "/velocities/vertical-speed-fps":12,"/controls/gear/gear-down":1,
 "/instrumentation/efis[1]/inputs/CHRONO":0,"/controls/engines/engine/throttle":1};
var getprop=func(path){return props[path];};
var setprop=func(path,v){props[path]=v;};
var at=func(k,v){props[base~k]=v;};
var controls={gearDown:func(v){setprop("/controls/gear/gear-down",0);}};
"""


def test_nasal_behavior(tmp_path):
    exe = shutil.which("nasal") or pilot.fg.BASE / "gpu/nasal.exe"
    if not Path(exe).exists():
        pytest.skip("Standalone FlightGear Nasal interpreter required")
    check = """
var run=func(start,end,diff,valid,lag) {
    for(var t=start;t<end;t+=25){
        at("left-ms",t-lag);at("right-ms",t-lag);
        at("right-valid",valid);at("left-valid",1);
        at("left-shown",150);at("right-shown",150+diff);
        crewStep(t);
        pmMode=getprop(base~"pm-state");
        if(pmMode!=last){print(pmMode);last=pmMode;}
    }
};
var pmMode=0; var last=0;
run(0,10000,0,1,0);
run(10000,20000,19,1,700);
if(pmMode!=0 or getprop(base~"pf-state")!=0)die("false alarm");
run(20000,30000,15,1,0);
if(pmMode!=2 or getprop(base~"pf-state")!=2)die("missed persistent disagreement");
run(30000,37000,0,1,0);
if(pmMode!=3)die("relaxed too soon after a confirmed fault");
run(37000,45000,0,1,0);
if(pmMode!=0)die("failed to recover");
run(45000,55000,0,0,0);
if(pmMode!=2)die("missed blank display");
at("pm-request-gear",1);
setprop("/velocities/vertical-speed-fps",-2);
run(55000,57000,0,0,0);
if(getprop(base~"pm-gear-action"))die("acted while descending");
setprop("/velocities/vertical-speed-fps",15);
run(57000,58000,0,0,0);
if(getprop(base~"pm-gear-action"))die("acted before contact");
run(58000,60000,0,0,0);
if(!getprop(base~"pm-gear-action") or getprop("/controls/gear/gear-down"))die("missed gear action");
print("OK");
"""
    script = tmp_path / "controller.nas"
    script.write_text(HARNESS + pilot.code(PLAN) + check, encoding="ascii")
    result = subprocess.run(
        [exe, script], capture_output=True, text=True, timeout=15, check=False
    )
    assert result.returncode == 0 and result.stdout.strip() == "123012OK", (
        result.stderr + result.stdout
    )
