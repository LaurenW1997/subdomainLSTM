#!/bin/bash
# Flood map trial, the latest days from a forecast of every hour, by hand: the whole chain of floodmap_auto.sh as it stands since
# floodmap_auto_v19.sh (water-level model, jump check of the readings, gauges not used, map program code/floodmap_cycle_v18.py
# with --marsh-ground-below 1.0) for N hourly forecast times, so that the maps and the forecasts can be compared with the
# readings that have come in since (floodmap_realtime_score.py) and the station figures have a forecast from every hour.
# NOT the runs on a schedule: these are made afterwards. The readings are fetched once (fetch_levels_span.py) and every
# forecast time takes only the readings up to itself (forecast.py --levels-all), but a gauge that reported late in real time
# is complete here. The wind and rain are the HRRR cycles each forecast time would have had.
# Everything is written into the new folder OUT; the trial product (floodmap_trial/floodmaps, forecasts*, status.csv, crontab) is
# not written to. The caches of the trial (forecast_cache, wind) get the new hours, as in every run.
# The round of 11 to 15 December 2026 was run with forecast.py of repo_despike_20261118 (two series per gauge read one after the
# other); since then forecast.py of repo_one_usgs_series_20261215 (one series per USGS gauge).
# Usage: bash floodmap_realtime_hourly.sh OUT "YYYY-MM-DD HH:00" N [PARALLEL]      (first forecast time, UTC)
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python; OP=$R/repo_one_usgs_series_20261215/scripts/operational
O=$1; FIRST=$2; N=$3; PAR=${4:-8}
mkdir -p $O/log $O/levels $O/forecasts $O/floodmaps
f=$(date -u -d "$FIRST UTC" +%s); l=$((f + (N - 1) * 3600))
LV=$O/levels/levels_for_the_forecasts.pkl
cd $OP
for n in 1 2 3 4 5 6; do                        # the USGS service drops connections: several attempts
  [ -e $LV ] && break
  timeout 1500 $PY fetch_levels_span.py --model $R/runs/v15r_mean5 --begin $(date -u -d "@$((f - 100 * 3600))" +%Y-%m-%dT%H) --end $(date -u -d "@$((l + 3540))" +%Y-%m-%dT%H:%M) --out $LV 2>&1 | tail -1 | cut -c1-220
  [ -e $LV ] || sleep 90
done
[ -e $LV ] || { echo "the water levels could not be fetched"; exit 1; }
one() {
  t=$1; C=$(date -u -d "@$t" +%Y-%m-%dT%H); D=$(date -u -d "@$t" +%Y%m%dT%H); L=$O/log/$D.log; t0=$(date -u +%s)
  [ -e $O/floodmaps/$D/floodmap.nc ] && { echo "$D: there already"; return; }
  if [ ! -e $O/forecasts/$D/forecast.csv ]; then
    (cd $OP && timeout 2400 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $C --out $O/forecasts --levels-all $LV --wind-cache $T/forecast_cache/wind --rain-cache $T/forecast_cache/rain >> $L 2>&1)
  fi
  F=$O/forecasts/$D/forecast.csv; [ -e $F ] || { echo "$D: no forecast"; return; }
  J=$O/forecasts_jump_checked/$D/forecast.csv; U=$F
  timeout 300 $PY $T/code/reading_jump_check_v3.py --levels $O/forecasts/$D/levels.pkl --limits $T/reading_jump_limits_from_records_2010_2023.csv --forecast $F --out $J --factor 2.0 --floor 0.5 --hours 72 --despike on --common $R/repo_despike_20261118/scripts/data >> $L 2>&1
  [ -e $J ] && U=$J
  X=$O/forecasts_gauges_not_used/$D/forecast.csv
  timeout 120 $PY $T/code/forecast_without_gauges_v1.py --forecast $U --gauges $T/gauges_not_used.csv --out $X >> $L 2>&1
  [ -e $X ] && U=$X
  OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 timeout 1500 $PY $T/code/floodmap_cycle_v18.py --forecast $U --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
    --model $P/all_control_points_v1/model_whole_grid/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
    --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v6/cells.npz --marsh-ground-below 1.0 --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --wind-cache $T/wind --wind-module $R/repo/scripts/operational \
    --water-tie $P/water_tie_v3/added_to_the_water_blocks_ocean_cut_at_200m.npz --map-box -94.11 -88.39 28.74 31.15 --water-ocean --floodway $P/floodway_v1/floodway_south_of_30N.npz --floodway-min-gauges 6 --out $O/floodmaps 2>&1 | grep -v findfont >> $L
  echo "$D: forecast ok, map from $(basename $(dirname $(dirname $U))) $([ -e $O/floodmaps/$D/floodmap.nc ] && echo ok || echo FAILED), $(( $(date -u +%s) - t0 )) s"
}
export -f one; export R T P PY OP O LV
one $l                                          # the newest forecast time alone first: it fills the caches of the hours the others share
for ((t = f; t < l; t += 3600)); do echo $t; done | xargs -P $PAR -I{} bash -c 'one {}'
echo finished; date -u > $O/run.done
