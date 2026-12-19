"""Local AeroTwin scenario editor. Serve only the catalog, plans and explicit actions."""

import argparse
import hashlib
import io
import json
import os
import re
import secrets
import zipfile
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

import display_batch
import encounters
import incident
import lab
import review
import scenario_bank as bank
import studio_capture
import world

ROOT = incident.ROOT
WORK = ROOT / "runs" / "studio"
ACTIONS = Lock()


def regenerate(plan):
    if not isinstance(plan, dict):
        raise TypeError("Choose a plan first")
    result = bank.create(plan["category"], plan["seed"], plan["settings"])
    if result[0] != plan:
        raise ValueError("Plan has changed. Refresh before saving.")
    return result


def export_readouts(store, flight, output):
    """Only supported display effects can enter the CSV archive."""
    rows = display_batch.source(flight)
    meta = {
        "reference": flight.name,
        "source_sha256": incident.sha(flight / "samples.jsonl"),
        "units": "Integer milliseconds from roll, scalar speed in m/s, validity 0 for missing data.",
        "model": "Synthetic display inputs on a single verified trajectory. No change to the reference weather or motion.",
        "labels": [],
    }
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for topic in bank.TOPICS:
            with (store.root / bank.filename(topic)).open("rb") as f:
                for number, line in enumerate(f, 1):
                    plan = json.loads(line)
                    if not plan["adapter"]:
                        continue
                    data, metrics = display_batch.sequence(
                        rows, bank.executable(plan, readouts=True)
                    )
                    member = f"readouts/{len(meta['labels']):05d}.csv"
                    archive.writestr(member, data)
                    meta["labels"].append(
                        {
                            "member": member,
                            "plan": plan["id"],
                            "category": topic,
                            "number": number,
                            "sha256": hashlib.sha256(data).hexdigest(),
                            **metrics,
                        }
                    )
        archive.writestr("manifest.json", json.dumps(meta, indent=2))
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() or len(archive.namelist()) != len(meta["labels"]) + 1:
            raise ValueError("Invalid readout archive")
    return len(meta["labels"]), len(rows)


def pack(store):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name in ["manifest.json", *[bank.filename(t) for t in bank.TOPICS]]:
            z.write(store.root / name, name)
    return buf.getvalue()


ALL_RESPONSES = "Accident with all 4 responses"


def rollout_trials(plan):
    """Hold placement, speed, braking and boundary fixed across all policies."""
    return {
        mode: encounters.simulate(plan, {"response_A": mode}, trace=False)["result"]
        for mode in encounters.MODES
    }


