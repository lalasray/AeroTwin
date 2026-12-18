"""Reconstruct sampled native FlightGear state. Keep durations on the simulator clock."""

import csv
import itertools
import math
from pathlib import Path


def parse(path: Path):
    names, kinds, samples = [], [], []
    stamp = None
    with path.open(encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            parts = line.removesuffix("\n").split("\t")
            op = parts[0]
            if (
                op == "P"
                and stamp is None
                and len(parts) == 4
                and int(parts[1]) == len(names)
            ):
                names.append(parts[3])
                kinds.append(parts[2])
            elif (
                op == "T"
                and len(parts) == 3
                and stamp is None
                and int(parts[2]) == len(names)
            ):
                stamp = int(parts[1])
                if samples and stamp <= samples[-1][0]:
                    raise ValueError("Unordered aircraft samples")
                changes = {}
            elif (
                op in ("V", "N")
                and len(parts) == (2 if op == "N" else 3)
                and stamp is not None
            ):
                i = int(parts[1])
                if not 0 <= i < len(names) or i in changes:
                    raise ValueError("Invalid change index")
                changes[i] = (
                    None
                    if op == "N"
                    else parts[2]
                    .replace("%09", "\t")
                    .replace("%0A", "\n")
                    .replace("%0D", "\r")
                    .replace("%25", "%")
                )
            elif (
                op == "E"
                and len(parts) == 2
                and stamp is not None
                and stamp == int(parts[1])
            ):
                samples.append((stamp, changes))
                stamp = None
            else:
                raise ValueError(f"Invalid property log at line {number}")
    if stamp is not None or not samples or len(names) != len(set(names)):
        raise ValueError("Incomplete or duplicated property log")
    return names, kinds, samples


def clock(ms):
    sign = "-" if ms < 0 else ""
    minute, rem = divmod(abs(ms), 60000)
    return f"{sign}{minute:02d}:{rem // 1000:02d}.{rem % 1000:03d}"


def states(count, samples):
    state = [None] * count
    for t, changes in samples:
        for i, v in changes.items():
            state[i] = v
        yield t, state


def unit(path):
    if path.endswith(("/n1", "/n2")) and path.startswith("/engines/"):
        return "%"
    if path.startswith("/sim/aerotwin/") and path.endswith(("-shown", "-raw")):
        return "kt"
    for suffix, display in [
        ("-degc", "°C"),
        ("-degf", "°F"),
        ("-inhg", "inHg"),
        ("-deg", "°"),
        ("-norm", "normalized"),
        ("-kt", "kt"),
        ("-fps", "ft/s"),
        ("-fpm", "ft/min"),
        ("-mps", "m/s"),
        ("-lbs", "lb"),
        ("-kg", "kg"),
        ("-ft", "ft"),
        ("-m", "m"),
        ("-psi", "psi"),
        ("-rad", "rad"),
        ("-ms", "ms"),
        ("-sec", "s"),
        ("-degps", "°/s"),
    ]:
        if path.endswith(suffix):
            return display
    return ""


def collect(dest, origin, epoch, stop):
    names, kinds, raw = parse(dest / "properties.txt")
    samples = [(t - origin, changes) for t, changes in raw if t <= stop]
    controls = [i for i, p in enumerate(names) if p.startswith("/controls/")]
    if (
        len(controls) < 1000
        or samples[0][0] > 0
        or samples[-1][0] < stop - origin - 2500
    ):
        raise ValueError("Missing control coverage or incomplete aircraft recording")
    if max(b[0] - a[0] for a, b in itertools.pairwise(samples)) > 3500:
        raise ValueError("Aircraft data gap over 3.5 seconds")
    keys = {p: i for i, p in enumerate(names)}

    def first(path, want):
        return next((t for t, d in samples if d.get(keys[path]) == want), None)

    start = first("/systems/acconfig/autoconfig-running", "1")
    if start is None or not 0 < start < epoch - origin:
        raise ValueError("Missing powered startup")
    for path in ["/engines/engine/running", "/engines/engine[1]/running"]:
        a, b = first(path, "0"), first(path, "1")
        if a is None or b is None or not a <= 0 < start < b < epoch - origin:
            raise ValueError("Engine transition missing")
    return {
        "names": names,
        "types": kinds,
        "units": [unit(k) for k in names],
        "samples": samples,
        "origin_ms": origin,
        "offset_ms": epoch - origin,
        "duration_ms": stop - origin,
        "control_count": len(controls),
    }


def exports(dest, data):
    names = data["names"]
    keys = [i for i, k in enumerate(names) if k.startswith("/controls/")]
    with (
        (dest / "readings.csv").open("w", newline="", encoding="utf-8-sig") as output,
        (dest / "controls.csv").open("w", newline="", encoding="utf-8-sig") as controls,
        (dest / "changes.csv").open("w", newline="", encoding="utf-8-sig") as changes,
        (dest / "dictionary.csv").open(
            "w", newline="", encoding="utf-8-sig"
        ) as dictionary,
    ):
        full, ctl, log, meta = map(csv.writer, [output, controls, changes, dictionary])
        meta.writerow(["property", "native_type", "unit_if_known"])
        meta.writerows(zip(names, data["types"], data["units"], strict=True))
        cols = ["elapsed_ms", "sim_ms"]
        full.writerow(cols + names)
        ctl.writerow(cols + [names[i] for i in keys])
        log.writerow(
            ["elapsed_ms", "clock", "property", "previous", "current", "native_type"]
        )
        previous = None
        for t, row in states(len(names), data["samples"]):
            tm = [t, t + data["origin_ms"]]
            full.writerow(tm + row)
            ctl.writerow(tm + [row[i] for i in keys])
            if previous is not None:
                for i in keys:
                    if row[i] != previous[i]:
                        log.writerow(
                            [
                                t,
                                clock(t),
                                names[i],
                                previous[i],
                                row[i],
                                data["types"][i],
                            ]
                        )
            previous = row.copy()


def selected(data, t):
    keys = {k: i for i, k in enumerate(data["names"])}
    state = {}
    for ts, d in data["samples"]:
        if ts > t:
            break
        state.update(d)

    def get(key):
        return state.get(keys.get(key))

    return get


def number(get, path, places=1):
    v = get(path)
    if v is None or not math.isfinite(float(v)):
        return "unavailable"
    return f"{float(v):.{places}f}"


def check_gear(data, liftoff):
    paths = [
        "/gear/gear/position-norm",
        "/gear/gear[1]/position-norm",
        "/gear/gear[2]/position-norm",
    ]
    lever = data["names"].index("/controls/gear/lever-cockpit")
    positions = [data["names"].index(p) for p in paths]
    selection = None
    completion = None
    for t, row in states(len(data["names"]), data["samples"]):
        if t < 0:
            continue
        if t < liftoff and (row[lever] != "3" or any(row[i] != "1" for i in positions)):
            raise ValueError("Gear state during runway roll")
        if row[lever] == "0" and selection is None:
            selection = t
        if selection is not None and row[lever] != "0":
            raise ValueError("Unstable model lever")
        up = all(row[i] is not None and float(row[i]) < 0.001 for i in positions)
        if completion is not None and not up:
            raise ValueError("Gear did not remain retracted")
        if selection is not None and up and completion is None:
            completion = t
    if completion is None or selection >= completion:
        raise ValueError("No recorded gear retraction")
    return completion


def narrative(data, summary, rows, bounds):
    shift = data["offset_ms"]
    times = data["samples"]
    events = []

    def add(t, title, body):
        events.append([t, title, body])

    def state(t):
        get = selected(data, t)
        return " ".join(
            [
                f"Engine N1 {number(get, '/engines/engine/n1')}% and {number(get, '/engines/engine[1]/n1')}%.",
                f"Fuel {number(get, '/consumables/fuel/total-fuel-kg')} kg.",
                f"Ground speed {number(get, '/velocities/groundspeed-kt')} kt.",
                f"Height {number(get, '/position/altitude-agl-ft')} ft AGL.",
            ]
        )

    def weather(t):
        g = selected(data, t)
        return " ".join(
            [
                f"Air temperature {number(g, '/environment/temperature-degc')} °C.",
                f"Pressure {number(g, '/environment/pressure-inhg', 2)} inHg.",
                f"Wind {number(g, '/environment/wind-speed-kt')} kt.",
                f"Visibility {number(g, '/environment/visibility-m', 0)} m.",
            ]
        )

    add(
        0,
        "Recording begins on the runway",
        f"The fictional A320 is at {summary['departure']} with both engines reporting stopped. "
        + state(0)
        + " "
        + weather(0),
    )
    startup = [
        (
            "/controls/electrical/switches/bat-1",
            "1",
            "Battery switch changes",
            "The first battery switch reports on.",
        ),
        (
            "/controls/apu/master",
            "1",
            "Auxiliary power selected",
            "The APU master first reports on.",
        ),
        (
            "/controls/switches/beacon",
            "1",
            "Beacon selected",
            "The aircraft model reports its beacon switch on.",
        ),
        (
            "/engines/engine/running",
            "1",
            "Engine 1 running",
            "The first engine’s running flag becomes true.",
        ),
        (
            "/engines/engine[1]/running",
            "1",
            "Engine 2 running",
            "The second engine’s running flag becomes true.",
        ),
        (
            "/systems/acconfig/autoconfig-running",
            "0",
            "Automatic setup complete",
            "The model’s configuration flag returns to idle.",
        ),
        (
            "/controls/engines/engine/throttle",
            "1",
            "Departure power requested",
            "The simulator’s normalized engine 1 input first reaches 1.",
        ),
        (
            "/controls/gear/lever-cockpit",
            "0",
            "Gear selection changes",
            "The add-on’s cockpit lever now indicates up. Position readings track the movement separately.",
        ),
    ]
    grouped = {}
    for key, want, title, body in startup:
        if key not in data["names"]:
            continue
        idx = data["names"].index(key)
        when = next((t for t, d in times if t > 0 and d.get(idx) == want), None)
        if when is not None:
            grouped.setdefault(when, []).append((title, body))
    for t, group in grouped.items():
        add(
            t,
            " · ".join(k for k, v in group),
            " ".join(v for k, v in group) + " " + state(t),
        )

    gear = summary["gear_retracted_ms"]
    add(
        gear,
        "Gear retraction confirmed",
        "The nose and both main gear position readings have reached the retracted end of their range. "
        + state(gear),
    )

    def flight(t, title, note):
        at = min(t, bounds[-1])
        r = next((r for r in reversed(rows) if r[0] <= at), None)
        if r:
            text = f"Ground speed {r[5]:.2f} m/s. Height {r[6]:.1f} m AGL. Left and right display inputs {r[1]:.2f} and {r[2]:.2f} m/s."
            add(shift + at, title, note + " " + text)

    flight(
        rows[0][0],
        "Runway acceleration",
        "The first detailed motion sample follows the recording trigger.",
    )
    flight(summary["liftoff_ms"], "Liftoff", "Main gear contact first reads zero.")
    flight(
        bounds[1],
        "Discrepancy begins",
        "The fictional left display offset begins increasing. The underlying speed measurement is unchanged by the adapter.",
    )
    flight(
        summary["first_above_5_ms"],
        "Difference exceeds 5 m/s",
        "First sampled crossing of the illustrative threshold.",
    )
    flight(
        bounds[2] + 1000,
        "Sustained difference",
        f"The measured peak across the run is {summary['peak_split_mps']:.2f} m/s.",
    )
    flight(
        bounds[3],
        "Offset starts decreasing",
        "The scripted display difference begins to close.",
    )
    flight(
        bounds[4] + 500,
        "Agreement check",
        "The applied offset has ended. Both display inputs are compared again.",
    )
    flight(
        bounds[-1],
        "End of scenario",
        "Recording ends in climb after recovery. " + weather(data["duration_ms"]),
    )
    return sorted(events)


def write_story(dest, events, data, summary):
    intro = [
        "# A320 departure and temporary airspeed disagreement",
        f"Fictional FlightGear 2024.1.8 experiment · A320-200-CFM · JSBSim · {summary['departure']}",
        f"Time zero is the first camera request at {data['origin_ms']} ms on the simulator clock. The runway trigger follows at {clock(data['offset_ms'])}.",
        "Times identify sampled changes or scheduled phase boundaries. Readings use the last available sample. The fields are native simulated indications. The display offset is synthetic.",
        f"{len(data['names'])} properties including {data['control_count']} control paths. {summary['frames']} recorded four-view images. No landing is simulated.",
    ]
    if "conditions" in summary:
        scene = summary["conditions"]
        intro.append(
            f"Planned destination {scene['planned_destination']}. No route is flown to destination. At roll the UTC clock showed {scene['gmt_at_roll']}, wind was {scene['surface_wind_mps']:.2f} m/s and visibility was {scene['visibility_m']:.0f} m. The simulation registered {scene['moving_models']} scripted background aircraft."
        )
    story = "\n\n".join(
        intro + [f"## {clock(t)}  {title}\n\n{body}" for t, title, body in events]
    )
    (dest / "scenario.md").write_text(story + "\n", encoding="utf8")

    def srt(ms):
        return "00:" + clock(ms).replace(".", ",")

    with (dest / "timeline.srt").open("w", encoding="utf8") as out:
        for i, (t, title, _) in enumerate(events):
            end = events[i + 1][0] if i + 1 < len(events) else data["duration_ms"]
            if t >= end:
                continue
            out.write(f"{i + 1}\n{srt(t)} --> {srt(end)}\n{clock(t)}  {title}\n\n")


def flight_log(dest, data, events, departure):
    keys = {key: i for i, key in enumerate(data["names"])}
    sections = [
        (
            "Position",
            [
                ("Latitude", "/position/latitude-deg", "°", 5),
                ("Longitude", "/position/longitude-deg", "°", 5),
                ("MSL", "/position/altitude-ft", " ft", 1),
                ("AGL", "/position/altitude-agl-ft", " ft", 1),
            ],
        ),
        (
            "Motion",
            [
                ("Ground speed", "/velocities/groundspeed-kt", " kt", 2),
                ("Airspeed", "/velocities/airspeed-kt", " kt", 2),
                ("Heading", "/orientation/heading-deg", "°", 1),
                ("Pitch", "/orientation/pitch-deg", "°", 2),
                ("Roll", "/orientation/roll-deg", "°", 2),
            ],
        ),
        (
            "Aircraft",
            [
                ("N1 left", "/engines/engine/n1", "%", 2),
                ("N1 right", "/engines/engine[1]/n1", "%", 2),
                ("Fuel", "/consumables/fuel/total-fuel-kg", " kg", 1),
                ("Left input", "/sim/aerotwin/left-shown", " kt", 2),
                ("Right input", "/sim/aerotwin/right-shown", " kt", 2),
            ],
        ),
        (
            "Environment",
            [
                ("Air", "/environment/temperature-degc", " °C", 1),
                ("Pressure", "/environment/pressure-inhg", " inHg", 2),
                ("Wind", "/environment/wind-speed-kt", " kt", 1),
                ("Visibility", "/environment/visibility-m", " m", 0),
            ],
        ),
    ]
    switches = {
        "Battery 1": "/controls/electrical/switches/bat-1",
        "Battery 2": "/controls/electrical/switches/bat-2",
        "APU master": "/controls/apu/master",
        "Beacon": "/controls/switches/beacon",
        "Gear-down flag": "/controls/gear/gear-down",
    }
    with (dest / "flight-log.txt").open("w", encoding="utf8") as out:
        print(
            f"AeroTwin  |  Fictional A320 departure  |  {departure}  |  FlightGear 2024.1.8",
            file=out,
        )
        print(
            "Native simulator snapshots. Negative times precede the first camera request. Switches show model commands. See controls.csv and readings.csv for the full sampled state.",
            file=out,
        )
        for t, row in states(len(keys), data["samples"]):
            label = next(
                (title for at, title, _ in reversed(events) if at <= t),
                "Before first image",
            )
            print(
                f"\n{clock(t)}  |  {label}  |  simulator {t + data['origin_ms']} ms",
                file=out,
            )
            for title, items in sections:
                fields = []
                for label, path, unit_name, digits in items:
                    v = row[keys[path]] if path in keys else None
                    fields.append(
                        label
                        + " "
                        + (
                            "unavailable"
                            if v is None
                            else f"{float(v):.{digits}f}{unit_name}"
                        )
                    )
                print(f"  {title:<12} " + "  |  ".join(fields), file=out)
            print(
                "  Switches     "
                + "  |  ".join(
                    label
                    + " "
                    + {"1": "on", "0": "off"}.get(row[keys[path]], "unavailable")
                    for label, path in switches.items()
                ),
                file=out,
            )
