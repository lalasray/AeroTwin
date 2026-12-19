"""Check in-simulator encounter state before attaching reference event captions."""

import bisect
import csv
import math

from aerotwin.capture import incident as fg

CONTACT = {-1: None, 0: "A / boundary", 12: "A / B", 13: "A / C", 23: "B / C"}


def export(dest, packets, branch, epoch):
    actors = branch["scene"]["actors"]
    result = branch["result"]
    final = packets[-1][1]
    if (
        final.get("contact-code") not in CONTACT
        or CONTACT[final["contact-code"]] != result["contact"]
        or final.get("terminal-ms") != result["end_ms"]
    ):
        raise ValueError("Live encounter termination differs from reference")
    reference = branch["frames"]
    times = [f[0] for f in reference]
    for i, expected in enumerate(result["detected_ms"]):
        if final[f"agent{i}-detected"] != (-1 if expected is None else expected):
            raise ValueError("Live detection differs from reference")
    path = dest / "live-tracks.csv"
    errors = [0.0] * 6
    count = 0
    with path.open("w", newline="", encoding="utf8") as out:
        w = csv.writer(out)
        w.writerow(
            [
                "sim_ms",
                "event_ms",
                "participant",
                "forward_m",
                "left_m",
                "up_m",
                "forward_mps",
                "left_mps",
                "up_mps",
                "detected_ms",
                "response",
            ]
        )
        for _, row in packets:
            t = row["now"] - epoch
            if t < 0:
                continue
            t = min(t, result["end_ms"])
            j = min(len(times) - 2, bisect.bisect_right(times, t) - 1)
            a, b = reference[j : j + 2]
            f = (t - a[0]) / (b[0] - a[0])
            for i, actor in enumerate(actors):
                prefix = f"agent{i}-"
                state = [row[prefix + str(k)] for k in range(6)]
                for k, value in enumerate(state):
                    expected = a[i + 1][k] * (1 - f) + b[i + 1][k] * f
                    if not math.isfinite(value) or abs(expected - value) > 0.001:
                        raise ValueError(
                            f"Live track mismatch at {t}ms, actor {i}, component {k}"
                        )
                    errors[k] = max(errors[k], abs(expected - value))
                if row[prefix + "response"] != a[i + 1][6]:
                    raise ValueError("Live control differs from reference")
                detected = row[prefix + "detected"]
                w.writerow(
                    [
                        row["now"],
                        t,
                        actor["id"],
                        *state,
                        detected if detected >= 0 else None,
                        int(row[prefix + "response"]),
                    ]
                )
            count += 1
            if t == result["end_ms"]:
                break
    return {
        "file": path.name,
        "sha256": fg.sha(path),
        "participants": len(actors),
        "samples_per_participant": count,
        "end_ms": result["end_ms"],
        "contact": result["contact"],
        "max_reference_error_m": max(errors[:3]),
        "max_reference_error_mps": max(errors[3:]),
    }