class Studio:
    def __init__(self, store, work=WORK):
        self.bank = store
        self.work = work
        self._results = None
        self._persistent = None
        self._index_lock = Lock()
        self.saved = work / "saved"
        self.saved.mkdir(parents=True, exist_ok=True)
        self.source = None
        self.source_rows = None

    def find(self, request):
        # Search computed outcomes. No target label goes to the integrator.
        with self._index_lock:
            if self._results is None:
                key = encounters.key(self.bank)
                path = self.work / ("index-" + key + ".json")
                if not path.exists():
                    incident.save(path, encounters.batch(self.bank))
                index = review.load(path)
                if index["key"] != key:
                    raise ValueError("Stale encounter index")
                self._results = index["entries"]
        target = request["target"]
        count = request["count"]
        offset = request.get("offset", 0)
        if (
            type(count) is not int
            or count not in (0, 1, 2, 3)
            or type(offset) is not int
            or target not in (*encounters.OUTCOMES, ALL_RESPONSES, "")
        ):
            raise ValueError("Choose an outcome and a participant count")
        entries = self._results
        if target == ALL_RESPONSES:
            with self._index_lock:
                if self._persistent is None:
                    self._persistent = []
                    for row in entries:
                        if row["outcome"] != "Accident":
                            continue
                        plan = self.bank.get(row["category"], row["number"])
                        trials = rollout_trials(plan)
                        if all(r["outcome"] == "Accident" for r in trials.values()):
                            self._persistent.append(row)
                entries = self._persistent
            target = "Accident"
        group = [
            r
            for r in entries
            if (not target or r["outcome"] == target)
            and (not count or r["aircraft"] == count)
        ]
        if not group:
            raise ValueError("No matching example. Try any aircraft count.")
        idx = offset % len(group)
        return group[idx] | {"offset": idx, "total": len(group)}

    def list_saved(self):
        saved = []
        for path in sorted(
            self.saved.glob("at-*.json"),
            key=lambda p: p.stat().st_mtime_ns,
            reverse=True,
        ):
            plan = review.load(path)
            saved.append(
                {
                    "id": path.stem,
                    "label": plan.get("title") or plan["settings"]["profile"],
                }
            )
        return saved

    def prepare(self, request):
        action = request["action"]
        if action == "browse":
            p = self.bank.get(request["category"], request["number"])
            return regenerate(p)
        if action == "load":
            key = request["id"]
            if not isinstance(key, str) or not re.fullmatch("at-[0-9a-f]{20}", key):
                raise ValueError("Invalid saved plan")
            saved = review.load(self.saved / (key + ".json"))
            saved.pop("title", None)
            saved.pop("notes", None)
            saved.pop("participant_settings", None)
            return regenerate(saved)
        if action == "preset":
            return bank.recording_preset(request["plan"])
        if action == "create":
            seed = request.get("seed")
            if seed is not None:
                return bank.create(request["category"], seed, request["locks"])
            # Partial pins constrain the remaining options, particularly timing.
            for _ in range(128):
                try:
                    return bank.create(
                        request["category"], secrets.randbits(52), request["locks"]
                    )
                except ValueError:
                    continue
            raise ValueError(
                "These pins conflict. Release a setting or reset the example."
            )
        if action not in ("save", "readouts", "record", "encounter", "capture"):
            raise ValueError("Unknown action")
        return regenerate(request["plan"])

    def run(self, request):
        if request["action"] == "find":
            match = self.find(request)
            response = self.run(
                {
                    "action": "browse",
                    "category": match["category"],
                    "number": match["number"],
                }
            )
            if (
                response["plan"]["id"] != match["id"]
                or response["simulation"]["result"]["outcome"] != match["outcome"]
            ):
                raise ValueError("Encounter does not reproduce")
            return response | {"match": match}
        p, opts = self.prepare(request)
        result = {"plan": p, "options": opts}
        action = request["action"]
        settings = request.get("participant_settings", {})
        if action == "load":
            stored = review.load(self.saved / (request["id"] + ".json"))
            settings = stored.get("participant_settings", {})
            result.update(title=stored.get("title", ""), notes=stored.get("notes", ""))
        if encounters.supported(p):
            result["simulation"] = encounters.simulate(p, settings)
            result["participant_options"] = encounters.controls(p)
            if p["settings"]["profile"] == encounters.ROLL:
                result["simulation"]["trials"] = rollout_trials(p)
        elif settings or action == "encounter":
            raise ValueError("No encounter model for this profile")
        if p.get("route"):
            result["capture_scope"] = studio_capture.capability(p)
            result["pilot_available"] = studio_capture.pilot.supported(p)
        online = request.get("scenery", True)
        if action in ("capture", "record") and type(online) is not bool:
            raise ValueError("Invalid scenery setting")
        if action == "capture":
            if request.get("confirmed") is not True or "capture_scope" not in result:
                raise ValueError("Choose a worldwide plan and confirm the capture")
            with_pilot = request.get("pilot", False)
            if type(with_pilot) is not bool or (
                with_pilot and not result["pilot_available"]
            ):
                raise ValueError("Invalid monitoring pilot setting for this plan")
            if not ACTIONS.acquire(blocking=False):
                raise ValueError("A simulation is already running")
            try:
                dest = studio_capture.destination()
                result["dataset"] = studio_capture.run(
                    p, dest, settings, online, with_pilot
                )
                result["recorded"] = dest.name
                os.startfile(dest)
            finally:
                ACTIONS.release()
        if action == "save":
            title = request.get("title", "")
            notes = request.get("notes", "")
            if (
                not isinstance(title, str)
                or not isinstance(notes, str)
                or len(title) > 80
                or len(notes) > 1200
            ):
                raise ValueError("Invalid title or notes")
            stored = p | {"title": title, "notes": notes}
            if settings:
                stored["participant_settings"] = settings
            key = "at-" + bank.digest(stored)[:20]
            result["key"] = key
            path = self.saved / (key + ".json")
            with ACTIONS:
                if not path.exists():
                    incident.save(path, stored)
                elif review.load(path) != stored:
                    raise ValueError("Conflicting saved plan")
            result["saved"] = self.list_saved()
        if action in ("readouts", "record"):
            profile = bank.executable(p, readouts=action == "readouts")
            if not ACTIONS.acquire(blocking=False):
                raise ValueError("A simulation is already running")
            try:
                if action == "readouts":
                    flights = lab.completed_flights()
                    if not flights:
                        raise ValueError("Record an A320 departure first")
                    flight = max(
                        flights, key=lambda d: (d / "samples.jsonl").stat().st_mtime_ns
                    )
                    stamp = (
                        flight,
                        incident.sha(flight / "recording.json"),
                        incident.sha(flight / "samples.jsonl"),
                    )
                    if self.source != stamp:
                        self.source_rows = display_batch.source(flight)
                        self.source = stamp
                    data, metrics = display_batch.sequence(self.source_rows, profile)
                    result["readouts"] = {
                        "csv": data.decode(),
                        "source": flight.name,
                        "source_sha256": stamp[2],
                        "metrics": metrics,
                    }
                else:
                    if (
                        profile["mode"] != "split"
                        or request.get("confirmed") is not True
                    ):
                        raise ValueError(
                            "Choose a supported split and confirm the recording"
                        )
                    dest = (
                        ROOT
                        / "runs"
                        / ("A320-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ"))
                    )
                    incident.run(dest, profile, online=online)
                    incident.save(dest / "studio-plan.json", p)
                    page = review.report(dest)
                    result["recorded"] = dest.name
                    os.startfile(page)
            finally:
                ACTIONS.release()
        return result


