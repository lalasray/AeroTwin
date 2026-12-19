"""Window-only four-view capture. The recorder never falls back to desktop video."""

import bisect
import ctypes
import hashlib
import json
import time
from ctypes import wintypes


def client(pid, width=1600):
    user = ctypes.windll.user32
    user.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    matches = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd, _):
        handle = wintypes.HWND(hwnd)
        owner = wintypes.DWORD()
        user.GetWindowThreadProcessId(handle, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(handle):
            rect = wintypes.RECT()
            user.GetClientRect(handle, ctypes.byref(rect))
            if (rect.right, rect.bottom) == (width, 900):
                screen = wintypes.POINT()
                user.ClientToScreen(handle, ctypes.byref(screen))
                if (
                    ctypes.windll.dwmapi.DwmGetWindowAttribute(
                        handle, 9, ctypes.byref(rect), ctypes.sizeof(rect)
                    )
                    == 0
                ):
                    matches.append((hwnd, screen.x - rect.left, screen.y - rect.top))
        return True

    user.EnumWindows(visit, 0)
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one FlightGear {width} × 900 client window")
    return matches[0]


class Camera:
    def __init__(self, pid, dest, width=1600):
        import cv2
        from windows_capture import WindowsCapture

        hwnd, x, y = client(pid, width)
        self.frames = []
        self.errors = []
        self.dest = dest
        self.last = 0
        self.capture = WindowsCapture(cursor_capture=False, window_hwnd=hwnd)
        self.delta = time.time_ns() - time.perf_counter_ns()

        @self.capture.event
        def on_closed():
            pass

        @self.capture.event
        def on_frame_arrived(frame, control):
            try:
                qpc = frame.timespan * 100
                wall = qpc + self.delta
                if abs(time.time_ns() - wall) > 2_000_000_000:
                    raise ValueError(
                        f"Unrecognized camera time base {frame.timespan} vs {time.perf_counter_ns()}"
                    )
                if qpc - self.last < 10_000_000:
                    return
                self.last = qpc
                left, top = (
                    (0, 0) if (frame.width, frame.height) == (width, 900) else (x, y)
                )
                pixels = frame.frame_buffer[top : top + 900, left : left + width]
                if pixels.shape[:2] != (900, width):
                    raise ValueError(
                        f"FlightGear capture resized to {frame.width} × {frame.height}, inset {left},{top}"
                    )
                ok, raw = cv2.imencode(".jpg", pixels, [cv2.IMWRITE_JPEG_QUALITY, 92])
                if not ok:
                    raise RuntimeError("RGB encoder failed")
                path = dest / f"rgb-{len(self.frames):07d}.jpg"
                path.write_bytes(raw)
                self.frames.append((wall, path, hashlib.sha256(raw).hexdigest()))
            except (OSError, RuntimeError, ValueError, cv2.error) as exc:
                self.errors.append(str(exc))
                control.stop()

    def __enter__(self):
        self.handle = self.capture.start_free_threaded()
        return self

    def __exit__(self, *args):
        if not self.handle.is_finished():
            self.handle.stop()
        if self.errors:
            raise RuntimeError(self.errors[0])


def parse_clock(path):
    samples = []
    for line in path.read_bytes().splitlines():
        fields = line.decode("ascii").split()
        wall = round(float(fields[0]) * 1e9)
        row = {k: float(v) for k, v in (entry.split("=", 1) for entry in fields[1:])}
        row["now"] = int(row["now"])
        if "epoch" in row:
            row["epoch"] = int(row["epoch"])
        if samples and row["now"] <= samples[-1][1]["now"]:
            continue
        if samples and wall < samples[-1][0]:
            raise ValueError("Simulator wall clock reversed")
        samples.append((wall, row))
    if not samples:
        raise ValueError("No simulator frame clock")
    return samples


def align(dest, frames, samples, epoch, duration):
    clocks = [s[0] for s in samples]
    used = set()
    with (
        (dest / "frames.jsonl").open("w", encoding="utf8") as log,
        (dest / "startup.jsonl").open("w", encoding="utf8") as pre,
    ):
        for wall, path, digest in frames:
            i = bisect.bisect_right(clocks, wall) - 1
            if i < 0 or i + 1 >= len(samples) or i in used:
                continue
            start, a = samples[i]
            end, b = samples[i + 1]
            if end - start > 250_000_000:
                continue
            used.add(i)
            name = f"{a['now']:08d}.jpg"
            path.rename(dest / name)
            data = {
                "before": a,
                "after": b,
                "wall_ns": [start, end],
                "capture_ns": wall,
                "file": name,
                "sha256": digest,
            }
            (log if a["now"] >= epoch else pre).write(
                json.dumps(data, allow_nan=False) + "\n"
            )
            if a["now"] >= epoch + duration:
                break
    if not used:
        raise ValueError(
            f"Camera and simulator clocks did not overlap. {len(frames)} captures, first clock {clocks[0]}"
        )
    for _, path, _ in frames:
        if path.exists():
            unmatched = dest / "unmatched"
            unmatched.mkdir(exist_ok=True)
            path.rename(unmatched / path.name)
    return len(used)
