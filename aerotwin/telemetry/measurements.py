"""Export virtual device readings alongside an existing Studio capture."""

import argparse
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from aerotwin.capture import incident as fg
from aerotwin.capture import rgb_stream
from aerotwin.crew import wearables
from aerotwin.paths import CONFIG_DIR, WEB
from aerotwin.telemetry import instrument_model as model
from aerotwin.telemetry.sensors import FOOT_M

CONFIG = CONFIG_DIR / "instruments.json"
AXES = [f"accel_{a}_mps2" for a in "xyz"] + [f"gyro_{a}_radps" for a in "xyz"]
STAMP = ("sim_ms", "elapsed_ms", "event_ms")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def numbers(rows, fields):
    return np.array(
        [
            [r.get(k) if r.get(k) not in ("", None) else np.nan for k in fields]
            for r in rows
        ],
        dtype=float,
    )


def cells(values):
    return [f"{v:.9g}" if np.isfinite(v) else "" for v in values]


def traces(clean, measured):
    """Display copies only. Preserve failed samples as gaps in the plots."""
    data = np.stack((clean.T, measured.T), axis=1)
    return np.where(np.isfinite(data), np.round(data, 6), None).tolist()


def write_signals(path, t, origin, epoch, fields, values):
    with path.open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([*STAMP, *fields])
        for ms, row in zip(t, values, strict=True):
            writer.writerow([ms, ms - origin, ms - epoch, *cells(row)])


def excitation(dest, samples, t, grid, info, cfg):
    def interp(field):
        return model.interpolate(
            t, numbers(samples, [field])[:, 0], grid, cfg["max_interpolation_ms"]
        )

    speed = interp("gs") * fg.KT
    if info["native"]:
        if any("main-wow" in s for s in samples):
            contact = numbers(samples, ["main-wow"])[:, 0]
            n1 = np.column_stack([interp("n1-left"), interp("n1-right")])
            clock = t
            max_age = cfg["max_interpolation_ms"]
            source = "FlightGear clock, main gear WOW and N1"
        else:
            # Older Studio recordings only logged these inputs in the property snapshots.
            with (dest / "readings.csv").open(encoding="utf-8-sig", newline="") as f:
                rows = csv.DictReader(f)
                keys = [
                    "sim_ms",
                    "/gear/gear[1]/wow",
                    "/gear/gear[2]/wow",
                    "/engines/engine/n1",
                    "/engines/engine[1]/n1",
                ]
                data = numbers(rows, keys)
            clock = data[:, 0]
            contact = np.max(data[:, 1:3], axis=1)
            max_age = 1500
            n1 = model.interpolate(clock, data[:, 3:], grid, max_age)
            source = "FlightGear readings.csv, main gear WOW and N1"
        # Contact is discrete. Never ramp between airborne and on-ground flags.
        index = np.searchsorted(clock, grid, side="right") - 1
        wheels = np.where(
            (index >= 0) & (grid - clock[index] <= max_age), contact[index], np.nan
        )
    else:
        # The underlying FDM and its engine/gear properties do not drive scripted motion.
        clearance = interp("alt-ft") * FOOT_M - info["field"]["elevation"]
        height = 3.2 if info["requested"]["aircraft"] == "A320-200-CFM" else 5.5
        wheels = np.where(
            np.isfinite(clearance), (clearance <= height + 0.1).astype(float), np.nan
        )
        n1 = np.full((len(grid), 2), np.nan)
        source = "Driven reference height above runway, no engine tones"
    return speed, wheels, n1, interp("turbulence"), source


