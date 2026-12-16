"""Puts the ensemble members into the page data of the demo of the three domains.

A member is the same water-level forecast with the wind and rain of the six target hours from another atmospheric forecast
product (scripts/p2m/ensemble/three_domains_members.sh makes, per member, the three flood maps and a page-data file of the same
form as the one of the demo; scripts/p2m/river_line_into_page_data.py has put the river level between gauges into each).
The page data of the demo stay as they are (the forecast of the product); every forecast time gets a list `members`:
  name, cycle (the cycle of the product, per forecast time), fc (forecast 1 to 6 h at every gauge, or null),
  depth_diff  u1  depth of the land blocks, as the difference from the product (modulo 256; the page adds it back)
  ref_diff    i2  ) water level of the water blocks, as the difference from the product (modulo; the page adds it back)
  delta_diff  i1  )
The land blocks with water become the union over the product and the members, so every member can be read at the same
place. Differences pack small because the members are close to each other in most blocks. Nothing is forecast here.

  python scripts/p2m/ensemble/members_into_page_data.py --data PRODUCT.json.gz --member HRRR=F1.json.gz --member RAP=F2.json.gz
         --member GFS=F3.json.gz --out OUT.json.gz
"""
import argparse
import base64
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True); ap.add_argument("--member", action="append", required=True, metavar="NAME=FILE"); ap.add_argument("--cycles", default=None, help="csv with product, forecast_time, cycle (optional, for the page text)")
ap.add_argument("--out", required=True); a = ap.parse_args(); out = Path(a.out); assert not out.exists(), f"{out} exists"; tab = Path(str(out).replace(".json.gz", "") + "_members_at_the_gauges.csv"); assert not tab.exists(), tab
rd = lambda f: json.loads(gzip.open(f, "rt", encoding="utf-8").read())
un = lambda s, t: np.frombuffer(base64.b64decode(s), t)
b64 = lambda x, t: base64.b64encode(np.ascontiguousarray(x, t).tobytes()).decode()
P = rd(a.data); MEM = [(m.split("=", 1)[0], rd(m.split("=", 1)[1])) for m in a.member]; names = [n for n, _ in MEM]
CY = pd.read_csv(a.cycles) if a.cycles else None
for n, Q in MEM:
    for k in ("grid", "owner", "water", "land_with_a_map", "domains"):
        assert Q[k] == P[k], f"{n}: {k} differs from the product"
    assert [(g["source"], g["id"]) for g in Q["gauges"]] == [(g["source"], g["id"]) for g in P["gauges"]], f"{n}: other gauges"
    assert ("river" in Q) == ("river" in P) and (not P.get("river") or Q["river"]["block"] == P["river"]["block"]), f"{n}: other river blocks"
G = P["grid"]; step = P["depth_step_m"]; nb = G["rows"] * G["cols"]; owner = un(P["owner"], np.uint8); dom = P["domains"]; km2 = 0.16 * (G["dlat"] * G["dlon"]) / (0.003662 * 0.004181)
# the water blocks with a level are not the same in every file (a block has a level in one member and not in another):
# all are put on the union, a block without a level in a file keeps the mark of no value there
SB = [np.unpackbits(un(Q["water_blocks"], np.uint8))[:nb].astype(bool) for Q in [P] + [q for _, q in MEM]]; SU = np.logical_or.reduce(SB); rank = np.cumsum(SU) - 1; nw = int(SU.sum())
print(f"water blocks with a level: product {int(SB[0].sum()):,}, " + ", ".join(f"{n} {int(b.sum()):,}" for n, b in zip(names, SB[1:])) + f"; together {nw:,}")
P["water_blocks"] = base64.b64encode(np.packbits(SU).tobytes()).decode()
def on_union(x, sb, nl):
    r = np.full(nw, -32768, np.int64); d = np.full((nw, nl), -128, np.int64); k = rank[np.flatnonzero(sb)]; r[k] = un(x["water"]["ref_cm"], "<i2"); d[k] = un(x["water"]["delta_2cm"], np.int8).reshape(-1, nl); return r, d
