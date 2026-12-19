"""Build the offline Studio airport snapshot from OurAirports public-domain CSVs."""

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from aerotwin.paths import CATALOG_DIR

SOURCE = "https://davidmegginson.github.io/ourairports-data/"
TARGET = CATALOG_DIR / "airports.json"


def build(folder):
    sources = {}

    def rows(name):
        path = folder / (name + ".csv")
        sources[SOURCE + path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        with path.open(encoding="utf-8-sig", newline="") as data:
            yield from csv.DictReader(data)

    countries = {r["code"]: r["name"] for r in rows("countries")}
    lengths = defaultdict(int)
    ends = defaultdict(set)
    for r in rows("runways"):
        if r["closed"] != "0" or not r["surface"].upper().startswith(
            ("ASP", "CON", "BIT", "PEM", "TAR", "PAV")
        ):
            continue
        key = r["airport_ref"]
        length = round(float(r["length_ft"] or 0) * 0.3048)
        lengths[key] = max(lengths[key], length)
        if length >= 1800:
            ends[key].update([r["le_ident"], r["he_ident"]])
    airports = {}
    for r in rows("airports"):
        scheduled = r["scheduled_service"] == "yes"
        if r["type"] not in ("large_airport", "medium_airport") and not (
            r["type"] == "small_airport" and scheduled
        ):
            continue
        key = r["id"]
        code = r["ident"]
        parallel = any(
            re.fullmatch(r"[0-9]{2}L", x) and x[:2] + "R" in ends[key]
            for x in ends[key]
        )
        airports[code] = {
            "icao": r["icao_code"],
            "iata": r["iata_code"],
            "name": r["name"],
            "city": r["municipality"],
            "country": countries[r["iso_country"]],
            "region": r["iso_country"],
            "continent": r["continent"],
            "lat": round(float(r["latitude_deg"]), 5),
            "lon": round(float(r["longitude_deg"]), 5),
            "scheduled": scheduled,
            "paved_m": lengths[key],
            "parallel": parallel,
        }
    if len(airports) < 5000:
        raise ValueError("Incomplete input")
    with TARGET.open("w", encoding="utf8", newline="\n") as out:
        out.write(
            '{"license":"Public domain","sources":'
            + json.dumps(sources)
            + ',"airports":{\n'
        )
        out.write(
            ",\n".join(
                json.dumps(code)
                + ":"
                + json.dumps(a, ensure_ascii=False, separators=(",", ":"))
                for code, a in sorted(airports.items())
            )
        )
        out.write("\n}}\n")
    print(len(airports), len({a["region"] for a in airports.values()}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
