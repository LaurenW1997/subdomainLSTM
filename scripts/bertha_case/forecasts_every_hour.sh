#!/bin/bash
# Bertha case: the water-level forecast (the model in use: mean of five, runs/v15r_mean5) from every hour of the ten days around
# the landfall of Tropical Storm Bertha (2026-07-22 19:00 UTC), made afterwards as the hourly forecasts of the tests were
# (operational/hourly_fill.sh): one fetch of the water levels of the whole period, every forecast time takes only the readings
# up to itself; wind and rain from the archive of HRRR and MRMS as the forecast program takes them. July 2026 is in no training
# of the water-level model. Forecast times 2026-07-17 13:00 to 2026-07-27 19:00 UTC (247), so that every valid hour of
# landfall plus and minus five days has a forecast of every lead 1 to 6 h.
# Everything is written into this folder (bertha_case/forecast_v1); nothing is scheduled, nothing goes to any product.
# The forecast program is the one the trial product used (repo_despike_20261118), only read.
set -u
R=/data/ywan245/subdomainLSTM; T=$R/bertha_case/forecast_v1; PY=$R/venv/bin/python
cd $R/repo_despike_20261118/scripts/operational
L=$T/run.log; mkdir -p $T/levels $T/cache/wind $T/cache/rain $T/forecasts
LV=$T/levels/levels_20260713T09_20260728T02.pkl
for n in 1 2 3 4 5 6; do
  [ -e $LV ] && break
  timeout 1500 $PY fetch_levels_span.py --model $R/runs/v15r_mean5 --begin 2026-07-13T09 --end 2026-07-28T02:59 --out $LV 2>&1 | tail -1 | cut -c1-220 >> $L
  [ -e $LV ] || sleep 90
done
[ -e $LV ] || { echo "the water levels could not be fetched" >> $L; exit 1; }
ok=0; n=0
for ((t = $(date -u -d "2026-07-17 13:00" +%s); t <= $(date -u -d "2026-07-27 19:00" +%s); t += 3600)); do
  C=$(date -u -d "@$t" +%Y-%m-%dT%H); D=$(date -u -d "@$t" +%Y%m%dT%H); n=$((n + 1))
  [ -e $T/forecasts/$D/forecast.csv ] || timeout 1800 $PY forecast.py --model $R/runs/v15r_mean5 --cycle $C --out $T/forecasts --levels-all $LV --wind-cache $T/cache/wind --rain-cache $T/cache/rain 2>&1 | grep "Error\|Traceback" >> $L
  [ -e $T/forecasts/$D/forecast.csv ] && ok=$((ok + 1))
  echo "$(date -u '+%Y-%m-%d %H:%M:%S') UTC  $D  done $ok of $n" >> $L
done
echo "finished: $ok of $n forecast times" >> $L; date > $T/run.done