rows = []
for t, c in P["cases"].items():
    cs = [Q["cases"][t] for _, Q in MEM]; leads = c["leads_h"]; nl = len(leads); assert all(x["leads_h"] == leads for x in cs)
    blocks = [un(x["land_wet"]["block"], "<u4") for x in [c] + cs]; U = np.unique(np.concatenate(blocks)); pos = np.full(nb, -1, np.int64); pos[U] = np.arange(len(U))
    dep = []
    for x, bl in zip([c] + cs, blocks):
        d = np.zeros((len(U), nl), np.uint8); d[pos[bl]] = un(x["land_wet"]["depth"], np.uint8).reshape(len(bl), nl); dep.append(d)
    rd_ = [on_union(x, sb, nl) for x, sb in zip([c] + cs, SB)]; ref = [r for r, _ in rd_]; dl = [d for _, d in rd_]
    c["water"] = {"ref_cm": b64(ref[0], "<i2"), "delta_2cm": b64(dl[0], np.int8)}
    c["land_wet"] = {"block": b64(U, "<u4"), "depth": b64(dep[0], np.uint8)}; c["members"] = []
    lev = [np.where((r[:, None] == -32768) | (d == -128), np.nan, (r[:, None] + 2 * d) / 100) for r, d in zip(ref, dl)]; dm = [np.where(d == 255, np.nan, d * step) for d in dep]
    for j, (n, Q) in enumerate(MEM):
        fc = [(None if (g is None or g.get("fc") is None) else g["fc"]) for g in cs[j]["gauges"]]
        cyc = None if CY is None else str(CY[(CY["product"] == n) & (CY.forecast_time == t)].cycle.iloc[0])
        c["members"].append({"name": n, "cycle": cyc, "fc": fc, "depth_diff": b64((dep[j + 1].astype(np.int64) - dep[0]) % 256, np.uint8),
                             "ref_diff": b64(((ref[j + 1] - ref[0] + 32768) % 65536 - 32768), "<i2"), "delta_diff": b64(((dl[j + 1] - dl[0] + 128) % 256 - 128), np.int8)})
        back = (dep[0].astype(np.int64) + ((dep[j + 1].astype(np.int64) - dep[0]) % 256)) % 256; assert (back == dep[j + 1]).all()
    # what the members say: against the product, and against each other
    L = np.stack(lev[1:]); Dm = np.stack(dm[1:]); li = leads.index(6); wsp = np.nanmax(L[:, :, li], 0) - np.nanmin(L[:, :, li], 0); lsp = np.nanmax(Dm[:, :, li], 0) - np.nanmin(Dm[:, :, li], 0)
    print(f"{t}: land blocks with water, product and members together {len(U):,}; 6 h ahead, largest minus smallest of {', '.join(names)}:")
    print(f"   water level: median {np.nanmedian(wsp):.3f} m, 95th percentile {np.nanpercentile(wsp, 95):.3f} m, largest {np.nanmax(wsp):.2f} m; blocks over 0.05 / 0.10 / 0.25 m: {int((wsp > .05).sum()):,} / {int((wsp > .1).sum()):,} / {int((wsp > .25).sum()):,} of {int(np.isfinite(wsp).sum()):,}")
    print(f"   depth on land: 95th percentile {np.nanpercentile(lsp, 95):.3f} m, largest {np.nanmax(lsp):.2f} m; area over 0.05 / 0.10 / 0.25 m: {km2 * (lsp > .05).sum():,.0f} / {km2 * (lsp > .1).sum():,.0f} / {km2 * (lsp > .25).sum():,.0f} km2")
    for j, n in enumerate(names):
        dw = np.abs(lev[j + 1][:, li] - lev[0][:, li]); dd = np.abs(dm[j + 1][:, li] - dm[0][:, li])
        print(f"   {n} against the forecast of the product: water level differs by more than 0.02 m in {int((dw > .02).sum()):,} blocks (largest {np.nanmax(dw):.2f} m), depth on land in {int((dd > .02).sum()):,} blocks (largest {np.nanmax(dd):.2f} m)")
    for d in dom:
        o = owner[U] == dom.index(d) + 1; print(f"   {d}: land deeper than 0.5 m, 6 h ahead (km2): product {km2 * np.nansum(dm[0][o, li] > .5):,.0f}; " + ", ".join(f"{n} {km2 * np.nansum(dm[j + 1][o, li] > .5):,.0f}" for j, n in enumerate(names)))
    for k, g in enumerate(P["gauges"]):
        s = c["gauges"][k]
        if s is None or any(m["fc"][k] is None for m in c["members"]) or any(v is None for m in c["members"] for v in m["fc"][k]):
            continue
        f = np.array([m["fc"][k] for m in c["members"]], float); r = dict(forecast_time=t, source=g["source"], station_id=g["id"], name=g["name"], domains=" ".join(g["domains"]), control_point=bool(g["control"]))
        for j, n in enumerate(names):
            r[f"{n}_6h_m"] = round(f[j, 5], 3)
        r["mean_6h_m"] = round(f[:, 5].mean(), 3); r["largest_minus_smallest_6h_m"] = round(f[:, 5].max() - f[:, 5].min(), 3); r["product_6h_m"] = None if s["fc"][5] is None else round(s["fc"][5], 3)
        ob = s.get("after")
        if ob and all(v is not None for v in ob):
            ob = np.array(ob, float); r["observed_6h_m"] = round(ob[5], 3)
            for j, n in enumerate(names):
                r[f"rmse_{n}_m"] = round(float(np.sqrt(((f[j] - ob) ** 2).mean())), 4)
            r["rmse_mean_m"] = round(float(np.sqrt(((f.mean(0) - ob) ** 2).mean())), 4); r["rmse_product_m"] = None if any(v is None for v in s["fc"]) else round(float(np.sqrt(((np.array(s["fc"], float) - ob) ** 2).mean())), 4)
            r["observed_within_the_members_hours_of_6"] = int(((ob >= f.min(0)) & (ob <= f.max(0))).sum())
        rows.append(r)
