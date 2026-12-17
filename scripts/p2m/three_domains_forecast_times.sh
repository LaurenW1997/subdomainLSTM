#!/bin/bash
# Demo of the three domains: forecast times made by hand on sv7, the whole chain in one script (new folders only; nothing of the
# trial product or of the forecast times made before is written to, nothing is scheduled, nothing goes to the operational system).
# Per forecast time, exactly as the demo was made on 16 December 2026 (README_2.txt to README_6.txt of three_domains_demo_v1):
#   Louisiana100m  floodmap_trial/floodmap_auto_v20.sh with FLOODMAP_OUT (water-level forecast, jump check, gauges not used, map)
#   Galveston100m  code/floodmap_cycle_packed_v3.py, water level tied to the gauges
#   Texas100m      code/floodmap_cycle_packed_v3.py, 0.35 m added back at the tide gauges, water level tied to the gauges
# then the page data of the three domains (code/floodmap_three_domains_data_v4.py) and, with MEMBERS=1, the ensemble members
# (code/ensemble_three_domains_members_v1.sh into OUT/ensemble_hrrr_rap_gfs).
# A forecast time whose water-level forecast fails (the USGS service closes the connection at times) is left out; it is not
# tried again here.
# Usage: bash three_domains_forecast_times.sh OUT "YYYYmmddTHH YYYYmmddTHH ..." NAME      (forecast times newest first;
#        the page data are written to OUT/page_data/NAME.json.gz)
set -u
R=/data/ywan245/subdomainLSTM; PY=$R/venv/bin/python; D=$R/three_domains_demo_v1; M=$R/p2m/galveston_texas_mapping_models_from_qbd_v1; G=$M/p2m_galveston_v1; X=$M/p2m_texas_v1
O=$1; TIMES=$2; NAME=$3
mkdir -p $O/log $O/page_data
iso() { echo "${1:0:4}-${1:4:2}-${1:6:2}T${1:9:2}"; }
export OMP_NUM_THREADS=16 OPENBLAS_NUM_THREADS=16 MKL_NUM_THREADS=16
made=""
for t in $(for t in $TIMES; do echo $t; done | sort); do
  t0=$(date -u +%s)
  FLOODMAP_OUT=$O/louisiana FLOODMAP_CYCLE=$(iso $t) bash $R/floodmap_trial/floodmap_auto_v20.sh
  F=$O/louisiana/forecasts/$t/forecast.csv
  [ -e $F ] && [ -e $O/louisiana/floodmaps/$t/floodmap.nc ] || { echo "$t: no forecast or no map of Louisiana100m, left out"; continue; }
  [ -e $O/galveston100m_tied/$t/floodmap.nc ] || timeout 1500 $PY $D/code/floodmap_cycle_packed_v3.py --domain Galveston100m --forecast $F --controls $G/control_points_27_kept_v1 \
      --model $G/fit_harvey_and_operational_cycles_27_control_points_all/model.npz --land $G/fit_harvey_and_operational_cycles_27_control_points_all/land.npz --grid $G/runs/grid.npz \
      --water-tie $D/galveston_water_tie_v1/added_to_the_water_blocks.npz --out $O/galveston100m_tied 2>&1 | grep -v findfont > $O/log/galveston100m_$t.log
  [ -e $O/texas100m_level_added_back_and_tied/$t/floodmap.nc ] || timeout 1500 $PY $D/code/floodmap_cycle_packed_v3.py --domain Texas100m --forecast $F --controls $X/control_points_18_control_points_v1 \
      --model $X/fit_harvey_18_control_points/model.npz --land $X/fit_harvey_18_control_points/land.npz --grid $X/runs/grid.npz --add 0.35 --add-at tide \
      --water-tie $D/texas_water_tie_v1/added_to_the_water_blocks.npz --out $O/texas100m_level_added_back_and_tied 2>&1 | grep -v findfont > $O/log/texas100m_$t.log
  ok=""; for d in louisiana/floodmaps galveston100m_tied texas100m_level_added_back_and_tied; do [ -e $O/$d/$t/floodmap.nc ] && ok="$ok ${d%%/*}"; done
  echo "$t: maps$ok, $(( $(date -u +%s) - t0 )) s"
  [ "$(echo $ok | wc -w)" = 3 ] && made="$t $made"
done
[ -n "$made" ] || { echo "no forecast time made"; exit 1; }
echo "forecast times with the three maps (newest first): $made"
J=$O/page_data/$NAME.json.gz
[ -e $J ] || (cd $R && $PY $D/code/floodmap_three_domains_data_v4.py --domain Louisiana100m=$O/louisiana/floodmaps --domain Galveston100m=$O/galveston100m_tied --domain Texas100m=$O/texas100m_level_added_back_and_tied \
   --land Louisiana100m=p2m/fit_v3/eval_Exp1_fully_coupled.npz --land Galveston100m=$G/fit_harvey_and_operational_cycles_27_control_points_all/land.npz --land Texas100m=$X/fit_harvey_18_control_points/land.npz \
   --forecasts $O/louisiana/forecasts --times $made --out $J > $O/log/page_data.log 2>&1)
echo "page data $([ -e $J ] && ls -la $J | awk '{print $5}' || echo FAILED)"
if [ "${MEMBERS:-0}" = 1 ]; then
  bash $D/code/ensemble_three_domains_members_v1.sh $O/ensemble_hrrr_rap_gfs $O/louisiana/forecasts "$made" 6
fi
echo "all finished"; date -u > $O/run.done
