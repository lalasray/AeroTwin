"""Closed AT1 event catalog. No general property setter."""

from .aircraft import FT, WIND

EVENTS = "truth/events.parquet"
CATALOG = {
    "instrument_offset": ("panel altitude_m", "m", 30.0),
    "pressure_offset": ("barometer pressure_pa", "Pa", 300.0),
    "vertical_wind": ("AT1 vertical wind", "m/s", 1.0),
}


class Scheduler:
    def __init__(self, c):
        self.events = c.events
        self.effects = set()
        self.first = {}
        self.wind = 0.0
        self.reference = None

    def active(self, t):
        for e in self.events:
            if e.start_s * 10**9 <= t < e.end_s * 10**9:
                yield e

    def apply(self, b, t):
        wind = 0.0
        for e in self.active(t):
            self.first.setdefault(e.family, t)
            if e.family == "vertical_wind":
                wind = e.delta
        if wind != self.wind:
            self.reference = (
                b.f["forces/fbz-total-lbs"] / b.f["inertia/mass-slugs"] * FT
            )
            b.f[WIND] = wind / FT
            if abs(b.f[WIND] * FT - wind) > 1e-8:
                raise RuntimeError("wind readback failed")
            self.wind = wind

    def observe(self, state, panel):
        for e in self.active(state.t_ns):
            if e.family == "instrument_offset":
                panel["altitude_m"] += e.delta
                if panel["altitude_m"] != state.altitude_m:
                    self.effects.add(e.family)
            if (
                e.family == "vertical_wind"
                and abs(state.fz_mps2 - self.reference) > 0.01
            ):
                # Accelerometer response is checked against a paired run in tests.
                self.effects.add(e.family)

    def sensor(self, row):
        if row["valid"] and "pressure_pa" in row:
            for e in self.active(row["sample_t_ns"]):
                if e.family == "pressure_offset":
                    old = row["pressure_pa"]
                    row["pressure_pa"] += e.delta
                    if row["pressure_pa"] != old:
                        self.effects.add(e.family)

    def records(self):
        for e in self.events:
            if e.family not in self.effects:
                raise ValueError("no observable effect for " + e.family)
            yield dict(
                family=e.family,
                scheduled_ns=e.start_s * 10**9,
                applied_ns=self.first[e.family],
                end_ns=e.end_s * 10**9,
                delta=e.delta,
                unit=CATALOG[e.family][1],
                fidelity="F1",
                status="verified",
            )
