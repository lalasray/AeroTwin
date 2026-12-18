"""CPU rasterization of a frontoparallel, planar AT1 instrument panel."""

import hashlib
import math
import time

from PIL import Image, ImageDraw, ImageFont

from .clock import due

FRAMES = "observations/cameras/frames.parquet"
FRAME_TYPES = dict(
    run_id=str,
    camera_id=str,
    seq=int,
    t_ns=int,
    expected_ns=int,
    uncertainty_ns=int,
    wall_capture_ns=int,
    file=str,
    sha256=str,
    width=int,
    height=int,
    fx_px=float,
    fy_px=float,
    cx_px=float,
    cy_px=float,
    valid=bool,
    model_id=str,
)


def filename(i):
    return f"observations/cameras/panel/{i:08d}.png"


def ticks(c):
    return (
        i * 10**7
        for i in range(1, c.simulation.duration_s * 100 + 1)
        if due(i, c.camera.sample_hz, 100)
    )


def render(cfg, panel, state):
    # Optical axis +body X. Plane at cockpit x=0. Dimensions in metres.
    x, y, z = cfg.xyz_m
    f = 320 / math.tan(math.radians(cfg.fov_deg) / 2)
    scale = f / -x

    def project(u, v):
        return (round(320 + (u - y) * scale), round(240 + (v - z) * scale))

    def box(u, v, w, h):
        return (*project(u - w / 2, v - h / 2), *project(u + w / 2, v + h / 2))

    im = Image.new("RGB", (640, 480), "#121c25")
    draw = ImageDraw.Draw(im)

    def label(u, v, text, size=0.018, color="#e1ebec"):
        draw.text(
            project(u, v),
            text,
            font=ImageFont.load_default(size=max(7, int(size * scale))),
            fill=color,
            anchor="mm",
        )

    draw.rounded_rectangle(
        box(0, 0, 1.08, 0.68), radius=20, fill="#2c3946", outline="#73818b", width=2
    )
    label(-0.36, -0.275, "AT1   /   FLIGHT", 0.031)
    label(0.34, -0.275, "SI    /    AEROTWIN", 0.019, "#8bdcd5")
    for u in (-0.49, 0.49):
        for v in (-0.295, 0.295):
            draw.ellipse(box(u, v, 0.017, 0.017), fill="#0d141d", outline="#758594")
            draw.line([project(u - 0.005, v), project(u + 0.005, v)], fill="#788897")

    def gauge(u, title, value, low, high, unit, color):
        def point(a, r):
            return project(u + math.sin(a) * r, -0.038 - math.cos(a) * r)

        for r, c in ((0.164, "#70828a"), (0.16, "#101922"), (0.146, "#19252f")):
            draw.ellipse(box(u, -0.038, r * 2, r * 2), fill=c)
        for i in range(41):
            a = math.radians(-130 + 260 * i / 40)
            draw.line(
                [point(a, 0.12 if i % 5 == 0 else 0.131), point(a, 0.14)],
                fill="#d7eeee",
                width=2 if i % 5 == 0 else 1,
            )
            if i % 10 == 0:
                draw.text(
                    point(a, 0.099),
                    f"{low + (high - low) * i / 40:.0f}",
                    font=ImageFont.load_default(size=round(scale * 0.019)),
                    anchor="mm",
                    fill="#b2c9d5",
                )
        label(u, 0.035, title, 0.017)
        a = math.radians(-130 + 260 * (value - low) / (high - low))
        draw.line([point(a, -0.022), point(a, 0.122)], fill=color, width=4)
        draw.ellipse(box(u, -0.038, 0.025, 0.025), fill="#a8b6be")
        draw.rounded_rectangle(box(u, 0.166, 0.306, 0.075), radius=6, fill="#0b161f")
        label(u, 0.166, f"{value:.1f}  {unit}", 0.034, color)

    gauge(-0.34, "AIRSPEED", panel["speed_mps"], 0, 80, "m/s", "#72ddd4")
    gauge(0, "ALTITUDE", panel["altitude_m"], 840, 1000, "m", "#f4b961")
    gauge(0.34, "CLIMB", state.climb_mps, -8, 8, "m/s", "#91cafa")
    label(-0.35, 0.264, "DRIVE", 0.018)
    draw.rectangle(box(0.05, 0.264, 0.60, 0.014), fill="#101923")
    draw.rectangle(
        box(-0.25 + 0.30 * state.drive, 0.264, 0.60 * state.drive, 0.014),
        fill="#70d9ce",
    )
    label(0.42, 0.264, f"{state.drive:.0%}", 0.022)
    return im, f


def capture(c, path, state, panel, seq):
    im, f = render(c.camera, panel, state)
    wall = time.time_ns()
    name = filename(seq)
    target = path / name
    target.parent.mkdir(exist_ok=True, parents=True)
    im.save(target, compress_level=2)
    return dict(
        run_id=state.run_id,
        camera_id="panel",
        seq=seq,
        t_ns=state.t_ns,
        expected_ns=state.t_ns,
        uncertainty_ns=0,
        wall_capture_ns=wall,
        file=name,
        sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        width=640,
        height=480,
        fx_px=f,
        fy_px=f,
        cx_px=320.0,
        cy_px=240.0,
        valid=True,
        model_id="AT1_plane_v1",
    )


def verify_frames(c, path, rows):
    for i, (r, t) in enumerate(zip(rows, ticks(c), strict=True)):
        name = filename(i)
        f = 320 / math.tan(math.radians(c.camera.fov_deg) / 2)
        if (
            r["file"] != name
            or r["seq"] != i
            or r["t_ns"] != t
            or r["expected_ns"] != t
            or not r["valid"]
            or r["run_id"] != c.run_id
            or r["model_id"] != "AT1_plane_v1"
            or r["camera_id"] != "panel"
            or r["cx_px"] != 320
            or r["cy_px"] != 240
            or r["wall_capture_ns"] <= 0
            or r["fx_px"] != f
            or r["fy_px"] != f
            or r["uncertainty_ns"] != 0
            or r["sha256"] != hashlib.sha256((path / name).read_bytes()).hexdigest()
        ):
            raise ValueError("camera metadata")
        with Image.open(path / name) as im:
            if (
                im.size != (640, 480)
                or im.size != (r["width"], r["height"])
                or im.mode != "RGB"
                or im.format != "PNG"
            ):
                raise ValueError("camera dimensions")
            im.load()
