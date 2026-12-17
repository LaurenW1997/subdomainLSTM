#!/bin/bash
#SBATCH -J pack_bertha
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1
#SBATCH -n 16
#SBATCH -t 00:45:00
#SBATCH -o /work/yixuan97/Bertha_case/logs/pack_%j.out
#SBATCH -e /work/yixuan97/Bertha_case/logs/pack_%j.err
# The hourly water level of the Bertha run in the layout of the Ida archive: the whole run, and landfall plus and minus five
# days as a file of its own. The output of the run is only read; only /work/yixuan97/Bertha_case/packed is written.
mkdir -p /work/yixuan97/Bertha_case/packed; cd /work/yixuan97/Bertha_case/packed
R=/work/yixuan97/Louisiana/Louisiana100m/Subgrid; B=$R/Data_backup/Bertha_COLD; PY=/work/yixuan97/conda_envs/cfml/bin/python
grep -n "GRDNAME" $B/ocean_hires.in
T="Hindcast of Tropical Storm Bertha (2026) with the Louisiana100m model: hourly water level"
S="cold start on 2026-06-24 00:00 UTC (ocean at rest); landfall 2026-07-22 19:00 UTC"
I="atmosphere: HRRR (analysis of each hour, rain of the 1-hour forecast); open boundary: HYCOM ESPC-D-V02, hourly, free surface + 0.030 m; river inflow: discharge observed at Baton Rouge (USGS 07374000) of 24 hours later (the Francine hindcast used 1.0231 x Vicksburg of 30 h earlier minus the Old River Outflow Channel; the runs of Hurricane Ida in the archive the same without that subtraction)"
$PY -u ../code/pack_run_v1.py --run $B --hydro HYDROOUT --grid $R/ROMS/hires_roms_grid_sub_smooth.nc --title "$T" --spin-up "$S" --inputs "$I" --workers 14 \
    --start "2026-07-17 19:00" --end "2026-07-27 19:00" --out water_level_Bertha_landfall_10_days.nc
$PY -u ../code/pack_run_v1.py --run $B --hydro HYDROOUT --grid $R/ROMS/hires_roms_grid_sub_smooth.nc --title "$T" --spin-up "$S" --inputs "$I" --workers 14 \
    --out water_level_Bertha_hindcast.nc
ls -l; md5sum water_level_Bertha_landfall_10_days.nc grid_Bertha_*.nc
echo "finished"
