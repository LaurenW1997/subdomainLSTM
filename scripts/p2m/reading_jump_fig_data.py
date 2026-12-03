"""Flood map trial, jump check: the data of the figure (read only). Runs on the server with the script on standard input and
writes one NPZ to standard output: the readings of the gauge as they came (levels.pkl of the last forecast time), and, for one
forecast time and lead, the depth of the map made with the reading and of the map made with the gauge left out (largest of each
400 m block), with the level at the marsh gauges in both.
Usage : ssh SERVER "cd /data/ywan245/subdomainLSTM && venv/bin/python - GAUGE LEVELS.pkl DIR_READING_USED DIR_GAUGE_LEFT_OUT LEAD" < reading_jump_fig_data.py > FILE.npz
"""
import sys
import warnings

import numpy as np
import pandas as pd
import xarray as xr

g, pkl, d0, d1, lead = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]); s = pd.read_pickle(pkl)[("USGS", g)]; out = {"reading_time": s.index.to_numpy("datetime64[s]"), "reading_m": s.to_numpy(np.float32)}
for tag, d in (("used", d0), ("left_out", d1)):
    x = xr.open_dataset(d + "/floodmap.nc"); z = np.asarray(x.depth.isel(lead=lead), np.float32); ny, nx = z.shape[0] // 4 * 4, z.shape[1] // 4 * 4; b = z[:ny, :nx].reshape(ny // 4, 4, nx // 4, 4)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning); out["depth_" + tag] = np.nanmax(b, (1, 3)).astype(np.float32)      # a block without a map is NaN
    out["lat"] = np.asarray(x.lat)[:ny].reshape(-1, 4).mean(1); out["lon"] = np.asarray(x.lon)[:nx].reshape(-1, 4).mean(1); m = pd.read_csv(d + "/marsh_sites.csv"); m = m[m.lead_h == lead]
    out["site"] = m.site.to_numpy(str); out["site_lat"] = m.lat.to_numpy(); out["site_lon"] = m.lon.to_numpy(); out["level_" + tag] = m.level_m.to_numpy(np.float32)
np.savez_compressed(sys.stdout.buffer, **out)
