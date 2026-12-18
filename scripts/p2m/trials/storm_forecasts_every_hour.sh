#!/bin/bash
# The water-level forecast (the model in use: mean of five, runs/v15r_mean5) from every hour of a past storm, made afterwards as
# the hourly forecasts of Tropical Storm Bertha were (scripts/bertha_case/forecasts_every_hour.sh): one fetch of the water levels
# of the whole period, every forecast time takes only the readings up to itself; wind and rain from the archives as the
# forecast program takes them. For the flood maps of Galveston100m (Hurricane Nicholas, 2021) and Texas100m (Hurricane Harvey,
# 2017) driven by the forecast 1 to 6 h ahead, in the same form as Louisiana100m (Hurricane Francine).
# Both storms lie inside the training years of the water-level model (to the end of 2022): these forecasts are not an
# independent test of the water-level model.
# Usage: bash storm_forecasts_every_hour.sh OUT "FETCH_BEGIN" "FETCH_END" "FIRST" "LAST"      (UTC, e.g. "2021-09-08 23:00")
# Everything is written into OUT (new folder); nothing is scheduled, nothing goes to any product. No numerical model is run.
set -u
R=/data/ywan245/subdomainLSTM; T=$1; FB=$2; FE=$3; FIRST=$4; LAST=$5; PY=$R/venv/bin/python
cd $R/repo_despike_20261118/scripts/operational || exit 1
L=$T/run.log; mkdir -p $T/levels $T/cache/wind $T/cache/rain $T/forecasts
LV=$T/levels/levels.pkl
for n in 1 2 3 4 5 6; do
  [ -e $LV ] && break
  timeout 2400 $PY fetch_levels_span.py --model $R/runs/v15r_mean5 --begin "$(date -u -d "$FB" +%Y-%m-%dT%H)" --end "$(date -u -d "$FE" +%Y-%m-%dT%H):59" --out $LV 2>&1 | tail -1 | cut -c1-220 >> $L
  [ -e $LV ] || sleep 90
done
[ -e $LV ] || { echo "the water levels could not be fetched" >> $L; exit 1; }
ok=0; n=0
for ((t = $(date -u -d "$FIRST" +%s); t <= $(date -u -d "$LAST" +%s); t += 3600)); do
  C=$(date -u -d "@$t" +%Y-%m-%dT%H); D=$(date -u -d "@$t" +%Y%m%dT%H); n=$((n + 1))
  [ -e $T/forecasts/$D/forecast.csv ] || timeout 1800 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $C --out $T/forecasts --levels-all $LV --wind-cache $T/cache/wind --rain-cache $T/cache/rain 2>&1 | grep "Error\|Traceback" | tail -2 | cut -c1-300 >> $L
  [ -e $T/forecasts/$D/forecast.csv ] && ok=$((ok + 1))
  echo "$(date -u '+%Y-%m-%d %H:%M:%S') UTC  $D  done $ok of $n" >> $L
  [ -n "${ONLY_FIRST:-}" ] && break
done
echo "finished: $ok of $n forecast times" >> $L; [ -n "${ONLY_FIRST:-}" ] || date > $T/run.done
