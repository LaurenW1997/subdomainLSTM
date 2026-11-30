#!/bin/bash
# Flood map trial, scoring on a schedule: 7 h 20 min after every forecast time of floodmap_auto.sh, when the six forecast hours
# have been observed, the water-level forecast of that time is compared with the observations (verify_cycle.py) and the result
# is added to one table. This is the error of the inputs of the flood map; the depth of the map itself cannot be scored in real
# time (the marsh gauges are not real-time). Everything stays in floodmap_trial/verify/ under the user's account on sv7.
#   verify/<forecast time>/        verification.csv (per station and lead), verification.json
#   verify/summary_all_cycles.csv  per forecast time and lead: all stations, the control points of the mapping model, the gauges of the marsh half
# A forecast time that has been scored is not scored again. The script does nothing after STOP.
set -u
R=/data/ywan245/subdomainLSTM; T=$R/floodmap_trial; PY=$R/venv/bin/python; V=${FLOODMAP_SCORE_DIR:-$T/verify}
STOP="2026-12-15 08:00"                         # UTC: after the last forecast time of floodmap_auto.sh has been scored
now=$(date -u +%s)
[ "$now" -gt "$(date -u -d "$STOP" +%s)" ] && exit 0
mkdir -p $T/log $V
exec 9> $T/log/lock.score; flock -n 9 || exit 0
c=$(( (now - 7 * 3600) / 21600 * 21600 ))       # the forecast time whose six hours have just been observed
[ -n "${FLOODMAP_CYCLE:-}" ] && c=$(date -u -d "${FLOODMAP_CYCLE/T/ }:00" +%s)      # FLOODMAP_CYCLE=YYYY-MM-DDTHH: a trial by hand
D=$(date -u -d "@$c" +%Y%m%dT%H); L=$T/log/${D}_score.log
[ -e $T/forecasts/$D/forecast.csv ] || { echo "$(date -u '+%Y-%m-%d %H:%M') UTC: no forecast of $D, nothing to score" >> $L; exit 0; }
[ -e $V/$D/verification.json ] && exit 0
mkdir -p $V/$D && cp -n $T/forecasts/$D/forecast.csv $V/$D/
echo "=== scoring $D, started $(date -u '+%Y-%m-%d %H:%M:%S') UTC" >> $L
cd $R/repo/scripts/operational
timeout 1500 $PY verify_cycle.py --dir $V/$D >> $L 2>&1; a=$?
[ -e $V/$D/verification.json ] && $PY $T/code/floodmap_score_summary.py --dir $V/$D --controls $R/p2m/more_v1/sums/controls_used.csv --marsh-model $R/p2m/marsh_v9/model.npz --table $V/summary_all_cycles.csv >> $L 2>&1
echo "=== done: exit $a" >> $L

# crontab of the user on sv7 (the server clock is UTC-6; the hours are local, the minutes are the same in UTC):
#   20 1,7,13,19 * * * /bin/bash /data/ywan245/subdomainLSTM/floodmap_trial/floodmap_score.sh >> /data/ywan245/subdomainLSTM/floodmap_trial/log/cron.log 2>&1
