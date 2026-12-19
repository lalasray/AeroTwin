"""Two-pilot crew for Studio's A320 and 777. Local asset adaptation only."""

import csv
import math
import re
import shutil
from pathlib import Path
from xml.etree import ElementTree as ET

import numpy as np

from aerotwin.capture import incident as fg
from aerotwin.crew import wearables
from aerotwin.paths import FLIGHTGEAR

BOEING_INTERIOR = Path("Models/flightdeck-300.xml")
BOEING_PIN = "e8e02087a45a8bed903777c6ff0e65589204abc64b264bc900c9c4e92fa4c4de"
INTERIOR = Path("Models/A320-interior.xml")
SOURCE = Path("fgdata_2024_1/Models/Aircraft")
PINS = {
    SOURCE
    / "testpilot.ac": "c473f39fe75a42d28a33b8a2a0429efdbddb68df64ffff77fcdc710f748b0820",
    SOURCE
    / "testpilot.png": "729c67bad2f986aa17bd990cc91c363e1455ff6509507101d144079a60795a5c",
    Path("Aircraft/A320-family")
    / INTERIOR: "7361d999e4a51d844436661c2b2bc2194c1c097fd7a3870f4fbfb3f636ca60c8",
}


def supported(plan):
    return plan["settings"]["aircraft"] in ("A320-200-CFM", "777-300ER")


def segment(points, start, end, length):
    """Map source joint axis to local -X. Keep the transverse dimensions."""
    axis = np.subtract(start, end)
    size = np.linalg.norm(axis)
    x = axis / size
    z = np.cross(x, [0, 1, 0])
    z /= np.linalg.norm(z)
    y = np.cross(z, x)
    return (points - start) @ np.array([x * length / size, y, z]).T


def adapt(name, points):
    # Coordinates in the FlightGear deck frame: aft, right, up (metres).
    if name in ("Head", "headset", "glasses"):
        return points - [0.061, 0, 0.676]
    if name == "Torso":
        return points - [0.005, 0, 0.156]
    if name == "Pelvis":
        return points + [0.285, 0.525, -0.095]
    sign = -1 if name.startswith("L") else 1
    shoulder = [0.06, sign * 0.174, 0.593]
    elbow = [0.002, sign * 0.183, 0.317]
    wrist = [-0.166, sign * 0.177, 0.211]
    if name.endswith("forearm"):
        return segment(points, elbow, wrist, 0.265)
    if name.endswith("arm"):
        return segment(points, shoulder, elbow, 0.323)
    if name.endswith("hand"):
        return segment(points, wrist, [-0.301, sign * 0.177, 0.17], 0.142)
    # Feet resting near the pedals, knees bent. No pedal actuation by the PM.
    hip = [0.285, 0.525 + sign * 0.084, 0.006]
    knee = [-0.111, 0.525 + sign * 0.116, 0.010]
    ankle = [-0.54, 0.525 + sign * 0.133, -0.30]
    if name.endswith("thigh"):
        return (
            segment(
                points, [0, sign * 0.077, 0.101], [-0.35, sign * 0.077, 0.075], 0.396
            )
            + hip
        )
    if name.endswith("calf"):
        local = segment(
            points, [-0.35, sign * 0.077, 0.075], [-0.704, sign * 0.064, -0.128], 0.529
        )
        return local @ np.array([[0.81, 0, 0.586], [0, 1, 0], [-0.586, 0, 0.81]]) + knee
    if name.endswith("foot"):
        return points - [-0.704, sign * 0.06, -0.128] + ankle
    raise ValueError("Unknown FlightGear body segment " + name)


def wristband(side):
    """Low-profile strap around the distal forearm, centred 30 mm above wrist."""
    n = 20
    verts = [
        (x, 0.043 * math.cos(a), 0.043 * math.sin(a))
        for x in (-0.248, -0.222)
        for a in (2 * math.pi * i / n for i in range(n))
    ]
    faces = [([i, (i + 1) % n, n + (i + 1) % n, n + i], 3) for i in range(n)]
    verts.extend(
        (x, y, z)
        for x in (-0.254, -0.216)
        for y in (-0.022, 0.022)
        for z in (0.036, 0.049)
    )
    faces.extend(
        ([2 * n + j for j in f], 4 if i == 0 else 3)
        for i, f in enumerate(
            (
                (1, 3, 7, 5),
                (0, 2, 3, 1),
                (4, 5, 7, 6),
                (0, 1, 5, 4),
                (2, 6, 7, 3),
                (0, 4, 6, 2),
            )
        )
    )
    lines = ["OBJECT poly", f'name "PM{side}band"', f"numvert {len(verts)}"]
    lines.extend(f"{x} {z} {-y}" for x, y, z in verts)
    lines.append(f"numsurf {len(faces)}")
    for face, mat in faces:
        lines.extend(("SURF 0x20", f"mat {mat}", "refs 4", *(f"{i} 0 0" for i in face)))
    return lines + ["kids 0"]


