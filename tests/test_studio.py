import json
import re
from http.client import HTTPConnection
from threading import Thread

import pytest

from aerotwin import studio
from aerotwin.paths import ROOT
from aerotwin.scenarios import encounters
from aerotwin.scenarios import scenario_bank as bank


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    folder = tmp_path_factory.mktemp("studio") / "bank"
    bank.build(folder)
    return bank.Bank(folder)


def test_actions(store, tmp_path):
    app = studio.Studio(store, tmp_path)
    pins = {"profile": "Reduced visibility", "visibility_m": 3000, "phase": "landing"}
    p = app.run({"action": "create", "category": "Weather", "locks": pins})["plan"]
    assert pins.items() <= p["settings"].items()
    notes = {"title": "Haze example", "notes": "Compare both windows."}
    key = app.run({"action": "save", "plan": p, **notes})["key"]
    restored = app.run({"action": "load", "id": key})
    assert (
        restored["plan"] == p
        and restored["title"] == notes["title"]
        and restored["notes"] == notes["notes"]
    )
    with pytest.raises(ValueError):
        app.run({"action": "load", "id": "../manifest"})
    for action in ("readouts", "record"):
        with pytest.raises(ValueError):
            app.run({"action": action, "plan": p})
    with pytest.raises(ValueError):
        app.run({"action": "save", "plan": p | {"timeline": []}})


def test_recording_guard(store, tmp_path):
    app = studio.Studio(store, tmp_path)
    for number in (1, 2):
        p = app.run({"action": "browse", "category": "Air data", "number": number})[
            "plan"
        ]
        with pytest.raises(ValueError, match="confirm"):
            app.run({"action": "record", "plan": p, "confirmed": number == 2})


def test_local_api(store, tmp_path):
    app = studio.Studio(store, tmp_path)
    with studio.server(app) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            host = f"127.0.0.1:{http.server_port}"

            def request(route, body=None, headers=None):
                conn = HTTPConnection(host, timeout=10)
                try:
                    conn.request(
                        "GET" if body is None else "POST", route, body, headers or {}
                    )
                    res = conn.getresponse()
                    return res.status, res.read()
                finally:
                    conn.close()

            status, html = request("/")
            assert status == 200
            token = re.search(rb'"token": "([0-9a-f]+)"', html)[1].decode()
            headers = {
                "Origin": "http://" + host,
                "X-Studio": token,
                "Content-Type": "application/json",
            }
            query = json.dumps(
                {"action": "browse", "category": "Electrical", "number": 2000}
            )
            status, data = request("/api", query, headers)
            assert status == 200 and json.loads(data)["plan"] == store.get(
                "Electrical", 2000
            )
            assert request("/api", query)[0] == 403
            assert (
                request("/api", query, headers | {"Origin": "https://example.com"})[0]
                == 403
            )
            assert request("/api", query, headers | {"Host": "other.example"})[0] == 403
            assert request("/api", b"{", headers)[0] == 400
            assert request("/../aerotwin/studio.py")[0] == 404
            assert len(request("/air-data.jsonl")[1].splitlines()) == bank.SIZE
        finally:
            http.shutdown()
            thread.join()


def test_observed_readouts(store, tmp_path):
    if not studio.lab.completed_flights():
        pytest.skip("Needs a verified FlightGear capture")
    app = studio.Studio(store, tmp_path)
    for t, n in [("Air data", 1), ("Air data", 2), ("Displays and automation", 1)]:
        data = app.run({"action": "readouts", "plan": store.get(t, n)})["readouts"]
        assert data["metrics"]["affected"] > 0 and data["source_sha256"]
        assert data["csv"].splitlines()[0].split(",") == studio.display_batch.FIELDS


def test_continuous_contact():
    sweep = encounters.sweep
    # Both endpoints are clear. First contact occurs between samples.
    assert sweep((-100, 0, 0), (200, 0, 0), 20, 8) == pytest.approx(0.4)
    assert sweep((-100, 0, 8), (200, 0, 0), 20, 8) == pytest.approx(0.5)
    assert sweep((-100, 0, 8.01), (200, 0, 0), 20, 8) is None
    assert sweep((0, 0, 0), (0, 0, 0), 20, 8) == 0
    assert sweep((30, 0, 0), (0, 0, 0), 20, 8) is None


def test_alternate_responses(store, tmp_path):
    app = studio.Studio(store, tmp_path)
    plan = store.get(encounters.AIR, 5)

    def simulate(mode):
        return encounters.simulate(plan, {"response_" + k: mode for k in "ABC"})

    early, late = simulate("Early"), simulate("Unavailable")
    assert early["frames"][0] == late["frames"][0]
    assert early["result"]["outcome"] == "Successful recovery"
    assert late["result"]["outcome"] == "Multi-aircraft collision"
    assert late["result"]["contact"]
    assert all(not state[-1] for frame in late["frames"] for state in frame[1:])
    assert late["frames"][-1][0] == late["result"]["end_ms"] == late["events"][-1][0]
    assert encounters.run(early["scene"], trace=False)["result"] == early["result"]
    data = {
        "plan": plan,
        "participant_settings": early["settings"] | {"model_C": bank.BOEING},
    }
    edited = app.run({"action": "encounter", **data})["simulation"]
    assert edited["scene"]["actors"][2]["aircraft"] == bank.BOEING
    key = app.run({"action": "save", **data})["key"]
    assert app.run({"action": "load", "id": key})["simulation"] == edited
    for bad in (
        {"outcome": "Accident"},
        {"model_B": "Other"},
        {"response_D": "Early"},
        {"response_A": 1},
    ):
        with pytest.raises(ValueError):
            encounters.simulate(plan, bad)
    with pytest.raises(ValueError):
        app.run({"action": "encounter", "plan": store.get("Weather", 1)})


