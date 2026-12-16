#!/bin/bash
# Ensemble members for the demo of the three domains (sv7, by hand; new folders only, nothing of the demo or of the trial product is
# written to, nothing is scheduled). A member is the same water-level forecast (LSTM, mean of five models, the same readings) with
# the wind and rain of the six target hours from another atmospheric forecast product (forecast.py --future-products, files of
# scripts/data/forecast_products.py --period). Every member then gets the three flood maps exactly as the demo makes them:
#   Louisiana100m  jump check of the readings, gauges not used, the map program of the trial (as floodmap_auto_v20.sh)
#   Galveston100m  floodmap_cycle_packed_v3.py, water level tied to the gauges
#   Texas100m      floodmap_cycle_packed_v3.py, 0.35 m added back at the tide gauges, water level tied to the gauges
# and the page data of the three domains (floodmap_three_domains_data_v4.py).
#   step 1  wind and rain of the products at the stations            -> OUT/products
#   step 2  forecast of every forecast time with one more per product -> OUT/forecasts/<time>/forecast_<product>.csv
#   step 3  the three maps per product and forecast time              -> OUT/member_<product>/{louisiana,galveston100m,texas100m}/<time>
#   step 4  page data per product                                     -> OUT/page_data/three_domains_member_<product>.json.gz
# Usage: bash three_domains_members.sh OUT INPUTS "YYYYmmddTHH YYYYmmddTHH ..." [PARALLEL]
#   INPUTS: folder with <time>/levels.pkl and discharge.npz of the forecasts of the demo (the members read the same readings)
#   the forecast times newest first; PRODUCTS="HRRR RAP GFS" in the environment (NAM is not in the public archive after 2026-11-03)
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; P=$R/p2m; PY=$R/venv/bin/python; C=$R/repo_future_products_20261215/scripts
D=$R/three_domains_demo_v1; M=$P/galveston_texas_mapping_models_from_qbd_v1; G=$M/p2m_galveston_v1; X=$M/p2m_texas_v1
O=$1; IN=$2; TIMES=$3; PAR=${4:-6}; PRODUCTS=${PRODUCTS:-"HRRR RAP GFS"}; LAST=${PRODUCTS##* }
mkdir -p $O/log $O/forecasts $O/page_data
iso() { echo "${1:0:4}-${1:4:2}-${1:6:2}T${1:9:2}"; }
first=$(for t in $TIMES; do echo $t; done | sort | head -1); last=$(for t in $TIMES; do echo $t; done | sort | tail -1)
if [ ! -e $O/products/${LAST}_demo.npz ]; then
  e=$(date -u -d "$(iso $last | tr T ' '):00 1 hour" +%Y-%m-%dT%H)
  (cd $C/data && $PY forecast_products.py --stations $R/runs/v15r_mean5/stations.csv --out $O/products --products $PRODUCTS --period demo $(iso $first) $e --procs 24 2>&1 | grep -v -E "^  [0-9]+ of" | cut -c1-260)
fi
for p in $PRODUCTS; do [ -e $O/products/${p}_demo.npz ] || { echo "no file of $p"; exit 1; }; done
for t in $TIMES; do
  [ -e $O/forecasts/$t/forecast_$LAST.csv ] && continue
  (cd $C/operational && OMP_NUM_THREADS=16 MKL_NUM_THREADS=16 timeout 2400 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $(iso $t) --out $O/forecasts --inputs-from $IN --wind-cache $T/forecast_cache/wind --rain-cache $T/forecast_cache/rain \
     --future-products $(for p in $PRODUCTS; do echo -n "$p=$O/products/${p}_demo.npz "; done) > $O/log/forecast_$t.log 2>&1)
  echo "$t: forecast $([ -e $O/forecasts/$t/forecast_$LAST.csv ] && echo ok || echo FAILED)"
done
map() {
  p=$1; t=$2; B=$O/member_$p; L=$O/log/map_${p}_$t.log; t0=$(date -u +%s)
  F=$B/forecasts/$t/forecast.csv; mkdir -p $B/forecasts/$t $B/louisiana
  [ -e $F ] || { cp $O/forecasts/$t/forecast_$p.csv $F; ln -s $O/forecasts/$t/levels.pkl $B/forecasts/$t/levels.pkl; }
  if [ ! -e $B/louisiana/$t/floodmap.nc ]; then
    J=$B/forecasts_jump_checked/$t/forecast.csv; U=$F
    timeout 300 $PY $T/code/reading_jump_check_v3.py --levels $O/forecasts/$t/levels.pkl --limits $T/reading_jump_limits_from_records_2010_2023.csv --forecast $F --out $J --factor 2.0 --floor 0.5 --hours 72 --despike on --common $C/data >> $L 2>&1
    [ -e $J ] && U=$J
    N=$B/forecasts_gauges_not_used/$t/forecast.csv
    timeout 120 $PY $T/code/forecast_without_gauges_v1.py --forecast $U --gauges $T/gauges_not_used.csv --out $N >> $L 2>&1
    [ -e $N ] && U=$N
    OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 timeout 1500 $PY $T/code/floodmap_cycle_v18.py --forecast $U --sums $P/more_v1/sums --offsets $P/obs_v3/stations.csv --table $R/repo/config/operational_stations_grid_datum.csv \
      --model $P/all_control_points_v1/model_whole_grid/model.npz --ida $P/more_v1/runs --land $P/fit_v3/eval_Exp1_fully_coupled.npz \
      --marsh-model $P/marsh_v9/model.npz --marsh-cells $P/map_v6/cells.npz --marsh-ground-below 1.0 --bounds-table $T/control_point_bounds.csv --trench-cells $T/trench_cells_beside_levees.npz --wind-cache $T/wind --wind-module $R/repo/scripts/operational \
      --water-tie $P/water_tie_v3/added_to_the_water_blocks_ocean_cut_at_200m.npz --map-box -94.11 -88.39 28.74 31.15 --water-ocean --floodway $P/floodway_v1/floodway_south_of_30N.npz --floodway-min-gauges 6 --out $B/louisiana 2>&1 | grep -v findfont >> $L
  fi
  [ -e $B/galveston100m/$t/floodmap.nc ] || OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 timeout 1500 $PY $D/code/floodmap_cycle_packed_v3.py --domain Galveston100m --forecast $F --controls $G/control_points_27_kept_v1 \
      --model $G/fit_harvey_and_operational_cycles_27_control_points_all/model.npz --land $G/fit_harvey_and_operational_cycles_27_control_points_all/land.npz --grid $G/runs/grid.npz \
      --water-tie $D/galveston_water_tie_v1/added_to_the_water_blocks.npz --out $B/galveston100m 2>&1 | grep -v findfont >> $L
  [ -e $B/texas100m/$t/floodmap.nc ] || OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 timeout 1500 $PY $D/code/floodmap_cycle_packed_v3.py --domain Texas100m --forecast $F --controls $X/control_points_18_control_points_v1 \
      --model $X/fit_harvey_18_control_points/model.npz --land $X/fit_harvey_18_control_points/land.npz --grid $X/runs/grid.npz --add 0.35 --add-at tide \
      --water-tie $D/texas_water_tie_v1/added_to_the_water_blocks.npz --out $B/texas100m 2>&1 | grep -v findfont >> $L
  ok=""; for d in louisiana galveston100m texas100m; do [ -e $B/$d/$t/floodmap.nc ] && ok="$ok $d"; done
  echo "$p $t: maps$ok, $(( $(date -u +%s) - t0 )) s"
}
export -f map; export R T P PY C D M G X O PRODUCTS
for t in $TIMES; do for p in $PRODUCTS; do echo "$p $t"; done; done | xargs -P $PAR -L 1 bash -c 'map $0 $1'
for p in $PRODUCTS; do
  B=$O/member_$p; J=$O/page_data/three_domains_member_$p.json.gz; [ -e $J ] && continue
  (cd $R && $PY $D/code/floodmap_three_domains_data_v4.py --domain Louisiana100m=$B/louisiana --domain Galveston100m=$B/galveston100m --domain Texas100m=$B/texas100m \
     --land Louisiana100m=p2m/fit_v3/eval_Exp1_fully_coupled.npz --land Galveston100m=$G/fit_harvey_and_operational_cycles_27_control_points_all/land.npz --land Texas100m=$X/fit_harvey_18_control_points/land.npz \
     --forecasts $B/forecasts --times $TIMES --out $J > $O/log/page_data_$p.log 2>&1)
  echo "$p: page data $([ -e $J ] && ls -la $J | awk '{print $5}' || echo FAILED)"
done
echo finished; date -u > $O/run.done