def mesh(raw, captain=False):
    # Flatten the source groups. Their child names duplicate the group names.
    if re.search(r"^(rot|loc) ", raw, re.MULTILINE):
        raise ValueError("Pilot mesh has unexpected local transforms")
    parts = re.findall(
        r'^OBJECT poly\nname "([^"]+)"\n(.*?^kids 0$)', raw, re.DOTALL | re.MULTILINE
    )
    if len(parts) != 17:
        raise ValueError("Unexpected FlightGear pilot mesh")
    if not captain:
        parts = [p for p in parts if p[0] != "glasses"]
    out = [
        raw.split("OBJECT world")[0].rstrip(),
        'MATERIAL "strap" rgb 0.06 0.08 0.11 amb 0.06 0.08 0.11 emis 0 0 0 spec 0.12 0.12 0.12 shi 8 trans 0',
        'MATERIAL "imu" rgb 0.12 0.39 0.48 amb 0.12 0.39 0.48 emis 0.01 0.03 0.04 spec 0.6 0.6 0.6 shi 20 trans 0',
        "OBJECT world",
        f"kids {len(parts) + 2}",
    ]
    for name, body in parts:
        header, verts = body.split("numvert ")
        vertices, faces = verts.split("numsurf ")
        count, *lines = vertices.splitlines()
        xyz = np.array([line.split() for line in lines], float)
        if xyz.shape != (int(count), 3):
            raise ValueError("Unexpected pilot vertex format")
        # AC3D is Y-up. Convert to FlightGear coordinates and back.
        posed = adapt(name, xyz[:, [0, 2, 1]] * [1, -1, 1])
        if captain and name.endswith(("Pelvis", "thigh", "calf", "foot")):
            posed[:, 1] -= 1.05
        out += ["OBJECT poly", f'name "PM{name}"', header + "numvert " + count]
        out += [f"{x:.7f} {z:.7f} {-y:.7f}" for x, y, z in posed]
        out.append("numsurf " + faces)
    return "\n".join(out + wristband("L") + wristband("R")) + "\n"


def model(captain=False):
    doc = ET.Element("PropertyList")
    ET.SubElement(doc, "path").text = "captain.ac" if captain else "crew.ac"

    def animation(names, prop, kind, axis):
        a = ET.SubElement(doc, "animation")
        ET.SubElement(a, "type").text = kind
        for n in names:
            ET.SubElement(a, "object-name").text = "PM" + n
        ET.SubElement(a, "property").text = (
            "sim/aerotwin/" + ("pf-" if captain else "pm-") + prop
        )
        ET.SubElement(a, "factor").text = "1"
        ax = ET.SubElement(a, "axis")
        for k, v in zip("xyz", axis, strict=True):
            ET.SubElement(ax, k).text = str(v)

    for key, names in {
        "body": ["Torso"],
        "head": ["Head", "headset"] + (["glasses"] if captain else []),
        "lu": ["Larm"],
        "lf": ["Lforearm", "Lband"],
        "lh": ["Lhand"],
        "ru": ["Rarm"],
        "rf": ["Rforearm", "Rband"],
        "rh": ["Rhand"],
    }.items():
        animation(names, key + "-pitch", "rotate", (0, 1, 0))
        if key == "body":
            animation(names, key + "-roll", "rotate", (1, 0, 0))
        else:
            animation(names, key + "-yaw", "rotate", (0, 0, -1))
        for i, axis in enumerate("xyz"):
            animation(
                names,
                key + "-" + axis,
                "translate",
                tuple(int(j == i) for j in range(3)),
            )
    # FlightGear wraps subsequent transforms inside earlier ones.
    doc[1:] = list(reversed(doc[1:]))
    ET.indent(doc)
    return ET.tostring(doc, encoding="unicode")