def wrist_reference(dest, samples, t, grid, gap, shake):
    rows = read(dest / "wrist-imu.csv")
    for role, pilot in wearables.ROLES.items():
        for side in ("left", "right"):
            band = [
                r
                for r in rows
                if r["pilot"] == pilot
                and r["wrist"] == side
                and t[0] <= int(r["sim_ms"]) <= t[-1]
            ]
            if not np.array_equal([int(r["sim_ms"]) for r in band], t):
                raise ValueError("Wrist timestamps differ from the aircraft clock")
            reference = numbers(band, AXES)
            reference[numbers(band, ["valid"])[:, 0] != 1] = np.nan
            key = role + "-" + side[0] + "f"
            yaw, pitch = np.deg2rad(numbers(samples, [key + "-yaw", key + "-pitch"])).T
            angles = model.interpolate(
                t, np.unwrap(np.column_stack((yaw, pitch)), axis=0), grid, gap
            )
            axes = wearables.rotation(*np.rad2deg(angles).T).swapaxes(1, 2)
            local = np.column_stack(
                [wearables.rotate(axes, v) for v in np.hsplit(shake, 2)]
            )
            yield pilot + "-" + side, model.interpolate(t, reference, grid, gap), local


def export_imus(dest, out, info, origin, samples, t, grid, rows, cfg, seed, preview):
    gap = cfg["max_interpolation_ms"]
    speed, wheels, n1, turbulence, source = excitation(
        dest, samples, t, grid, info, cfg
    )
    shake = model.vibration(
        grid, speed, wheels, n1, cfg["vibration"], seed, np.nan_to_num(turbulence)
    )
    write_signals(
        out / "vibration.csv",
        grid,
        origin,
        info["epoch"],
        [
            "ground_speed_mps",
            "on_ground",
            "n1_left_pct",
            "n1_right_pct",
            "turbulence_norm",
            *AXES,
        ],
        np.column_stack((speed, wheels, n1, turbulence, shake)),
    )
    reference = numbers(rows, AXES)
    reference[numbers(rows, ["imu_valid"])[:, 0] != 1] = np.nan

    def devices():
        yield "cockpit", model.interpolate(t, reference, grid, gap), shake
        if info.get("crew"):
            yield from wrist_reference(
                dest,
                samples,
                t,
                grid,
                gap,
                shake * cfg["vibration"]["wrist_transmission"],
            )

    preview["devices"] = {}
    preview["wheels"] = np.where(np.isfinite(wheels), wheels, None).tolist()
    counts = {}
    with (out / "imu.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow([*STAMP, "device", "valid", "clipped", *AXES])
        for device, clean, vibration in devices():
            values, clipped = model.imu(
                grid, clean, vibration, cfg, model.stream(seed, device)
            )
            valid = np.isfinite(values).all(axis=1)
            preview["devices"][device] = traces(clean, values)
            counts[device] = {"valid": int(valid.sum()), "clipped": int(clipped.sum())}
            for i, ms in enumerate(grid):
                w.writerow(
                    [
                        ms,
                        ms - origin,
                        ms - info["epoch"],
                        device,
                        int(valid[i]),
                        int(clipped[i]),
                        *cells(values[i]),
                    ]
                )
    return {"excitation": source, "samples_per_device": len(grid), "imu": counts}


def pressure(out, origin, epoch, t, rows, cfg, seed, preview):
    grid = np.arange(epoch, t[-1] + 1, 1000 // cfg["pressure_hz"])
    fields = ["ambient_pa", "cabin_pa"]
    values = numbers(rows, fields)
    values[values <= 0] = np.nan
    values[numbers(rows, ["cabin_valid"])[:, 0] != 1, 1] = np.nan
    signals = model.interpolate(t, values, grid, cfg["max_interpolation_ms"])
    reference = signals.copy()
    for j, k in enumerate(fields):
        signals[:, j] = model.scalar(
            grid,
            signals[:, j],
            cfg["pressure"],
            model.stream(seed, k),
            cfg["max_interpolation_ms"],
        )
    preview["pressure"] = traces(reference, signals)
    write_signals(
        out / "pressure.csv",
        grid,
        origin,
        epoch,
        [*fields, "differential_pa"],
        np.column_stack((signals, signals[:, 1] - signals[:, 0])),
    )


def probes(dest, out, origin, epoch, cfg, seed):
    # Preserve the native property cadence. No interpolation through instrument faults.
    rows = read(dest / "sensors.csv")
    t = np.array([int(r["elapsed_ms"]) + origin for r in rows])
    fields = {
        k: kind
        for k in rows[0]
        for prefix, kind in (
            ("total_", "pressure"),
            ("static_", "pressure"),
            ("cas_", "airspeed"),
            ("aoa_", "angle"),
            ("ac_", "voltage"),
            ("dc_", "voltage"),
        )
        if k.startswith(prefix)
    }
    values = numbers(rows, fields)
    for j, (name, kind) in enumerate(fields.items()):
        values[:, j] = model.scalar(
            t, values[:, j], cfg[kind], model.stream(seed, name), 1500
        )
    write_signals(out / "probes.csv", t, origin, epoch, fields, values)


def gaze(dest, out, cfg, seed):
    rows = read(dest / "gaze.csv")
    with (out / "gaze.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow([*STAMP, "pilot", "valid", "ray_x", "ray_y", "ray_z"])
        for pilot in wearables.ROLES.values():
            eye = [r for r in rows if r["pilot"] == pilot]
            t = np.array([int(r["sim_ms"]) for r in eye])
            rays = numbers(eye, ["ray_x", "ray_y", "ray_z"])
            rays[numbers(eye, ["valid"])[:, 0] != 1] = np.nan
            measured = model.gaze(t, rays, cfg["gaze"], model.stream(seed, pilot))
            for r, v in zip(eye, measured, strict=True):
                w.writerow(
                    [
                        *(r[k] for k in STAMP),
                        pilot,
                        int(np.all(np.isfinite(v))),
                        *cells(v),
                    ]
                )


def validate(cfg):
    def check(value, template):
        if isinstance(template, dict):
            if not isinstance(value, dict) or set(value) != set(template):
                raise ValueError("Unexpected instrument profile fields")
            for k in value:
                check(value[k], template[k])
        elif isinstance(template, list):
            if not isinstance(value, list) or len(value) != len(template):
                raise ValueError("Expected one vibration level per axis")
            for n in value:
                check(n, 0)
        elif type(value) not in (float, int) or not np.isfinite(value) or value < 0:
            raise ValueError("Expected a finite nonnegative instrument parameter")

    check(cfg, json.loads(CONFIG.read_bytes()))
    for name in ("imu_hz", "pressure_hz"):
        hz = cfg[name]
        if type(hz) is not int or hz <= 0 or 1000 % hz:
            raise ValueError("Rates must divide the millisecond clock")
    for name in ("pressure", "airspeed", "voltage", "angle"):
        if min(cfg[name]["step"], cfg[name]["lag_s"]) <= 0:
            raise ValueError("Expected positive quantization step and time constant")
    imu = cfg["imu"]
    if (
        cfg["schema"] != 1
        or cfg["max_interpolation_ms"] <= 0
        or type(imu["bits"]) is not int
        or not 2 <= imu["bits"] <= 24
        or min(imu["accel_range_mps2"], imu["gyro_range_radps"], imu["bandwidth_hz"])
        <= 0
        or cfg["imu_hz"] / 2
        <= max(
            cfg["imu"]["bandwidth_hz"],
            1.15 * cfg["vibration"]["engine_full_hz"],
            cfg["vibration"]["runway_hz"],
        )
    ):
        raise ValueError("Invalid instrument settings or insufficient IMU sample rate")


def export(dest, summary, seed=None, config_path=CONFIG):
    """Require the verified source hashes. Commit a complete new folder atomically."""
    cfg = json.loads(config_path.read_bytes())
    validate(cfg)
    if seed is not None and type(seed) is not int:
        raise ValueError("Expected integer seed")
    folder = dest / ("measurements" if seed is None else f"measurements-{seed}")
    hashes = summary["hashes"]

    def verify(name):
        if name not in hashes or fg.sha(dest / name) != hashes[name]:
            raise ValueError(f"Unverified instrument input: {name}")

    verify("info.json")
    info = json.loads((dest / "info.json").read_bytes())
    sources = ["info.json", "clock.txt", "sensors.csv"]
    if info["native"]:
        sources.extend(["motion-sensors.csv", "readings.csv"])
    if info.get("crew"):
        sources.extend(["wrist-imu.csv", "gaze.csv"])
    for name in sources[1:]:
        verify(name)
    epoch = info["epoch"]
    origin = summary["origin_ms"]
    samples = [
        s
        for _, s in rgb_stream.parse_clock(dest / "clock.txt")
        if epoch <= s["now"] <= epoch + info["duration_ms"]
    ]
    rows = read(dest / ("motion-sensors.csv" if info["native"] else "sensors.csv"))
    t = np.array([s["now"] for s in samples])
    if (
        len(t) < 2
        or not np.array_equal(t, [int(r["sim_ms"]) for r in rows])
        or not np.array_equal(t - origin, [int(r["elapsed_ms"]) for r in rows])
        or info["plan"] != summary["plan"]
        or epoch != summary["epoch_ms"]
    ):
        raise ValueError("Motion timestamps differ from the aircraft clock")
    grid = np.arange(epoch, t[-1] + 1, 1000 // cfg["imu_hz"])
    if seed is None:
        seed = summary["plan"]
    with TemporaryDirectory(dir=dest) as tmp:
        out = Path(tmp) / "signals"
        out.mkdir()
        preview = {
            "hz": cfg["imu_hz"],
            "baroHz": cfg["pressure_hz"],
            "offset": epoch - origin,
        }
        stats = export_imus(
            dest, out, info, origin, samples, t, grid, rows, cfg, seed, preview
        )
        pressure(out, origin, epoch, t, rows, cfg, seed, preview)
        if info["native"]:
            probes(dest, out, origin, epoch, cfg, seed)
        if info.get("crew"):
            gaze(dest, out, cfg, seed)
        template = WEB / "signals.html"
        extras = "".join(
            f'<a href="{name}.csv">{name.title()}</a> · '
            for name in ("probes", "gaze")
            if (out / f"{name}.csv").exists()
        )
        page = (
            template.read_text(encoding="utf8")
            .replace(
                "/*SIGNALS*/",
                json.dumps(preview, allow_nan=False, separators=(",", ":")),
            )
            .replace("<!--EXTRAS-->", extras)
        )
        (out / "signals.html").write_text(page, encoding="utf8", newline="\n")
        meta = {
            "kind": "Synthetic instrument measurements with assumed vibration and device parameters.",
            "plan": summary["plan"],
            "seed": seed,
            "config": cfg,
            "numpy": np.__version__,
            "sim_at_video_zero_ms": origin,
            "sim_at_event_zero_ms": epoch,
            "source_median_interval_ms": float(np.median(np.diff(t))),
            "sources": {name: hashes[name] for name in sources},
            "implementation": {
                p.name: fg.sha(p)
                for p in (
                    Path(__file__),
                    Path(model.__file__),
                    Path(wearables.__file__),
                    template,
                )
            },
            "files": {p.name: fg.sha(p) for p in sorted(out.iterdir())},
            **stats,
        }
        fg.save(out / "model.json", meta)
        if folder.exists():
            for p in out.iterdir():
                if not (folder / p.name).is_file() or fg.sha(p) != fg.sha(
                    folder / p.name
                ):
                    raise FileExistsError(
                        "Measurements already exist. Use a fresh --seed."
                    )
        else:
            out.rename(folder)
    return {
        "folder": folder.name,
        "imu_hz": cfg["imu_hz"],
        "imu": stats["imu"],
        "model_sha256": fg.sha(folder / "model.json"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--config", type=Path, default=CONFIG)
    args = parser.parse_args()
    summary = json.loads((args.recording / "capture.json").read_bytes())
    result = export(args.recording, summary, args.seed, args.config)
    print(args.recording / result["folder"])


if __name__ == "__main__":
    main()
