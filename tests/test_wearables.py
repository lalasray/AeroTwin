"""Analytical cases for synthetic crew tracking."""

from xml.etree import ElementTree as ET

import numpy as np

from aerotwin.crew import crew_video, pilot
from aerotwin.crew import wearables as w


def test_six_cameras():
    doc = ET.fromstring(pilot.views(pilot.fg.VIEWS.read_text()))
    cameras = doc.findall(".//camera-group/camera")
    assert [c.findtext("name") for c in cameras] == list(pilot.CAMERAS)
    for cam in cameras:
        x, y, width, height = (
            int(cam.findtext("viewport/" + key))
            for key in ("x", "y", "width", "height")
        )
        assert pilot.RECTS[cam.findtext("name")] == [x, 900 - y - height, width, height]
    assert int(doc.findtext(".//camera-group/window/width")) == 2400
    centres = np.array([[410.0, 108.0], [310.0, 245.0], [401.0, 120.0]])
    offsets = list(crew_video.windows(centres, [0, 400, 800]))
    assert offsets[1][0] < offsets[0][0] and offsets[1][1] > offsets[0][1]
    assert all(
        x % 2 == y % 2 == 0 and 0 <= x <= 320 and 0 <= y <= 90 for x, y in offsets
    )


def test_centripetal_acceleration_and_angular_rate():
    t = np.arange(0, 2, 0.01)
    pose = w.rotation(np.degrees(t), np.zeros_like(t))
    offset = w.rotate(pose, [2.0, 0, 0])
    signals, valid = w.inertial(t, np.zeros_like(offset), offset, pose)
    assert valid.sum() == len(t) - 4
    target = np.broadcast_to([-2.0, 0, -9.80665, 0, 0, 1.0], signals[valid].shape)
    np.testing.assert_allclose(signals[valid], target, atol=0.0001)


def test_wrist_movement_is_independent_and_gaps_are_invalid():
    samples = []
    for i in range(32):
        t = i * 0.025 + (i >= 15)
        r = {
            "now": round(t * 1000),
            "heading": 0,
            "pitch": 0,
            "roll": 0,
            "gs": 0,
            "vz-fps": 0,
            "track": 0,
        }
        for pilot_id in w.ROLES:
            for side in "lr":
                prefix = pilot_id + "-" + side + "f-"
                r.update({prefix + k: 0 for k in ("x", "y", "z", "yaw", "pitch")})
        r["pf-lf-x"] = -t * t
        samples.append(r)
    channels = dict(w.wrist_signals(samples))
    assert len(channels) == 4
    for key, (_, values, valid) in channels.items():
        assert not valid[13:17].any() and valid[7]
        np.testing.assert_allclose(
            values[valid, 0], 2 if key == ("captain", "left") else 0, atol=1e-9
        )
        np.testing.assert_allclose(values[valid, 2], -9.80665)


def test_gaze_direction_blinks_and_role_specific_display():
    r = {
        "now": 900,
        "pf-look-ms": 0,
        "pf-settled": 1,
        "pf-target": 1,
        "pf-state": 1,
        "pf-task": 0,
        "pf-evidence": 2,
        "pf-head-yaw": 0,
        "pf-head-pitch": -15,
        "pf-blink": 0,
        "pf-startle": 0,
        "pf-head-x": 0.23,
        "pf-head-y": -0.5,
        "pf-head-z": 0.59,
        "left-valid": 0,
        "left-ms": 890,
    }
    label = pilot.observations(r, "pf")
    assert label["target"] == "left PFD"
    look, blink = w.gaze(
        [r, r | {"pf-blink": 1, "pf-settled": 0}],
        "pf",
        [label, label | {"evidence": ""}],
    )
    origin = np.array([look["origin_" + k + "_m"] for k in "xyz"])
    ray = np.array([look["ray_" + k] for k in "xyz"])
    np.testing.assert_allclose(ray, w.unit(w.POINTS["left PFD"] - origin))
    assert look["phase"] == "fixation" and look["valid"]
    assert blink["phase"] == "blink" and not blink["valid"] and blink["ray_z"] is None