T = pd.DataFrame(rows); T.to_csv(tab, index=False)
for t, q in T.groupby("forecast_time"):
    print(f"{t}, {len(q)} gauges with every member: largest minus smallest of the members 6 h ahead, mean / median {100 * q.largest_minus_smallest_6h_m.mean():.1f} / {100 * q.largest_minus_smallest_6h_m.median():.1f} cm, largest {100 * q.largest_minus_smallest_6h_m.max():.0f} cm ({q.loc[q.largest_minus_smallest_6h_m.idxmax(), 'name']}); "
          f"the HRRR member against the forecast of the product: largest difference {100 * (q[names[0] + '_6h_m'] - q.product_6h_m).abs().max():.1f} cm")
    if "rmse_mean_m" in q and q.rmse_mean_m.notna().any():
        v = q.dropna(subset=["rmse_mean_m"]); print(f"   against the level observed afterwards ({len(v)} gauges), RMSE over the 6 h per gauge, mean / median (cm): " + "; ".join(f"{n} {100 * v[f'rmse_{n}_m'].mean():.1f} / {100 * v[f'rmse_{n}_m'].median():.1f}" for n in names) +
                                                   f"; mean of the members {100 * v.rmse_mean_m.mean():.1f} / {100 * v.rmse_mean_m.median():.1f}; forecast of the product {100 * v.rmse_product_m.mean():.1f} / {100 * v.rmse_product_m.median():.1f}; observed inside the range of the members in {v.observed_within_the_members_hours_of_6.sum() / (6 * len(v)):.0%} of the hours")
P["ensemble"] = {"members": names, "what": "the same water-level forecast with the wind and rain of the next 6 h from each atmospheric forecast product"}
raw = json.dumps(P, separators=(",", ":")).encode(); out.write_bytes(gzip.compress(raw, 9)); print(f"-> {out} {out.stat().st_size / 1e6:.2f} MB (unpacked {len(raw) / 1e6:.1f} MB); {tab}")
