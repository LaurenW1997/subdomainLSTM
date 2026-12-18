# Email draft, 18 December 2026 (to Ziyan; cc Dr. Xue, Daoyang if wanted)

**Subject:** Flood map of the three domains: everything in one folder on sv7, ready to move

Hi Ziyan,

The flood map now covers the three domains (Louisiana100m, Galveston100m, Texas100m), all driven by the same LSTM forecast. I put everything it needs into one folder so that it can be moved to the operational system:

`/data/ywan245/subdomainLSTM/flood_map_three_domains_package_v1/` on sv7 (6.3 GB, readable by everyone; `README.txt` inside)

Please copy the whole folder from sv7 (`cp -r` or `rsync`); there is no need to pull anything from GitHub. The folder is complete by itself, and the model files (6.3 GB) are not on GitHub.

**How to run it**

```
PYTHON=/path/to/python bash make_forecast_time.sh OUT 2026-12-18T18 2026-12-18T12
```

- One command per call: LSTM forecast, then one `floodmap.nc` per domain (depth on land, water level on the water, last observation and 1 to 6 h ahead), written to `OUT/<domain>/<forecast time>/`.
- It reads nothing outside the folder except the public data services (USGS, NOAA CO-OPS, HRRR and MRMS on AWS). The Python packages are listed in `python_packages_as_on_sv7.txt`.
- Options: `MEMBERS=1` adds the ensemble members (wind and rain of the next 6 h from HRRR, RAP, GFS, three maps each); `PAGE=1` adds the demo page (one HTML file). Both are on by default; set them to 0 for the maps only.
- Time on sv7: 5 to 6 minutes for a forecast time with its three maps; 19 minutes for two forecast times with members and page, starting from an empty cache.

**What I checked**

- From the same forecast, the folder gives exactly the maps of the demo I showed on 18 December (identical cell by cell, the three domains).
- The whole chain ran from the folder alone, with an empty cache, for 18 and 12 UTC of 18 December: 404 gauges with a forecast, all maps and the page made. The output is kept as an example in `/data/ywan245/subdomainLSTM/flood_map_three_domains_package_v1_checks/`.

**Things to know**

- Louisiana100m is the same chain as before, with the changes of 15 December (marsh level only on ground below 1 m; one series per USGS gauge). Its mapping model now has Tropical Storm Bertha in the training, next to Ida, Francine and the operational forecast cycles; this is the one to put online and the default of the script. The model without Bertha (the one of the trial up to 15 December) is in the folder too, for comparison only.
- Galveston100m and Texas100m are new. Inland rivers are not reliable in their `floodmap.nc`: the grids have no channel at most river gauges. On the demo page the river level between gauges is drawn from the gauges; that step exists on the 400 m blocks of the page only.
- Texas100m is trained on your Harvey run (Exp1, fully coupled) only. If the terrain of the operational Texas100m grid differs from that run, please tell me which one the system keeps.
- The limits of the product are listed in section 7 of the README.

Tell me in which form you need the output if `floodmap.nc` per domain is not what the site reads, and I will adapt it.

Best,
Yixuan
