import json
import re
from http.client import HTTPConnection
from threading import Thread

import pytest

import scenario_bank as bank
import studio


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
            assert request("/../studio.py")[0] == 404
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
