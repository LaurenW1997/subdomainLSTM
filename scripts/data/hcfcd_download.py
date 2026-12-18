"""Public records of the Harris County Flood Warning System (Houston): yearly workbooks of water level and rainfall.

The county's Document Library (https://www.harriscountyfws.org/Document_Library, "for bulk downloads of historical data")
lists its files through https://www.harriscountyfws.org/api/files/tree; every file has a direct address with a read
token that expires after about a day, so the list is fetched anew on every call. One workbook per year holds all gauges
(5-minute steps, time in UTC, water level in feet, rainfall in inches; see hcfcd_read.py).

  python hcfcd_download.py --list                       sizes of the files of the chosen years, nothing downloaded
  python hcfcd_download.py --out DIR --years 2021       download; a file that is already there is never fetched again

Files land in DIR/<folder of the library>/<name>; a partial download is kept as <name>.part and never taken for whole.
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

TREE = "https://www.harriscountyfws.org/api/files/tree"
KINDS = {"level": "Historical Water Level Data", "rain": "Historical Rainfall Data"}
UA = {"User-Agent": "python-urllib (research download of public records)"}


def tree() -> list[dict]:
    with urllib.request.urlopen(urllib.request.Request(TREE, headers=UA), timeout=120) as r:
        return json.load(r)


def chosen(nodes: list[dict], years: list[int], kinds: list[str], locations: bool) -> list[tuple[str, str]]:
    out = []
    for n in nodes:
        if str(n["isLeaf"]) != "True":
            continue
        rel = urllib.parse.unquote(n["id"]).split("/", 2)[2]                 # "Historical Water Level Data/2021 5 Min.xlsx"
        folder, _, name = rel.partition("/")
        m = re.fullmatch(r"(\d{4}) 5 Min\.xlsx", name)
        if (m and int(m.group(1)) in years and folder in [KINDS[k] for k in kinds]) or (locations and folder == "Gage Locations" and name.endswith(".xlsx")):
            base, _, token = n["path"].partition("?")
            out.append((rel, urllib.parse.quote(base, safe=":/") + "?" + token))
    return sorted(out)


def size(url: str) -> int:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA, method="HEAD"), timeout=120) as r:
        return int(r.headers["Content-Length"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out"); ap.add_argument("--years", default="2014-2026"); ap.add_argument("--kinds", default="level,rain")
    ap.add_argument("--list", action="store_true"); ap.add_argument("--no-locations", action="store_true")
    a = ap.parse_args()
    lo, _, hi = a.years.partition("-"); years = list(range(int(lo), int(hi or lo) + 1))
    files = chosen(tree(), years, a.kinds.split(","), not a.no_locations)
    total = 0
    for rel, url in files:
        n = size(url); total += n
        if a.list:
            print(f"{n / 1e6:8.1f} MB  {rel}"); continue
        dst = Path(a.out) / rel
        if dst.exists():
            print("there already:", rel, f"({dst.stat().st_size / 1e6:.1f} MB; the library has {n / 1e6:.1f} MB)"); continue
        dst.parent.mkdir(parents=True, exist_ok=True); part = dst.with_name(dst.name + ".part")
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(part, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
        assert part.stat().st_size == n, f"{rel}: {part.stat().st_size} of {n} bytes"
        part.rename(dst); print(f"{n / 1e6:8.1f} MB  {rel}", flush=True)
    print(f"{len(files)} files, {total / 1e9:.2f} GB")


if __name__ == "__main__":
    main()