def install(folder, enabled, boeing=False):
    family = "Aircraft/777" if boeing else "Aircraft/A320-family"
    interior = BOEING_INTERIOR if boeing else INTERIOR
    source = fg.BASE / family / interior
    if not enabled:
        shutil.copyfile(source, folder / interior)
        return
    pins = dict(PINS)
    if boeing:
        del pins[Path("Aircraft/A320-family") / INTERIOR]
        pins[Path(family) / interior] = BOEING_PIN
    for p, digest in pins.items():
        if fg.sha(fg.BASE / p) != digest:
            raise ValueError("Unexpected pilot or cockpit revision: " + str(p))
    dest = folder / "Models/AeroTwin"
    dest.mkdir(exist_ok=True)
    (dest / "crew.ac").write_text(
        mesh((fg.BASE / SOURCE / "testpilot.ac").read_text(encoding="ascii")),
        encoding="ascii",
    )
    shutil.copyfile(fg.BASE / SOURCE / "testpilot.png", dest / "testpilot.png")
    (dest / "crew.xml").write_text(model(), encoding="ascii")
    doc = ET.parse(source)
    offsets = doc.find("model/offsets")
    if boeing:
        offsets = ET.fromstring(
            "<offsets><x-m>-1.3</x-m><y-m>0</y-m><z-m>0.035</z-m></offsets>"
        )
    entry = ET.SubElement(doc.getroot(), "model")
    ET.SubElement(entry, "name").text = "MonitoringPilot"
    ET.SubElement(entry, "path").text = family + "/Models/AeroTwin/crew.xml"
    entry.append(offsets)
    (dest / "captain.ac").write_text(
        mesh((fg.BASE / SOURCE / "testpilot.ac").read_text(encoding="ascii"), True),
        encoding="ascii",
    )
    (dest / "captain.xml").write_text(model(True), encoding="ascii")
    captain = ET.SubElement(doc.getroot(), "model")
    ET.SubElement(captain, "name").text = "FlyingPilot"
    ET.SubElement(captain, "path").text = family + "/Models/AeroTwin/captain.xml"
    captain.append(offsets)
    doc.write(folder / interior, encoding="utf-8")


def code(plan, native=True):
    pose = (FLIGHTGEAR / "pilot_pose.nas").read_text(encoding="ascii")
    brain = (FLIGHTGEAR / "pilot_brain.nas").read_text(encoding="ascii")
    boeing = plan.get("settings", {}).get("aircraft") == "777-300ER"
    return (
        f"var pmBoeing={int(boeing)}; var pmNative={int(native and not boeing)};\n"
        + pose
        + "\n"
        + brain.replace("@PMSEED@", str(int(plan["seed"]) % 2147483646 + 1))
    )


TARGETS = (
    "forward",
    "right PFD",
    "left PFD",
    "centre instruments",
    "chronometer",
    "gear selector",
    "traffic",
)
TASKS = ("monitor", "start timer", "raise gear")
STATES = ("scan", "cross-check", "discrepancy confirmed", "monitor recovery")
EVIDENCE = {-1: "agreement", 0: "", 1: "speed disagreement", 2: "blank indication"}
MESSAGES = (
    "Pilot resumes routine scan",
    "Pilot starts cross-checking airspeed",
    "Pilot confirms an airspeed discrepancy",
    "Pilot checks whether the indications stay consistent",
)


