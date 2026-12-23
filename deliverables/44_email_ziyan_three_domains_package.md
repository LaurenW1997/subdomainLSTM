# Email draft to Ziyan (cc Dr. Xue, Daoyang if wanted)

First written 18 December 2026; edited 23 December 2026: the script to run is now `make_forecast_time_v2.sh` (the straight edge at 92.5°W in the Louisiana map is taken away, see README_3). Two forms below: A if the email of 18 December has not been sent, B if it has.

## A. Whole email (nothing sent yet)

**Subject:** Flood map of the three domains: folder on sv7

Hi Ziyan,

The flood map of the three domains (Louisiana100m, Galveston100m, Texas100m) is ready to move. Everything it needs is in one folder on sv7:

`/data/ywan245/subdomainLSTM/flood_map_three_domains_package_v1/`

Please copy the folder from there (the model files are not on GitHub), and run `make_forecast_time_v2.sh`, not the first script: it takes away the straight vertical edge at 92.5°W in the Louisiana map that Dr. Xue pointed out. How to run it and the other details are in the README files on GitHub (README_3 is about this change):

https://github.com/LaurenW1997/subdomainLSTM/tree/main/scripts/package_three_domains

Let me know if you need anything else.

Best,
Yixuan

## B. Follow-up (the email of 18 December was already sent)

**Subject:** Re: Flood map of the three domains: folder on sv7

Hi Ziyan,

One change to the folder on sv7: please run `make_forecast_time_v2.sh` in place of `make_forecast_time.sh`. It takes away the straight vertical edge at 92.5°W in the Louisiana map that Dr. Xue pointed out; east of that line the map is the same as before. If you copied the folder before 22 December, please copy it again: there are three new files (the script, `models/louisiana100m/marsh_cells_whole_grid.npz`, `README_3.txt`), and the files that were there are unchanged. Details are in README_3 on GitHub:

https://github.com/LaurenW1997/subdomainLSTM/tree/main/scripts/package_three_domains

Best,
Yixuan
