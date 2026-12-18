"""Read one yearly workbook of the Harris County Flood Warning System (see hcfcd_download.py) into a compact file.

Layout of a workbook (checked on 2021): two sheets ("<year> Jan-June", "<year> July-Dec"); notes in the first rows; one
header row whose first cell is data_time_utc and whose other cells are <site id>_<sensor id>; then one row per 5 minutes,
time (an Excel date) in UTC, a blank where the sensor sent nothing in that interval (the sensors report on
change). Water level in feet, rainfall in inches per 5 minutes. Values are kept exactly as given: no unit change, no
filling, no screening.

Output: npz with  time (datetime64[m], UTC), columns (the header names), values (time, column) float32 with NaN for blanks,
notes (the rows above the header, joined), sheet of every row.

Usage: python -I hcfcd_read.py WORKBOOK.xlsx OUT.npz       (-I: the workbook is a downloaded file)
"""
from __future__ import annotations

import sys
import time as clock
from pathlib import Path

import numpy as np
from openpyxl import load_workbook


def main() -> None:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    assert not dst.exists(), f"{dst} exists; nothing is overwritten"
    t0 = clock.time()
    wb = load_workbook(src, read_only=True, data_only=True)
    cols = None; notes = []; times = []; rows = []; sheet_of = []
    for ws in wb.worksheets:
        header = None
        for r in ws.iter_rows(values_only=True):
            if header is None:
                if r and isinstance(r[0], str) and r[0].strip().lower().startswith("data_time"):
                    header = [str(c).strip() for c in r if c is not None]
                    if cols is None:
                        cols = header[1:]
                    else:
                        assert header[1:] == cols, f"{ws.title}: other columns than the first sheet"
                elif r and any(c is not None for c in r):
                    notes.append(f"[{ws.title}] " + " | ".join(str(c) for c in r if c is not None))
                continue
            if r[0] is None:
                continue
            times.append(r[0])
            v = np.full(len(cols), np.nan, np.float32)
            for j, c in enumerate(r[1:len(cols) + 1]):
                if c is not None and c != "":
                    v[j] = c
            rows.append(v); sheet_of.append(ws.title)
        print(ws.title, len(rows), "rows so far,", round(clock.time() - t0), "s", flush=True)
    if isinstance(times[0], (int, float)):                    # Excel serial number
        t = np.datetime64("1899-12-30T00:00", "m") + np.round(np.array(times, float) * 1440).astype("int64").astype("timedelta64[m]")
    else:                                                     # the reader has made a datetime of it; round to the minute
        t = (np.array(times, dtype="datetime64[s]") + np.timedelta64(30, "s")).astype("datetime64[m]")
    vals = np.stack(rows)
    order = np.argsort(t, kind="stable"); assert (np.diff(t[order]).astype(int) > 0).all(), "a time occurs twice"
    np.savez_compressed(dst, time=t[order], columns=np.array(cols), values=vals[order], notes="\n".join(notes), sheet=np.array(sheet_of)[order], source=src.name)
    step = np.diff(t[order]).astype(int)
    print(f"{src.name}: {len(t)} rows {t[order][0]} .. {t[order][-1]}, step {np.bincount(step).argmax()} min (other steps at {int((step != 5).sum())} rows), {len(cols)} columns, "
          f"{np.isfinite(vals).mean():.1%} of the cells with a value -> {dst} ({dst.stat().st_size / 1e6:.1f} MB), {round(clock.time() - t0)} s")
    print("\n".join(notes[:12]))


if __name__ == "__main__":
    main()