def observations(r, role="pm"):
    """Interpret a simulator packet without filling in missing readings."""
    target, task, state, evidence = (
        r[role + "-" + k] for k in ("target", "task", "state", "evidence")
    )
    if (
        any(
            i not in range(len(labels))
            for i, labels in ((target, TARGETS), (task, TASKS), (state, STATES))
        )
        or evidence not in EVIDENCE
    ):
        raise ValueError("Invalid pilot state")
    row = {
        "target": TARGETS[
            int(3 - target if role == "pf" and target in (1, 2) else target)
        ],
        "task": TASKS[int(task)],
        "state": STATES[int(state)],
        "evidence": EVIDENCE[evidence],
    }
    actor = r.get(role + "-traffic", 0)
    if actor:
        if (
            actor not in (1, 2)
            or r.get("agent0-detected", -1) < 0
            or r.get("conflict-actor") != actor
        ):
            raise ValueError("Pilot tracking without detected conflict")
        row["state"] = "traffic watch"
    if target == 6:
        if not actor or not all(
            math.isfinite(r[role + "-traffic-" + k]) for k in ("yaw", "pitch")
        ):
            raise ValueError("Missing traffic bearing")
        row["target"] = "traffic " + ("B" if actor == 1 else "C")
    for side in ("left", "right"):
        valid = r.get(side + "-valid")
        row[side + "_valid"] = valid
        row[side + "_kt"] = r.get(side + "-shown") if valid else None
    if evidence:
        sides = (
            ("left" if role == "pf" else "right",) if target == 1 else ("right", "left")
        )
        if (
            not r[role + "-settled"]
            or task
            or target not in (1, 2)
            or (target == 2 and abs(r["left-ms"] - r["right-ms"]) >= 150)
            or any(
                not 0 <= r["now"] - r.get(side + "-ms", -10000) <= 300 for side in sides
            )
        ):
            raise ValueError(
                "Pilot observation without settled attention and fresh displays"
            )
        if evidence == 2:
            if not any(row[s + "_valid"] == 0 for s in sides):
                raise ValueError("No blank display")
        else:
            if target != 2 or None in (row["right_kt"], row["left_kt"]):
                raise ValueError("Incomplete pilot comparison")
            diff = abs(row["right_kt"] - row["left_kt"])
            if (evidence == 1 and diff < 6) or (evidence == -1 and diff >= 3):
                raise ValueError("Pilot evidence contradicts airspeed displays")
    return row


def joint(row, key, role="pm"):
    return tuple(row[f"{role}-{key}-{axis}"] for axis in "xyz")


def check_pose(row, role="pm"):
    """Verify the recorded joints independently of the solver's error flag."""
    for side in ("l", "r"):
        shoulder, elbow, wrist = (joint(row, side + part, role) for part in "ufh")
        if not (
            math.isclose(math.dist(shoulder, elbow), 0.323, abs_tol=1e-5)
            and math.isclose(math.dist(elbow, wrist), 0.265, abs_tol=1e-5)
        ):
            raise ValueError("Inconsistent pilot arm length")


