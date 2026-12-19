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
    encounter = capture.load(ROOT / "docs/examples/at-1aadc24f080d5634108b.json")
    assert pilot.supported(encounter)
    assert pilot.supported(PLAN | {"adapter": None})
    invalid = PLAN | {"settings": PLAN["settings"] | {"aircraft": "unsupported"}}
    assert not pilot.supported(invalid)
    with pytest.raises(ValueError, match="monitoring pilot"):
        capture.run(invalid, tmp_path, with_pilot=True)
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


def test_boeing_deck_install_and_restore(tmp_path):
    source = pilot.fg.BASE / "Aircraft/777" / pilot.BOEING_INTERIOR
    if (
        not source.is_file()
        or not (pilot.fg.BASE / pilot.SOURCE / "testpilot.ac").is_file()
    ):
        pytest.skip("FlightGear models not installed")
    (tmp_path / "Models").mkdir()
    pilot.install(tmp_path, True, boeing=True)
    dest = tmp_path / pilot.BOEING_INTERIOR
    doc = ET.parse(dest)
    for name, path in (("MonitoringPilot", "crew"), ("FlyingPilot", "captain")):
        entry = doc.find(f"model[name='{name}']")
        assert entry.findtext("path") == f"Aircraft/777/Models/AeroTwin/{path}.xml"
        assert entry.findtext("offsets/x-m") == "-1.3"
        assert (tmp_path / f"Models/AeroTwin/{path}.ac").is_file()
    pilot.install(tmp_path, False, boeing=True)
    assert dest.read_bytes() == source.read_bytes()


def test_nasal_traffic_watch(tmp_path):
    exe = shutil.which("nasal") or pilot.fg.BASE / "gpu/nasal.exe"
    if not Path(exe).exists():
        pytest.skip("Standalone FlightGear Nasal interpreter required")
    plan = capture.load(ROOT / "docs/examples/at-1aadc24f080d5634108b.json")
    script = tmp_path / "traffic.nas"
    script.write_text(
        HARNESS
        + pilot.code(plan, False)
        + """
setprop("/orientation/pitch-deg",0);
at("agent0-0",0);at("agent0-1",0);at("agent0-2",0);
at("agent0-3",80);at("agent0-4",0);
at("agent1-0",900);at("agent1-1",-900);at("agent1-2",0);
at("pm-request-gear",1);
at("conflict-actor",1);
at("agent0-detected",-1);
for(var t=0;t<1500;t+=25) crewStep(t);
if(getprop(base~"pf-traffic") or getprop(base~"pm-traffic"))die("premature");
at("agent0-detected",1500);
crewStep(1500);
if(getprop(base~"pm-traffic"))die("instant reaction");
for(var t=1525;t<=2800;t+=25) crewStep(t);
foreach(var seat; ["pf-","pm-"]){
    if(getprop(base~seat~"target")!=6 or getprop(base~seat~"head-yaw")<30)die("missed track");
}
if(getprop(base~"pm-gear-action") or getprop(base~"pm-chrono-press"))die("unexpected control");
at("agent1-0",-2000);
crewStep(2825);
if(getprop(base~"pf-traffic") or getprop(base~"pm-target")==6)die("tracked behind");
print("OK");
""",
        encoding="ascii",
    )
    result = subprocess.run(
        [exe, script], check=False, capture_output=True, text=True, timeout=15
    )
    assert result.returncode == 0 and result.stdout.strip() == "OK", (
        result.stderr + result.stdout
    )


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
