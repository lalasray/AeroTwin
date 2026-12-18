"""Version 1 typed streams, bounded row groups and independent readback."""

import hashlib
import math
import platform
import shutil
import subprocess
import time
from contextlib import ExitStack
from dataclasses import fields
from datetime import datetime, timezone
from importlib.metadata import version

import psutil
import pyarrow as pa
import pyarrow.parquet as pq

from .agents import LOG, TASK_SCHEMA, TASKS, Monitor, verify_log
from .aircraft import PROPERTIES, ROOT, State
from .camera import FRAME_TYPES, FRAMES, capture, filename, verify_frames
from .clock import due
from .config import digest
from .events import CATALOG, EVENTS, Scheduler
from .orchestrator import read, save, simulate
from .proxies import AUDIO, LIGHT, TYPES, Proxies, light, verify_proxy
from .sensors import FIELDS, PhysicalInputs, Sensor

AIR = "truth/aircraft.parquet"
PANEL = "observations/instruments.parquet"
META = {
    "units": "SI suffixes, angles rad, lat/lon deg, time ns",
    "clock": "simulation",
    "schema": "1",
}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def schema(cols, model):
    types = {int: pa.int64(), str: pa.string(), float: pa.float64(), bool: pa.bool_()}
    return pa.schema(
        [(k, types[t]) for k, t in cols.items()], metadata=META | {"model": model}
    )


def device_path(s, ideal=False):
    return (
        ("truth/ideal_sensors/" if ideal else "observations/sensors/")
        + s.id
        + ".parquet"
    )


def schemas(c):
    tables = {
        AIR: schema({f.name: f.type for f in fields(State)}, "AT1_v1"),
        PANEL: schema(
            dict(
                run_id=str,
                tick=int,
                t_ns=int,
                altitude_m=float,
                speed_mps=float,
                valid=bool,
            ),
            "kinematic_readout_v1",
        ),
    }
    for s in c.suite.sensors:
        base = dict(
            run_id=str,
            sensor_id=str,
            frame_id=str,
            seq=int,
            sample_t_ns=int,
            available_t_ns=int,
            model_id=str,
            schema_id=int,
        )
        values = dict.fromkeys(FIELDS[s.plugin], float)
        for ideal in (True, False):
            tables[device_path(s, ideal)] = schema(
                base | ({} if ideal else dict(valid=bool, quality=str)) | values,
                s.plugin + "_v1",
            )
    tables[EVENTS] = schema(
        dict(
            family=str,
            scheduled_ns=int,
            applied_ns=int,
            end_ns=int,
            delta=float,
            unit=str,
            fidelity=str,
            status=str,
        ),
        "events_v1",
    )
    if c.camera:
        tables[FRAMES] = schema(FRAME_TYPES, "AT1_plane_v1")
    if c.proxies:
        for key, values in TYPES.items():
            if key != LIGHT or c.camera:
                tables[key] = schema(
                    dict(t_ns=int, valid=bool) | values, "panel_proxy_v1"
                )
    tables[TASKS] = schema(TASK_SCHEMA, "monitor_v1")
    return tables


class Writer:
    def __init__(self, c, path, stack):
        self.schemas = schemas(c)
        self.files = {}
        self.buffers = {}
        for name, sch in self.schemas.items():
            (path / name).parent.mkdir(parents=True, exist_ok=True)
            self.files[name] = stack.enter_context(
                pq.ParquetWriter(path / name, sch, compression="zstd")
            )
            self.buffers[name] = []

    def add(self, name, row):
        buf = self.buffers[name]
        buf.append(row)
        if len(buf) >= 2048:
            self.flush(name)

    def flush(self, name):
        if buf := self.buffers[name]:
            self.files[name].write_table(
                pa.Table.from_pylist(buf, schema=self.schemas[name])
            )
            buf.clear()


def stream(path, name):
    for batch in pq.ParquetFile(path / name).iter_batches(batch_size=2048):
        yield from batch.to_pylist()


def file_stats(path):
    result = {"sha256": sha(path), "bytes": path.stat().st_size}
    if path.suffix == ".parquet":
        f = pq.ParquetFile(path)
        result["rows"] = f.metadata.num_rows
        key = next((a for a in ("t_ns", "sample_t_ns") if a in f.schema.names), None)
        if key and result["rows"]:
            times = f.read(columns=[key])[key]
            result.update(start_ns=times[0].as_py(), end_ns=times[-1].as_py())
    return result