def server(app, port=0):
    token = secrets.token_hex(24)
    page = (ROOT / "studio.html").read_text(encoding="utf8")
    javascript = (
        (ROOT / "studio.js")
        .read_text(encoding="utf8")
        .replace("/*ENCOUNTER_UI*/", (ROOT / "encounter.js").read_text(encoding="utf8"))
    )
    page = page.replace(
        '<script src="/studio.js"></script>',
        "<script>" + javascript + "</script>",
    )
    config = {
        "airports": world.AIRPORTS,
        "outcomes": (*encounters.OUTCOMES, ALL_RESPONSES),
        "token": token,
        "topics": list(bank.TOPICS),
        "count": bank.SIZE,
        "manifest": app.bank.meta["categories"],
        "saved": app.list_saved(),
    }

    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, mime="application/json", file=None, code=200):
            self.send_response(code)
            self.send_header("Content-Type", mime)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
            )
            self.send_header("Referrer-Policy", "no-referrer")
            if file:
                self.send_header(
                    "Content-Disposition", 'attachment; filename="' + file + '"'
                )
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def local(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            if not self.local():
                return self.send_error(403)
            if self.path == "/":
                data = config | {"saved": app.list_saved()}
                html = page.replace(
                    "/*CONFIG*/", json.dumps(data).replace("<", "\\u003c")
                ).encode()
                return self.reply(html, "text/html; charset=utf-8")
            if self.path == "/collection.zip":
                return self.reply(
                    pack(app.bank), "application/zip", "AeroTwin-plans.zip"
                )
            for t in bank.TOPICS:
                name = bank.filename(t)
                if self.path == "/" + name:
                    return self.reply(
                        (app.bank.root / name).read_bytes(),
                        "application/x-ndjson",
                        name,
                    )
            return self.send_error(404)

        def do_POST(self):
            if (
                not self.local()
                or self.path != "/api"
                or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get("X-Studio") != token
                or self.headers.get_content_type() != "application/json"
            ):
                return self.send_error(403)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 16000:
                    raise ValueError("Invalid request length")
                payload = json.loads(self.rfile.read(size))
                if not isinstance(payload, dict):
                    raise TypeError("Invalid request")
                response = app.run(payload)
                self.reply(json.dumps(response, allow_nan=False).encode())
            except (
                ValueError,
                KeyError,
                TypeError,
                RuntimeError,
                OSError,
                RecursionError,
            ) as exc:
                self.reply(json.dumps({"error": str(exc)}).encode(), code=400)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--collection", type=Path)
    parser.add_argument("--export-encounters", type=Path, metavar="NEW_ZIP")
    parser.add_argument(
        "--export-readouts", nargs=2, type=Path, metavar=("RECORDING", "NEW_ZIP")
    )
    args = parser.parse_args()
    folder = args.collection or bank.DEFAULT
    if (
        args.collection is None
        and folder.exists()
        and review.load(folder / "manifest.json")["inputs"] != bank.fingerprint()
    ):
        folder = folder.with_name("collection-" + bank.digest(bank.fingerprint())[:12])
    if not folder.exists():
        print("Building the offline collection…", flush=True)
        bank.build(folder)
    if args.export_encounters:
        result = encounters.export(bank.Bank(folder), args.export_encounters)
        WORK.mkdir(exist_ok=True, parents=True)
        incident.save(WORK / ("index-" + result["key"] + ".json"), result)
        print(result["counts"])
        return
    if args.export_readouts:
        count, length = export_readouts(bank.Bank(folder), *args.export_readouts)
        print(f"{count} display sequences with {length} samples each")
        return
    with server(Studio(bank.Bank(folder)), args.port) as http:
        url = f"http://127.0.0.1:{http.server_port}/"
        print(
            "Scenario Studio",
            url,
            "  Close this terminal to stop the local server.",
            flush=True,
        )
        if not args.no_open:
            import webbrowser

            webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