def export(dest, packets, info, origin, end):
    samples = [p for _, p in packets if origin <= p["now"] <= end]
    if not samples or not samples[0]["now"] <= info["epoch"] <= samples[-1]["now"]:
        raise ValueError("Missing pilot coverage")
    crew = bool(info.get("crew"))
    columns = sorted({k for r in samples for k in r if k.startswith(("pm-", "pf-"))})
    labels = {"pm": [], "pf": []}
    events = []
    previous = {}
    with (dest / "pilot.csv").open("w", newline="", encoding="utf8") as fp:
        for r in samples:
            check_pose(r)
            t = r["now"]
            times = {
                "sim_ms": t,
                "elapsed_ms": t - origin,
                "event_ms": t - info["epoch"],
            }
            obs = observations(r)
            labels["pm"].append(obs)
            row = times | obs | {k: r.get(k) for k in columns}
            if crew:
                check_pose(r, "pf")
                captain = observations(r, "pf")
                labels["pf"].append(captain)
                row.update(
                    {
                        "captain_" + k: captain[k]
                        for k in ("target", "state", "evidence")
                    }
                )
            if not previous:
                writer = csv.DictWriter(fp, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)

            def event(label, times=times, row=row, actor="first-officer"):
                if crew and actor == "first-officer":
                    label = label.replace("Pilot ", "First officer ")
                events.append(
                    times
                    | {
                        "text": label,
                        "actor": actor,
                        "target": row["target"],
                        "evidence": row["evidence"],
                        "left_kt": row["left_kt"],
                        "right_kt": row["right_kt"],
                    }
                )

            if crew:
                for role, label in (("pm", obs), ("pf", captain)):
                    key = role + "-traffic"
                    if r.get(key, 0) and not previous.get(key):
                        name = "Captain" if role == "pf" else "First officer"
                        target = "B" if r[key] == 1 else "C"
                        event(
                            f"{name} responds to traffic {target}",
                            row=label,
                            actor=wearables.ROLES[role],
                        )
            for key, control, text in (
                ("pm-chrono-press", "chrono", "Pilot presses the chronometer button"),
                ("pm-gear-action", "gear", "Pilot commands gear up"),
            ):
                if r[key] and not previous.get(key):
                    # Left wrist coordinates at contact, in the calibrated deck frame.
                    goal = (
                        (-0.225, 0.318, 0.469)
                        if control == "chrono"
                        else (-0.395, 0.173, 0.102)
                    )
                    if not (
                        math.dist(joint(r, "lh"), goal) < 0.003
                        and r["pm-" + control + "-reach"] >= 0.999
                        and 0 <= r["pm-ik-error-m"] < 0.003
                    ):
                        raise ValueError("Pilot actuated a control out of reach")
                    if control == "gear" and not (
                        r["pm-gear-request"] and r["agl"] > 90 and r["vz-fps"] > 0
                    ):
                        raise ValueError("Pilot gear action without a climbing request")
                    event(text)
            if previous.get("pm-chrono-press") and not r["pm-chrono-press"]:
                event("Pilot releases the chronometer button")
            if r["pm-gear-request"] and not previous.get("pm-gear-request"):
                event("Flight controller requests gear up", actor="controller")
            if r.get("pm-gear-pos") == 0 and previous.get("pm-gear-pos", 0) > 0:
                event("Nose gear reaches retracted position", actor="aircraft")
            if previous and r["pm-state"] != previous["pm-state"]:
                if not r["pm-evidence"]:
                    raise ValueError(
                        "Pilot changed monitoring state without display evidence"
                    )
                event(MESSAGES[int(r["pm-state"])])
            if crew and previous and r["pf-state"] != previous["pf-state"]:
                if not r["pf-evidence"]:
                    raise ValueError("Captain state changed without evidence")
                event(
                    MESSAGES[int(r["pf-state"])].replace("Pilot ", "Captain "),
                    row=captain,
                    actor="captain",
                )
            previous = r
    fg.save(dest / "pilot-events.json", events)
    extra = {}
    if crew:
        extra["wearables"] = wearables.export(
            dest, samples, origin, info["epoch"], labels, info
        )
        extra["captain_confirmations"] = sum(
            e["actor"] == "captain"
            and e["text"] == MESSAGES[2].replace("Pilot ", "Captain ")
            for e in events
        )
    return {
        **extra,
        "role": "Captain and first officer on the primary aircraft"
        if crew
        else "Simulated monitoring pilot, right seat",
        "samples": len(samples),
        "cross_checks": sum(
            e["text"].replace("First officer ", "Pilot ") == MESSAGES[1] for e in events
        ),
        "confirmations": sum(
            e["text"].replace("First officer ", "Pilot ") == MESSAGES[2] for e in events
        ),
        "chrono_pressed": any(r["pm-chrono-press"] for r in samples),
        "chrono_advanced": any(r.get("pm-chrono-sec", 0) > 0 for r in samples),
        "gear_commanded": bool(previous["pm-gear-action"]),
        "nose_gear_retracted": previous.get("pm-gear-pos") == 0,
    }


CAMERAS = (*fg.CAMERAS, "Captain", "FirstOfficer")
RECTS = {
    name: [(i % 2 if i < 4 else 2) * 800, (i // 2 if i < 4 else i - 4) * 450, 800, 450]
    for i, name in enumerate(CAMERAS)
}


def views(source, boeing=False):
    doc = ET.fromstring(source)
    group = doc.find("sim/rendering/camera-group")
    group.find("window/width").text = "2400"
    for i, name in enumerate(CAMERAS[4:], 4):
        camera = ET.fromstring(ET.tostring(group.findall("camera")[1]))
        camera.set("n", str(i))
        camera.find("name").text = name
        for k, v in {
            "viewport/x": 1600,
            "viewport/y": 450 if i == 4 else 0,
            "view/x": 0.17 if i == 4 else -0.10,
            "view/y": -0.05826 if boeing else 0.04,
            "view/z": -0.57889 if boeing else -0.65,
            "view/heading-deg": 131 if i == 4 else -132,
            "view/pitch-deg": -23,
            "perspective/fovy-deg": 81,
        }.items():
            camera.find(k).text = str(v)
        group.insert(i + 1, camera)
    return ET.tostring(doc, encoding="unicode")
