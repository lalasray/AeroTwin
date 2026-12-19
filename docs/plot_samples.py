"""Build README plots from the checked-in FlightGear samples with Python 3.12."""

import argparse
import csv
import json
import math
from html import escape
from itertools import groupby
from pathlib import Path

DOCS = Path(__file__).resolve().parent
DATA = DOCS / "examples"
INK, MUTED, GRID = "#102b43", "#486176", "#d9e5ec"
TEAL, ORANGE, BLUE = "#00766e", "#c04b14", "#3057b0"


def rows(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class Figure:
    def __init__(self, height, title, desc):
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="{height}" viewBox="0 0 1080 {height}" role="img">',
            f"<title>{escape(title)}</title><desc>{escape(desc)}</desc>",
            f'<rect width="1080" height="{height}" rx="16" fill="#f8fbfd"/>',
            '<g font-family="Arial, Helvetica, sans-serif" font-size="18">',
        ]
        self.text(32, 43, title, size=26, bold=True)

    def text(self, x, y, value, color=INK, anchor="start", size=18, bold=False):
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" text-anchor="{anchor}" '
            f'font-size="{size}" font-weight="{700 if bold else 400}">{escape(str(value))}</text>'
        )

    def line(self, x, y, x2, y2, color=GRID, width=1, dash="none"):
        self.parts.append(
            f'<path d="M{x:.1f},{y:.1f} L{x2:.1f},{y2:.1f}" fill="none" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>'
        )

    def legend(self, x, y, label, color, dash="none"):
        self.line(x, y - 6, x + 30, y - 6, color, 4, dash)
        self.text(x + 38, y, label, color, bold=True)

    def marker(self, x, y, color):
        self.parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" stroke="white" stroke-width="2" fill="{color}"/>'
        )

    def svg(self):
        return "\n".join([*self.parts, "</g></svg>", ""])


class Plot:
    def __init__(self, fig, bounds, time_range, value_range, xticks, yticks):
        self.fig = fig
        left, top, right, bottom = bounds
        self.t0, self.t1 = time_range
        self.y0, self.y1 = value_range
        self.x = lambda t: left + (t - self.t0) * (right - left) / (self.t1 - self.t0)
        self.y = lambda y: bottom - (y - self.y0) * (bottom - top) / (self.y1 - self.y0)
        for y in yticks:
            fig.line(left, self.y(y), right, self.y(y))
            fig.text(left - 12, self.y(y) + 6, y, MUTED, "end")
        for t in xticks:
            fig.line(self.x(t), bottom, self.x(t), bottom + 5, MUTED)
            fig.text(self.x(t), bottom + 26, f"{t} s", MUTED, "middle")

    def trace(self, points, color, dash="none", step=False):
        commands = []
        prev = None
        for t, value in points:
            if value is None:
                prev = None
                continue
            if not (self.t0 <= t <= self.t1 and self.y0 <= value <= self.y1):
                raise ValueError(f"Plot bounds exclude sample at {t}s")
            x, y = self.x(t), self.y(value)
            if prev is not None and step:
                commands.append(f"L{x:.2f},{prev:.2f}")
            commands.append(f"{'M' if prev is None else 'L'}{x:.2f},{y:.2f}")
            prev = y
        self.fig.parts.append(
            f'<path d="{" ".join(commands)}" fill="none" stroke="{color}" stroke-width="3.5" '
            f'stroke-linejoin="round" stroke-dasharray="{dash}"/>'
        )


def roll_samples(name):
    timeline = json.loads((DATA / "a320/timeline.json").read_bytes())
    start, stop = timeline[1][0], timeline[-1][0]
    return [
        ((int(r["elapsed_ms"]) - start) / 1000, r)
        for r in rows("a320/" + name)
        if start <= int(r["elapsed_ms"]) <= stop
    ]


