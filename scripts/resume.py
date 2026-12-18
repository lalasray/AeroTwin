"""Range downloader for optional large assets. Does not install or execute content."""

import hashlib
import json
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

SIZE = 16 * 1024**2


def provision(kind, timeout):
    if kind == "olmo":
        e = json.loads(Path("models/manifest.json").read_text())[0]
        url, total, prefix, target = e["origin"], 4471601792, "part", Path(e["local"])
        checksum = e["sha256"]
    elif kind == "fgdata":
        url = "https://download.flightgear.org/release-2024.1/FlightGear-2024.1.8-data.txz"
        total, prefix, target = (
            1886126136,
            "fgpart",
            Path("outputs/FlightGear-2024.1.8-data.txz"),
        )
        checksum = None
    else:
        raise ValueError("olmo or fgdata")
    if target.exists():
        raise FileExistsError(target)
    Path("outputs").mkdir(exist_ok=True)
    if shutil.disk_usage("outputs").free < total * 2:
        raise ValueError("disk reserve")
    parts = [
        Path(f"outputs/{prefix}{i:04d}") for i in range((total + SIZE - 1) // SIZE)
    ]
    end = time.monotonic() + timeout

    def part(i):
        path = parts[i]
        low = i * SIZE
        stop = min(total, low + SIZE)
        first = low + (path.stat().st_size if path.exists() else 0)
        if first == stop or time.monotonic() >= end:
            return
        request = Request(url, headers={"Range": f"bytes={first}-{stop - 1}"})
        with urlopen(request, timeout=45) as r:
            if (
                r.status != 206
                or r.getheader("Content-Range") != f"bytes {first}-{stop - 1}/{total}"
            ):
                raise ValueError("unexpected content range")
            with path.open("ab") as f:
                while time.monotonic() < end:
                    data = r.read(128 * 1024)
                    if not data:
                        break
                    f.write(data)

    def retry(i):
        for attempt in range(3):
            try:
                part(i)
                return
            except OSError:
                if attempt == 2 or time.monotonic() >= end:
                    raise
                time.sleep(2**attempt)

    with ThreadPoolExecutor(6 if kind == "fgdata" else 4) as pool:
        list(pool.map(retry, range(len(parts))))
    if sum(p.stat().st_size for p in parts if p.exists()) != total:
        raise TimeoutError("download budget exhausted, rerun to resume")
    tmp = target.with_suffix(".partial")
    h = hashlib.sha256()
    with tmp.open("wb") as out:
        for path in parts:
            b = path.read_bytes()
            h.update(b)
            out.write(b)
    print(kind, h.hexdigest())
    if checksum and h.hexdigest() != checksum:
        raise ValueError("checksum mismatch")
    tmp.rename(target)


if __name__ == "__main__":
    provision(sys.argv[1], int(sys.argv[2]))
