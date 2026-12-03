"""Flood map trial, jump check of the readings: one figure for the trial offline.

(a) the readings of Tickfaw River at Holden on 1 to 3 December 2026 as they came, their hourly values, the hours the check marks,
    and the scheduled forecast times;
(b) how many jumps each rule finds in the records of 2024 to 2026 with limits from 2010 to 2023 (reading_jump_limits.py);
(c) the map of 2 December 12 UTC, 6 h ahead: depth with the gauge left out minus depth with the reading used.
Input : --data NPZ of reading_jump_fig_data.py, --rules text of reading_jump_limits.py (standard error), --limits its CSV, --coast map_v3_map_coarse.npz
Output: --out PNG
Usage : python reading_jump_fig.py --data data/p2m_combined/reading_jump_fig_data.npz --rules deliverables/35_floodmap/reading_jump_rules_tried_on_2024_2026.txt
               --limits deliverables/35_floodmap/reading_jump_limits_from_records_2010_2023.csv --coast data/p2m_combined/map_v3_map_coarse.npz --out FILE.png
"""
from __future__ import annotations

import argparse
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap

INK, GREY, RED, BLUE = "#1a1a1a", "#8a8a8a", "#c0392b", "#2a6fbb"; GAUGE = "07376000"; FACTOR, FLOOR = 2.0, 0.5