def departure():
    fig = Figure(
        656,
        "A320   /   Two airspeed discrepancies",
        "FlightGear departure. The right display rises above its source twice. "
        "The lower plots show forward specific force and cabin and outside pressure.",
    )
    fig.text(32, 79, "Airspeed  ·  kt", MUTED, bold=True)
    fig.legend(574, 79, "Right display", ORANGE)
    fig.legend(790, 79, "Source speed", TEAL, "9 5")
    air = Plot(
        fig,
        (83, 100, 1042, 311),
        (38, 61),
        (192, 228),
        [38, 42, 46, 50, 54, 58, 61],
        [195, 200, 205, 210, 215, 220, 225],
    )
    points = [
        (
            int(r["event_ms"]) / 1000,
            float(r["right-raw"]),
            float(r["right-shown"]) if float(r["right-valid"]) else None,
        )
        for r in rows("a320/alignment.csv")
    ]
    air.trace([(t, y) for t, _, y in points], ORANGE)
    air.trace([(t, x) for t, x, _ in points], TEAL, "9 5")
    for affected, group in groupby(points, lambda p: p[2] is not None and p[2] > p[1]):
        if affected:
            t, x, y = max(group, key=lambda p: p[2] - p[1])
            fig.marker(air.x(t), air.y(y), ORANGE)
            fig.text(
                air.x(t), air.y(y) - 17, f"+{y - x:.1f} kt", ORANGE, "middle", 21, True
            )

    fig.line(32, 360, 1048, 360)
    fig.text(32, 398, "Forward specific force  ·  m/s²", bold=True, size=21)
    fig.text(551, 398, "Pressure  ·  hPa", bold=True, size=21)
    fig.legend(757, 398, "Cabin", TEAL)
    fig.legend(887, 398, "Outside", BLUE, "9 5")
    samples = roll_samples("sensors.csv")
    ticks = [0, 15, 30, 45, 60]
    imu = Plot(fig, (83, 428, 501, 565), (0, 68), (0, 4), ticks, range(5))
    imu.trace([(t, float(r["accel_x_mps2"])) for t, r in samples], BLUE)
    pressure = Plot(
        fig, (613, 428, 1042, 565), (0, 68), (920, 1020), ticks, range(920, 1021, 20)
    )
    pressure.trace(
        [
            (t, float(r["cabin_pa"]) / 100 if float(r["cabin_valid"]) else None)
            for t, r in samples
        ],
        TEAL,
    )
    pressure.trace([(t, float(r["ambient_pa"]) / 100) for t, r in samples], BLUE, "9 5")
    fig.text(32, 632, "FlightGear  /  Honolulu departure", MUTED)
    fig.text(1048, 632, "Time since roll trigger", MUTED, "end")
    return fig.svg()


def encounter():
    return separation("encounter/live-tracks.csv", "Converging tracks")


def sfo():
    return separation("sfo/live-tracks.csv", "San Francisco approach")


def separation(source, label):
    fig = Figure(
        365,
        "Three-aircraft encounter   /   Distance between B and C",
        "FlightGear positions in three dimensions. A and B detected a conflict first, "
        "then C. The encounter stopped at the model contact boundary.",
    )
    fig.text(32, 80, "Distance between model origins  ·  m", MUTED, bold=True)
    series = []
    detections = {}
    records = rows(source)
    for ms, group in groupby(records, lambda r: int(r["event_ms"])):
        pos = {}
        for r in group:
            pos[r["participant"]] = tuple(
                float(r[k]) for k in ("forward_m", "left_m", "up_m")
            )
            if r["detected_ms"]:
                detections.setdefault(r["participant"], float(r["detected_ms"]) / 1000)
        series.append((ms / 1000, math.dist(pos["B"], pos["C"])))
    plot = Plot(
        fig,
        (92, 102, 1042, 274),
        (0, 25),
        (0, 4600),
        [0, 5, 10, 15, 20, 25],
        range(0, 4001, 1000),
    )
    plot.trace(series, TEAL)
    if detections["A"] != detections["B"]:
        raise ValueError("A and B no longer share a detection time")
    for actor, who, offset, anchor in [
        ("A", "A and B", -12, "end"),
        ("C", "C", 12, "start"),
    ]:
        t = detections[actor]
        distance = dict(series)[t]
        x, y = plot.x(t), plot.y(distance)
        fig.line(x, 97, x, y, BLUE, 1.7, "5 4")
        fig.marker(x, y, BLUE)
        fig.text(
            x + offset,
            114,
            f"{who} detect{'s' if actor == 'C' else ''} conflict",
            BLUE,
            anchor,
            18,
            True,
        )
        fig.text(x + offset, 136, f"{t:.1f} s", BLUE, anchor)
    end, distance = series[-1]
    x, y = plot.x(end), plot.y(distance)
    fig.line(x, 187, x, y, ORANGE, 1.7, "5 4")
    fig.marker(x, y, ORANGE)
    fig.text(x - 12, 180, "Modeled contact", ORANGE, "end", 18, True)
    fig.text(x - 12, 203, f"{end:.3f} s  ·  {distance:.1f} m", ORANGE, "end")
    fig.text(32, 341, f"FlightGear  /  {label}", MUTED)
    fig.text(1048, 341, "Time since encounter trigger", MUTED, "end")
    return fig.svg()


def controls():
    fig = Figure(
        340,
        "A320   /   Cockpit controls",
        "Normalized throttle command and gear-down switch on the Honolulu departure.",
    )
    fig.legend(33, 81, "Engine 1 throttle", TEAL)
    fig.legend(277, 81, "Gear-down switch", BLUE, "9 5")
    plot = Plot(
        fig, (83, 102, 1042, 250), (0, 68), (-0.05, 1.05), range(0, 61, 10), [0, 0.5, 1]
    )
    data = roll_samples("controls.csv")
    plot.trace(
        [(t, float(r["/controls/engines/engine/throttle"])) for t, r in data], TEAL
    )
    plot.trace(
        [(t, float(r["/controls/gear/gear-down"])) for t, r in data],
        BLUE,
        "9 5",
        step=True,
    )
    fig.text(32, 316, "Normalized command  /  Switch on = 1", MUTED)
    fig.text(1048, 316, "Time since roll trigger", MUTED, "end")
    return fig.svg()