def test_rollout_classification(store):
    plan = store.get("Runway events", 3)
    data = encounters.simulate(plan)
    assert data["result"]["outcome"] == "Accident"
    assert data["result"]["speed_mps"] >= 14
    assert data["frames"][-1][1][0] == pytest.approx(data["scene"]["boundary_m"])
    # The narrative ending has no role in the motion model.
    alternate = plan | {
        "settings": plan["settings"] | {"outcome": "Successful recovery"}
    }
    assert encounters.simulate(alternate) == data
    unresolved = encounters.simulate(store.get("Runway events", 119))["result"]
    assert unresolved["outcome"] == "Unresolved emergency"
    assert not unresolved["contact"] and unresolved["speed_mps"] > 0


def test_outcome_index(store, tmp_path):
    app = studio.Studio(store, tmp_path)
    total = 0
    for ending in encounters.OUTCOMES:
        data = app.run({"action": "find", "target": ending, "count": 0})
        total += data["match"]["total"]
        assert data["simulation"]["result"]["outcome"] == ending
    assert total == 3500
    persistent = app.run({"action": "find", "target": studio.ALL_RESPONSES, "count": 1})
    assert persistent["match"]["total"] == 35
    assert persistent["match"]["number"] == 15
    trials = persistent["simulation"]["trials"]
    assert set(trials) == set(encounters.MODES)
    assert all(r["contact"] and r["speed_mps"] >= 14 for r in trials.values())
    query = {"action": "find", "target": "Multi-aircraft collision", "count": 3}
    group = app.run(query)
    assert len(group["simulation"]["scene"]["actors"]) == 3
    assert group == studio.Studio(store, tmp_path).run(
        query | {"offset": group["match"]["total"]}
    )
    with pytest.raises(ValueError, match="No matching"):
        app.run(query | {"count": 1})


def test_track_archive(tmp_path, store):
    import csv
    import zipfile

    for topic in ("Runway events", encounters.AIR, "Contact and collision"):
        path = tmp_path / bank.filename(topic)
        path.write_text(json.dumps(store.get(topic, 5)) + "\n", encoding="utf8")

    class Sample:
        root = tmp_path
        meta = store.meta

    path = tmp_path / "sample.zip"
    idx = encounters.export(Sample(), path)
    with zipfile.ZipFile(path) as z:
        assert json.loads(z.read("manifest.json")) == idx
        assert idx["entries"]
        for entry in idx["entries"]:
            name = entry["id"] + "/"
            data = json.loads(z.read(name + "encounter.json"))
            rows = list(
                csv.DictReader(z.read(name + "telemetry.csv").decode().splitlines())
            )
            expected = [
                *range(0, data["result"]["end_ms"], encounters.DT),
                data["result"]["end_ms"],
            ]
            assert [(int(r["t_ms"]), r["actor"]) for r in rows] == [
                (t, a["id"]) for t in expected for a in data["scene"]["actors"]
            ]
    with pytest.raises(FileExistsError):
        encounters.export(Sample(), path)


def test_record_custom_worldwide(store, tmp_path, monkeypatch):
    app = studio.Studio(store, tmp_path)
    data = app.run(
        {
            "action": "create",
            "category": "Traffic and separation",
            "seed": 222,
            "locks": {
                "profile": "Converging tracks",
                "phase": "approach",
                "origin": "EGLL",
                "destination": "PHNL",
                "aircraft": bank.BOEING,
                "traffic": 2,
            },
        }
    )
    assert data["capture_scope"][0] == "Live encounter"
    request = {
        "action": "capture",
        "plan": data["plan"],
        "participant_settings": {"response_A": "Early"},
    }
    with pytest.raises(ValueError, match="confirm"):
        app.run(request)
    calls = []

    def record(*args):
        calls.append(args)
        return {"frames": 123}

    monkeypatch.setattr(studio.studio_capture, "run", record)
    monkeypatch.setattr(studio.os, "startfile", lambda path: None, raising=False)
    response = app.run(request | {"confirmed": True, "scenery": True})
    assert response["dataset"]["frames"] == 123
    assert calls[0][0] == data["plan"] and calls[0][2:] == (
        {"response_A": "Early"},
        True,
        False,
    )
    assert not data["pilot_available"]
    with pytest.raises(ValueError, match="monitoring pilot"):
        app.run(request | {"confirmed": True, "pilot": True})


def test_record_monitoring_pilot(store, tmp_path, monkeypatch):
    app = studio.Studio(store, tmp_path)
    plan = json.loads(
        (ROOT / "docs/examples/at-4cde0290ba04d5948dcf.json").read_bytes()
    )
    request = {"action": "capture", "plan": plan, "confirmed": True, "pilot": True}
    calls = []

    def record(*args):
        calls.append(args)
        return {"frames": 123}

    monkeypatch.setattr(studio.studio_capture, "run", record)
    monkeypatch.setattr(studio.os, "startfile", lambda path: None, raising=False)
    response = app.run(request)
    assert response["pilot_available"]
    assert calls[0][-2:] == (True, True)
    app.run(request | {"scenery": False})
    assert calls[-1][-2:] == (False, True)
    with pytest.raises(ValueError, match="scenery"):
        app.run(request | {"scenery": "false"})
    with pytest.raises(ValueError, match="monitoring pilot"):
        app.run(request | {"pilot": "false"})