def provenance():
    try:
        revision = (
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=ROOT,
                timeout=3,
                stderr=subprocess.DEVNULL,
            )
            .decode()
            .strip()
        )
    except (OSError, subprocess.SubprocessError):
        revision = None
    return dict(
        commit=revision,
        source_sha256=digest(
            {p.name: sha(p) for p in (ROOT / "src/aerotwin").glob("*.py")}
        ),
        lock_sha256=sha(ROOT / "requirements.lock"),
        assets=read(ROOT / "assets/manifest.json"),
        runtime={
            k: version(k)
            for k in ("numpy", "pyarrow", "jsbsim", "aerotwin", "pillow", "psutil")
        },
        os=platform.platform(),
        model_registry=read(ROOT / "models/manifest.json"),
        source_registry=read(ROOT / "data/source_manifest.json"),
        machine=platform.machine(),
        python=platform.python_version(),
    )


def record_flight(c, path):
    start = time.perf_counter()
    duration = c.simulation.duration_s
    reserve = duration * c.camera.sample_hz * 1000000 if c.camera else 0
    if shutil.disk_usage(path).free - reserve < 100_000_000 + duration * (
        100000 + 50000 * len(c.suite.sensors)
    ):
        raise RuntimeError("disk reserve")
    devices = [Sensor(c, s) for s in c.suite.sensors]
    counts = {s.id: 0 for s in c.suite.sensors}
    with ExitStack() as stack:
        w = Writer(c, path, stack)
        scheduler = Scheduler(c)
        monitor = Monitor(c, path, stack)
        proxy = Proxies(c, path, stack) if c.proxies else None
        seq = 0
        for state in simulate(c, scheduler):
            w.add(AIR, vars(state))
            if proxy:
                proxy.sample(w, state)
            panel = {k: getattr(state, k) for k in w.schemas[PANEL].names}
            scheduler.observe(state, panel)
            w.add(PANEL, panel)
            if c.camera and due(state.tick // 2, c.camera.sample_hz, 100):
                w.add(FRAMES, capture(c, path, state, panel, seq))
                if proxy:
                    light(w, path, seq, state.t_ns)
                seq += 1
            p = PhysicalInputs.from_state(state)
            for d in devices:
                if pair := d.sample(state, p):
                    ideal, row = pair
                    scheduler.sensor(row)
                    monitor.inbox.queue(row)
                    w.add(device_path(d.spec, True), ideal)
                    w.add(device_path(d.spec), row)
                    counts[d.spec.id] += int(not row["valid"])
            monitor.tick(w, panel)
        for record in scheduler.records():
            w.add(EVENTS, record)
        for name in w.files:
            w.flush(name)
    elapsed = time.perf_counter() - start
    (path / "quality").mkdir()
    save(
        path / "quality/summary.json",
        dict(
            dropouts=counts,
            elapsed_s=elapsed,
            rtf=duration / elapsed,
            samples_hz={d.spec.id: d.seq / duration for d in devices},
            rss_bytes=psutil.Process().memory_info().rss,
            peak_working_set_bytes=getattr(
                psutil.Process().memory_info(), "peak_wset", None
            ),
            event_count=len(c.events),
            aircraft_rows=duration * 100,
            throughput_samples_s=sum(d.seq for d in devices) / elapsed,
        ),
    )
    return dict(
        schema_version=1,
        run_id=c.run_id,
        experiment_id=c.experiment_id,
        scenario=c.scenario.model_dump(),
        sensor_profile_id=digest(c.suite.model_dump()),
        aircraft_profile_id="AT1_v1",
        streams={
            name: dict(
                model=sch.metadata[b"model"].decode(),
                units=META["units"],
                clock="simulation",
                fidelity="F1",
            )
            for name, sch in w.schemas.items()
        },
        mounts=c.suite.model_dump()["mounts"],
        camera=c.camera.model_dump() if c.camera else None,
        audio=dict(
            model="panel_proxy_v1",
            clock="simulation",
            units="normalized PCM16",
            fidelity="F1",
            rate_hz=16000,
        )
        if c.proxies
        else None,
        config_hash=digest(c.model_dump()),
        fidelity="F1",
        synthetic=True,
        outcome="stable_completed",
        assumptions="docs/model-cards.md and docs/sensor-models.md",
        seed_tree=dict(
            seed=c.seed,
            index=c.index,
            streams=["sensor/" + d.spec.id for d in devices],
            algorithm="SeedSequence/sha256-128le/PCG64",
        ),
        utc=datetime.now(timezone.utc).isoformat(),
        properties=PROPERTIES,
        provenance=provenance(),
        files={
            p.relative_to(path).as_posix(): file_stats(p)
            for p in path.rglob("*")
            if p.is_file() and p.name != "status.json"
        },
    )


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def verify_flight(c, path, m):
    require(
        m["config_hash"] == digest(c.model_dump())
        and m["run_id"] == c.run_id
        and m["schema_version"] == 1
        and m["experiment_id"] == c.experiment_id
        and m["outcome"] == "stable_completed"
        and m["scenario"] == c.scenario.model_dump()
        and m["synthetic"]
        and m["fidelity"] == "F1",
        "invalid provenance",
    )
    expected = schemas(c)
    files = set(expected) | {LOG, "resolved_config.json", "quality/summary.json"}
    if c.camera:
        files.update(
            filename(i) for i in range(c.camera.sample_hz * c.simulation.duration_s)
        )
    if c.proxies:
        files.add(AUDIO)
    require(set(m["files"]) == files, "missing or unexpected stream")
    actual = {p.relative_to(path).as_posix() for p in path.rglob("*") if p.is_file()}
    require(actual == files | {"manifest.json", "status.json"}, "unexpected files")
    if "streams" in m:
        require(
            set(m["streams"]) == set(expected)
            and m["sensor_profile_id"] == digest(c.suite.model_dump())
            and m["mounts"] == c.suite.model_dump()["mounts"],
            "stream inventory",
        )
    for name in files:
        item = path / name
        require(
            item.is_file() and item.resolve().is_relative_to(path.resolve()),
            "missing " + name,
        )
        require(file_stats(item) == m["files"][name], "integrity " + name)
        if name in expected:
            require(
                pq.read_schema(item).equals(expected[name], check_metadata=True),
                "schema " + name,
            )
    sensors = {
        device_path(s, b): (s, b) for s in c.suite.sensors for b in [True, False]
    }
    run_id = c.run_id
    summary = read(path / "quality/summary.json")
    records = list(stream(path, EVENTS))
    for e, rec in zip(c.events, records, strict=True):
        require(
            rec
            == dict(
                family=e.family,
                scheduled_ns=e.start_s * 10**9,
                applied_ns=e.start_s * 10**9,
                end_ns=e.end_s * 10**9,
                delta=e.delta,
                unit=CATALOG[e.family][1],
                fidelity="F1",
                status="verified",
            ),
            "event mismatch",
        )
    for name in expected:
        if name == TASKS:
            verify_log(path, c, stream(path, name))
            continue
        if name in TYPES:
            verify_proxy(c, path, name, stream(path, name))
            continue
        if name == FRAMES:
            verify_frames(c, path, stream(path, name))
            continue
        if name == EVENTS:
            continue
        device, ideal = sensors.get(name, (None, False))
        hz = device.sample_hz if device else 100
        ticks = (
            i for i in range(1, c.simulation.duration_s * 100 + 1) if due(i, hz, 100)
        )
        drops = 0
        for seq, (row, i) in enumerate(zip(stream(path, name), ticks, strict=True)):
            require(row["run_id"] == run_id, "run id")
            t = i * 10**7
            nulls = {k for k, v in row.items() if v is None}
            require(
                all(math.isfinite(v) for v in row.values() if isinstance(v, float)),
                "nonfinite",
            )
            if device:
                require(
                    row["seq"] == seq
                    and row["sample_t_ns"] == t
                    and row["available_t_ns"] == t + device.params.latency_ms * 10**6,
                    "sensor clock",
                )
                require(
                    row["sensor_id"] == device.id
                    and row["frame_id"] == device.mount
                    and row["model_id"] == device.plugin + "_v1"
                    and row["schema_id"] == 1,
                    "sensor metadata",
                )
                if not ideal and row["valid"] is False:
                    require(
                        nulls == set(FIELDS[device.plugin])
                        and row["quality"] == "dropout",
                        "invalid dropout",
                    )
                    drops += 1
                    continue
                require(ideal or row["quality"] == "ok", "quality")
            else:
                require(
                    row["t_ns"] == t and row["tick"] == 2 * i and row["valid"],
                    "aircraft clock",
                )
            require(not nulls, "unexpected null")
        if device and not ideal:
            require(
                summary["dropouts"][device.id] == drops
                and summary["samples_hz"][device.id] == hz,
                "summary",
            )
    return m
