#!/bin/bash
# Member forecasts at the hourly forecast times between the two forecast times of the demo, for the station figure with
# continuous 6 h lines (one line per atmospheric product). Water-level forecasts only (LSTM), no map, nothing scheduled.
# The readings are fetched by the forecast itself for each forecast time; one more forecast at the latest full hour is made
# only for its readings (the level observed afterwards). Everything goes into a new folder OUT; nothing else is written.
# Usage: bash members_hourly_forecast_times.sh ENSEMBLE_FOLDER "YYYYmmddTHH ..." [LATEST_YYYYmmddTHH]
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; PY=$R/venv/bin/python; C=$R/repo_future_products_20261215/scripts
E=$1; TIMES=$2; NOW=${3:-$(date -u +%Y%m%dT%H)}; O=$E/forecasts_hourly; PRODUCTS=${PRODUCTS:-"HRRR RAP GFS"}
[ -e $O/run.done ] && { echo "$O is finished already"; exit 1; }
mkdir -p $O/log
iso() { echo "${1:0:4}-${1:4:2}-${1:6:2}T${1:9:2}"; }
for t in $TIMES; do
  [ -e $O/$t/forecast.csv ] && continue
  s=$(date +%s)
  (cd $C/operational && OMP_NUM_THREADS=16 MKL_NUM_THREADS=16 timeout 2400 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $(iso $t) --out $O --wind-cache $T/forecast_cache/wind --rain-cache $T/forecast_cache/rain \
     --future-products $(for p in $PRODUCTS; do echo -n "$p=$E/products/${p}_demo.npz "; done) > $O/log/forecast_$t.log 2>&1)
  echo "$t: forecast $([ -e $O/$t/forecast_${PRODUCTS##* }.csv ] && echo ok || echo FAILED), $(( $(date +%s) - s )) s"
done
if [ ! -e $O/$NOW/forecast.csv ]; then
  s=$(date +%s)
  (cd $C/operational && OMP_NUM_THREADS=16 MKL_NUM_THREADS=16 timeout 2400 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $(iso $NOW) --out $O --wind-cache $T/forecast_cache/wind --rain-cache $T/forecast_cache/rain > $O/log/forecast_$NOW.log 2>&1)
  echo "$NOW (for the readings): forecast $([ -e $O/$NOW/levels.pkl ] && echo ok || echo FAILED), $(( $(date +%s) - s )) s"
fi
echo finished; date -u > $O/run.done