def crew():
    fig = Figure(
        720,
        "A320   /   What the crew saw and how they moved",
        "The right airspeed display rose above the source twice. Colored bands show "
        "simulated gaze targets. Two close-ups show modeled 200 Hz wrist gyroscopes with noise.",
    )
    fig.text(32, 87, "Right display minus source  ·  kt", bold=True, size=21)
    fig.text(1048, 87, "Seconds after the roll trigger", MUTED, "end")
    ticks = [30, 35, 40, 45, 50, 55, 60]
    air = Plot(fig, (160, 115, 1035, 247), (30, 61), (-1, 27), ticks, [0, 10, 20])
    diff = [
        (
            int(r["event_ms"]) / 1000,
            float(r["right-shown"]) - float(r["right-raw"])
            if float(r["right-valid"])
            else None,
        )
        for r in rows("crew/alignment.csv")
    ]
    air.trace(diff, ORANGE)
    for affected, group in groupby(diff, lambda p: p[1] is not None and p[1] > 0):
        if affected:
            t, y = max(group, key=lambda p: p[1])
            fig.marker(air.x(t), air.y(y), ORANGE)
            fig.text(
                air.x(t), air.y(y) - 14, f"+{y:.1f} kt", ORANGE, "middle", 20, True
            )

    colors = {
        "left PFD": BLUE,
        "right PFD": TEAL,
        "forward": "#9cadd0",
        "centre instruments": "#774590",
        "gear selector": ORANGE,
    }
    fig.text(32, 319, "Gaze target", bold=True, size=21)
    for x, (label, color) in zip(
        (202, 345, 504, 647, 872), colors.items(), strict=True
    ):
        fig.line(x, 313, x + 19, 313, color, 12)
        fig.text(x + 29, 319, label)
    gaze = rows("crew/gaze.csv")
    for i, (role, title) in enumerate(
        (("captain", "Captain"), ("first-officer", "First officer"))
    ):
        y = 359 + i * 41
        fig.text(32, y + 6, title, bold=True)
        fig.line(160, y, 1035, y, GRID, 28)
        data = [r for r in gaze if r["pilot"] == role]
        times = [int(r["event_ms"]) for r in data]
        if times != list(range(30000, 61001, 25)):
            raise ValueError(f"Unexpected gaze timing for {role}")
        for key, group in groupby(
            data, lambda r: r["target"] if r["valid"] == "1" else None
        ):
            block = list(group)
            if key:
                left = air.x(int(block[0]["event_ms"]) / 1000)
                right = air.x(min(61, (int(block[-1]["event_ms"]) + 25) / 1000))
                fig.line(left, y, right, y, colors[key], 28)
    fig.text(
        32,
        450,
        "PFD = primary flight display. Gray gaps indicate modeled blinks.",
        MUTED,
    )
    fig.line(32, 471, 1048, 471)
    fig.text(
        32,
        509,
        "Wrist angular speed  ·  200 Hz with modeled noise  ·  rad/s",
        bold=True,
        size=21,
    )
    fig.legend(660, 509, "Left wrist", TEAL)
    fig.legend(838, 509, "Right wrist", BLUE, "8 4")
    imu = rows("crew/modeled-wrist-imu.csv")
    for role, label, x, t0, top, yticks in (
        ("first-officer", "First officer   /   Gear selection", 79, 30, 2.5, [0, 1, 2]),
        ("captain", "Captain   /   First cross-check", 607, 39, 0.8, [0, 0.4, 0.8]),
    ):
        fig.text(x, 546, label, bold=True)
        plot = Plot(
            fig,
            (x, 566, x + 426, 661),
            (t0, t0 + 5),
            (0, top),
            range(t0, t0 + 6),
            yticks,
        )
        for side, color, dash in (("left", TEAL, "none"), ("right", BLUE, "8 4")):
            samples = [r for r in imu if r["device"] == f"{role}-{side}"]
            times = [int(r["event_ms"]) for r in samples]
            if times != list(range(t0 * 1000, (t0 + 5) * 1000 + 1, 5)):
                raise ValueError(f"Incomplete 200 Hz wrist trace for {role}-{side}")
            points = []
            for ms, row in zip(times, samples, strict=True):
                omega = (
                    math.hypot(*(float(row[f"gyro_{k}_radps"]) for k in "xyz"))
                    if row["valid"] == "1"
                    else None
                )
                points.append((ms / 1000, omega))
            plot.trace(points, color, dash)
    return fig.svg()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if committed plots differ"
    )
    args = parser.parse_args()
    for render in (departure, encounter, sfo, controls, crew):
        target = DOCS / "images" / (render.__name__ + "-plot.svg")
        svg = render()
        if args.check:
            if target.read_text(encoding="utf8") != svg:
                raise SystemExit(f"Stale plot: {target.name}")
        else:
            target.write_text(svg, encoding="utf8", newline="\n")