def main() -> None:
    ap = argparse.ArgumentParser()
    for k in ("data", "rules", "limits", "coast", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args(); z = np.load(a.data); plt.rcParams.update({"font.family": ["Times New Roman", "STIXGeneral"], "font.size": 11, "mathtext.fontset": "stix"})
    fig = plt.figure(figsize=(12.6, 9.2)); gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.25], width_ratios=[1.0, 1.25], hspace=0.42, wspace=0.2, left=0.12, right=0.97, top=0.92, bottom=0.11)

    # (a) the readings
    ax = fig.add_subplot(gs[0, :]); s = pd.Series(z["reading_m"], pd.DatetimeIndex(z["reading_time"])); s = s[s.index >= "2026-12-01 12:00"]; h = s.copy(); h.index = h.index + pd.Timedelta(minutes=30); h = h.resample("1h").mean(); d = h.diff()
    lim = pd.read_csv(a.limits, dtype={"station_id": str}).set_index("station_id").loc[GAUGE]; up, dn = max(FLOOR, FACTOR * lim.largest_rise_1h_2010_2023_m), max(FLOOR, FACTOR * lim.largest_fall_1h_2010_2023_m); bad = (d > up) | (d < -dn)
    ax.plot(s.index, s.values, "-", color=GREY, lw=1.0, label="readings as they came (every 15 min)"); ax.plot(h.index, h.values, "o", color=INK, ms=3.5, label="hourly values, as the forecast uses them")
    ax.plot(h.index[bad], h.values[bad], "o", color=RED, ms=7, mfc="none", mew=1.8, label=f"change over one hour beyond the limit\nof the gauge (+{up:.2f} / -{dn:.2f} m)")
    note = {"2026-12-02 00:00": "00 UTC\nreading right", "2026-12-02 06:00": "06 UTC\nused at 4 of 7 leads", "2026-12-02 12:00": "12 UTC\nused at all leads", "2026-12-02 18:00": "18 UTC\nreading back", "2026-12-03 00:00": "00 UTC"}
    for t, lab in note.items():
        ax.axvline(pd.Timestamp(t), color=BLUE, lw=1.0, ls="--"); ax.text(pd.Timestamp(t) + pd.Timedelta(minutes=12), 14.6, lab, color=BLUE, fontsize=10, va="top", ha="left")
    ax.set_ylim(5, 15); ax.set_xlim(pd.Timestamp("2026-12-01 12:00"), pd.Timestamp("2026-12-03 03:30")); ax.set_ylabel("water level (m NAVD88)"); ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 6, 12, 18])); ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%H UTC"))
    ax.grid(alpha=0.3); ax.spines[["top", "right"]].set_visible(False); ax.legend(frameon=False, loc="center left", bbox_to_anchor=(0.0, 0.42), fontsize=10)
    ax.set_title(f"(a) Tickfaw River at Holden, 1 to 3 December 2026: the gauge read {np.median(s[s > 12]):.1f} m instead of {s.iloc[0]:.2f} m for 13 hours\n(blue: the scheduled forecast times, and what the map program did with the reading)", loc="left", fontsize=11)

    # (b) the rules on the records of 2024 to 2026
    ax = fig.add_subplot(gs[1, 0]); rows = []
    for line in open(a.rules, encoding="utf-8"):
        m = re.match(r"^(fixed \d+ m|own record x [\d.]+, at least [\d.]+ m)\s+limit.*?(\d+) hours at (\d+) gauges, (\d+) events", line)
        if m:
            rows.append((m.group(1), int(m.group(4)), int(m.group(3))))
    lab = {"fixed": "one limit, {} m", "own": "own record x {}"}; names = [lab["fixed"].format(n.split()[1]) if n.startswith("fixed") else lab["own"].format(n.split()[3].rstrip(",").rstrip("0").rstrip(".")) for n, _, _ in rows]
    y = np.arange(len(rows))[::-1]; ax.barh(y, [max(e, 0.6) for _, e, _ in rows], color=[RED if n.startswith(f"own record x {FACTOR}") else "#b8c4d0" for n, _, _ in rows], height=0.62)
    for yy, (n, e, g) in zip(y, rows):
        ax.text(max(e, 0.6) * 1.12, yy, f"{e} ({g} gauge{'s' if g > 1 else ''})", va="center", fontsize=10)
    ax.set_yticks(y); ax.set_yticklabels(names, fontsize=10); ax.set_xscale("log"); ax.set_xlim(0.5, 600); ax.set_xticks([1, 10, 100]); ax.set_xticklabels(["1", "10", "100"]); ax.set_xlabel("jumps found in the records of 2024 to 2026 (153 gauges, 3.7 million hours)"); ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="x", alpha=0.3)
    ax.set_title("(b) Limits from the records of 2010 to 2023, tried on 2024 to 2026\n(one limit for all gauges, or a multiple of the largest change in the\nrecord of the gauge itself; red: the rule tried, its one jump is a\nsensor that failed in Francine)", loc="left", fontsize=11)

    # (c) what the reading did to the map
    ax = fig.add_subplot(gs[1, 1]); lat, lon = z["lat"], z["lon"]; dd = z["depth_left_out"] - z["depth_used"]; c = np.load(a.coast); ext = [c["lon"][0], c["lon"][-1], c["lat"][0], c["lat"][-1]]
    ax.imshow(np.where(c["water_frac"] >= 0.5, 1.0, np.nan), extent=ext, origin="lower", cmap=ListedColormap(["#dfe6ee"]), aspect="auto", interpolation="nearest", zorder=1)
    B = [-0.15, -0.10, -0.05, -0.02, 0.02, 0.05, 0.10, 0.15]; cm = ListedColormap(["#8c510a", "#d8a657", "#f0dcb4", "#f5f4f0", "#c9e3ef", "#6fb0d6", "#1f6fae"]); im = ax.imshow(dd, extent=[lon[0], lon[-1], lat[0], lat[-1]], origin="lower", cmap=cm, norm=BoundaryNorm(B, cm.N), aspect="auto", interpolation="nearest", zorder=2)
    e = z["level_left_out"] - z["level_used"]; big = np.abs(e) > 0.10; ax.plot(z["site_lon"][big], z["site_lat"][big], "o", ms=5, mfc="none", mec=INK, mew=1.0, zorder=4, label=f"marsh gauge, level changed by more than 0.1 m ({int(big.sum())} of {len(e)})")
    g = pd.read_csv(a.limits, dtype={"station_id": str}); ax.plot(-90.6773, 30.5038, "*", ms=15, color=RED, mec="white", mew=0.8, zorder=5, label="Tickfaw River at Holden")
    yy, xx = np.where(np.abs(np.nan_to_num(dd)) > 0.05); x0, x1, y0, y1 = lon[xx].min() - 0.25, lon[xx].max() + 0.25, lat[yy].min() - 0.2, lat[yy].max() + 0.2; x0 = min(x0, -90.9); y1 = max(y1, 30.6)
    ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect(1 / np.cos(np.deg2rad(29.8))); ax.xaxis.set_major_formatter(lambda v, _: f"{-v:.1f}\u00b0W"); ax.yaxis.set_major_formatter(lambda v, _: f"{v:.1f}\u00b0N"); ax.legend(loc="lower left", fontsize=9.5, framealpha=0.95, edgecolor="none")
    cb = fig.colorbar(im, ax=ax, orientation="horizontal", pad=0.1, fraction=0.05, aspect=38, ticks=B); cb.set_label("depth with the gauge left out minus depth with the reading used (m), largest of each 400 m block")
    k1 = float((np.abs(np.nan_to_num(dd)) > 0.05).sum()) * 0.16
    ax.set_title(f"(c) Forecast of 2 December 2026 12 UTC, 6 h ahead: what the reading did to the map\n(blue: the map was too dry there; blocks changed by more than 0.05 m: {k1:,.0f} km$^2$)", loc="left", fontsize=11)
    assert g.station_id.eq(GAUGE).any(); fig.savefig(a.out, dpi=170); print("->", a.out)


if __name__ == "__main__":
    main()
