#!/bin/bash
# Flood maps of the three domains (Louisiana100m, Galveston100m, Texas100m) from one forecast of the water-level model (LSTM):
# the whole chain for given forecast times, from this folder alone. Every model, table and program it uses lies in this folder;
# nothing outside it is read except the public data services (USGS, NOAA CO-OPS, NOAA archives on AWS). See README.txt.
#
# Usage: bash make_forecast_time.sh OUT YYYY-MM-DDTHH [YYYY-MM-DDTHH ...]        (forecast times in UTC, any order)
#   OUT             folder for everything this run writes (made if it is not there; a forecast time that is there already is
#                   not made again, so OUT can be kept from run to run)
# Environment (all optional):
#   PYTHON          the Python to use (default python3; packages in requirements.txt)
#   MEMBERS         1 (default) = also the ensemble members: the same forecast with the wind and rain of the next 6 h from
#                   each of PRODUCTS, and the three maps of every member; 0 = the forecast of the product only
#   PRODUCTS        default "HRRR RAP GFS"
#   PAGE            1 (default) = also the page data (400 m blocks of the three domains, river level between gauges of
#                   Galveston100m and Texas100m, members) and the page of these forecast times; 0 = maps only
#   LOUISIANA_MODEL with_bertha (default) or without_bertha: which mapping model of Louisiana100m (README.txt)
#   CACHE           folder for the wind and rain already fetched (default OUT/cache); PROCS parallel downloads (default 8);
#                   PARALLEL maps of the members made at once (default 6)
# Written per forecast time <t> = YYYYmmddTHH:
#   OUT/forecasts/<t>/forecast.csv             forecast of the water-level model at the gauges, 1 to 6 h ahead (levels.pkl: readings)
#   OUT/forecasts_jump_checked/<t>/, OUT/forecasts_gauges_not_used/<t>/    the copies the map of Louisiana100m is made from
#   OUT/louisiana100m/<t>/floodmap.nc   OUT/galveston100m/<t>/floodmap.nc   OUT/texas100m/<t>/floodmap.nc   (and png, json)
#   OUT/members/member_<product>/{louisiana100m,galveston100m,texas100m}/<t>/floodmap.nc
#   OUT/page/<newest t>.../page.html           the page of the forecast times of this call
#   OUT/status.csv, OUT/log/                   one line per forecast time; what the programs printed
# A forecast time whose water-level forecast fails (the USGS service closes the connection at times) is left out and
# reported; it is not tried again here.
set -u
K=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[ $# -ge 2 ] || { echo "usage: bash make_forecast_time.sh OUT YYYY-MM-DDTHH [YYYY-MM-DDTHH ...]"; exit 2; }
mkdir -p "$1" || exit 2; O=$(cd "$1" && pwd); shift
PY=${PYTHON:-python3}; MEMBERS=${MEMBERS:-1}; PAGE=${PAGE:-1}; PRODUCTS=${PRODUCTS:-"HRRR RAP GFS"}; LAST=${PRODUCTS##* }
LOUISIANA_MODEL=${LOUISIANA_MODEL:-with_bertha}; CACHE=${CACHE:-$O/cache}; PROCS=${PROCS:-8}; PAR=${PARALLEL:-6}
W=$K/code/water_level_model/scripts; F=$K/code/flood_map; G=$K/code/page; M=$K/models
LA=$M/louisiana100m; GA=$M/galveston100m; TX=$M/texas100m; LM=$LA/mapping_model_$LOUISIANA_MODEL
[ -e $LM/model.npz ] && [ -e $LM/water_tie.npz ] || { echo "no mapping model $LM"; exit 2; }
for C in "$@"; do [[ $C =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}$ ]] || { echo "forecast time $C is not YYYY-MM-DDTHH"; exit 2; }; done
mkdir -p $O/log $O/forecasts $CACHE
exec 9> $O/log/lock; flock -n 9 || { echo "another run is writing to $O"; exit 1; }
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-16} OPENBLAS_NUM_THREADS=${OPENBLAS_NUM_THREADS:-16} MKL_NUM_THREADS=${MKL_NUM_THREADS:-16}
iso() { echo "${1:0:4}-${1:4:2}-${1:6:2}T${1:9:2}"; }

maps() {   # the three maps from B/forecasts/<t>/forecast.csv into B/<domain>/<t>; $3 = log, $4 = readings (levels.pkl)
  local B=$1 t=$2 L=$3 LV=$4; local Fc=$B/forecasts/$t/forecast.csv U J N
  [ -e $Fc ] || return 1
  if [ ! -e $B/louisiana100m/$t/floodmap.nc ]; then
    U=$Fc; J=$B/forecasts_jump_checked/$t/forecast.csv          # a gauge whose reading jumped counts as missing
    [ -e $J ] || timeout 300 $PY $F/reading_jump_check.py --levels $LV --limits $LA/reading_jump_limits_from_records_2010_2023.csv --forecast $Fc --out $J \
        --factor 2.0 --floor 0.5 --hours 72 --despike on --common $W/data >> $L 2>&1
    [ -e $J ] && U=$J || echo "jump check failed: the map is made from the forecast as it is" >> $L
    N=$B/forecasts_gauges_not_used/$t/forecast.csv              # the gauges of gauges_not_used.csv count as missing
    [ -e $N ] || timeout 120 $PY $F/forecast_without_gauges.py --forecast $U --gauges $LA/gauges_not_used.csv --out $N >> $L 2>&1
    [ -e $N ] && U=$N
    echo "--- Louisiana100m from $U" >> $L
    timeout 1500 $PY $F/floodmap_cycle.py --forecast $U --sums $LA/control_points --offsets $LA/control_point_offsets.csv --table $LA/stations_grid_datum.csv \
      --model $LM/model.npz --ida $LA/grid --land $LA/land.npz --marsh-model $LA/marsh_level_model.npz --marsh-cells $LA/marsh_cells_whole_grid.npz --marsh-ground-below 1.0 \
      --bounds-table $LA/control_point_bounds.csv --trench-cells $LA/trench_cells_beside_levees.npz --wind-cache $CACHE/marsh_wind --wind-module $W/operational \
      --water-tie $LM/water_tie.npz --map-box -94.11 -88.39 28.74 31.15 --water-ocean --floodway $LA/floodway_south_of_30N.npz --floodway-min-gauges 6 \
      --out $B/louisiana100m 2>&1 | grep -v findfont >> $L
  fi
  [ -e $B/galveston100m/$t/floodmap.nc ] || timeout 1500 $PY $F/floodmap_cycle_packed.py --domain Galveston100m --forecast $Fc --controls $GA/control_points \
      --model $GA/model.npz --land $GA/land.npz --grid $GA/grid.npz --water-tie $GA/water_tie.npz --out $B/galveston100m 2>&1 | grep -v findfont >> $L
  [ -e $B/texas100m/$t/floodmap.nc ] || timeout 1500 $PY $F/floodmap_cycle_packed.py --domain Texas100m --forecast $Fc --controls $TX/control_points \
      --model $TX/model.npz --land $TX/land.npz --grid $TX/grid.npz --add 0.35 --add-at tide --water-tie $TX/water_tie.npz --out $B/texas100m 2>&1 | grep -v findfont >> $L
  local ok="" d; for d in louisiana100m galveston100m texas100m; do [ -e $B/$d/$t/floodmap.nc ] && ok="$ok $d"; done
  echo "$ok"
}
page_data() {   # $1 = folder with the three map folders and forecasts/, $2 = output file, $3 = log; the forecast times newest first
  [ -e $2 ] || $PY $G/floodmap_three_domains_data.py --domain Louisiana100m=$1/louisiana100m --domain Galveston100m=$1/galveston100m --domain Texas100m=$1/texas100m \
      --land Louisiana100m=$LA/land.npz --land Galveston100m=$GA/land.npz --land Texas100m=$TX/land.npz --forecasts $1/forecasts --times $made --out $2 > $3 2>&1
}

# 1  the forecast of the product and its three maps, one forecast time after the other (oldest first)
made=""
[ -e $O/status.csv ] || echo "written_utc,forecast_time,exit_forecast,gauges_with_a_forecast,maps_made,seconds" > $O/status.csv
for C in $(for C in "$@"; do echo $C; done | sort -u); do
  t=${C//-/}; L=$O/log/$t.log; t0=$(date -u +%s); a=skipped
  echo "=== forecast time $C, started $(date -u '+%Y-%m-%d %H:%M:%S') UTC, mapping model of Louisiana100m: $LOUISIANA_MODEL" >> $L
  if [ ! -e $O/forecasts/$t/forecast.csv ]; then
    (cd $W/operational && timeout 2400 $PY forecast.py --model $M/water_level_model --cycle $C --out $O/forecasts --wind-cache $CACHE/forecast_wind --rain-cache $CACHE/forecast_rain) >> $L 2>&1; a=$?
  fi
  Fc=$O/forecasts/$t/forecast.csv
  [ -e $Fc ] || { echo "$t: no forecast (exit $a), left out"; echo "$(date -u +%Y-%m-%dT%H:%M:%S),$t,$a,0,,$(( $(date -u +%s) - t0 ))" >> $O/status.csv; continue; }
  n=$($PY -c "import pandas as pd, sys; print(int((pd.read_csv(sys.argv[1]).status == 'ok').sum()))" $Fc 2>/dev/null || echo 0)
  ok=$(maps $O $t $L $O/forecasts/$t/levels.pkl)
  echo "$t: $n gauges with a forecast; maps$ok; $(( $(date -u +%s) - t0 )) s"
  echo "$(date -u +%Y-%m-%dT%H:%M:%S),$t,$a,$n,$(echo $ok | tr ' ' '+'),$(( $(date -u +%s) - t0 ))" >> $O/status.csv
  [ "$(echo $ok | wc -w)" = 3 ] && made="$t $made"
done
made=$(echo $made); [ -n "$made" ] || { echo "no forecast time made"; exit 1; }
echo "forecast times with the three maps (newest first): $made"
newest=${made%% *}; oldest=${made##* }

# 2  the ensemble members: wind and rain of the next 6 h from other products, the same readings, the same three maps
E=$O/members
if [ "$MEMBERS" = 1 ]; then
  mkdir -p $E/log $E/forecasts; S=$E/products_${oldest}_to_${newest}
  if [ ! -e $S/${LAST}_members.npz ]; then
    e=$(date -u -d "$(iso $newest | tr T ' '):00 1 hour" +%Y-%m-%dT%H)
    (cd $W/data && $PY forecast_products.py --stations $M/water_level_model/stations.csv --out $S --products $PRODUCTS --period members $(iso $oldest) $e --procs $PROCS 2>&1 | grep -v -E "^  [0-9]+ of" | cut -c1-260) > $E/log/products_${oldest}_to_${newest}.log
  fi
  mm=""
  for t in $made; do
    if [ ! -e $E/forecasts/$t/forecast_$LAST.csv ] && [ -e $S/${LAST}_members.npz ]; then
      (cd $W/operational && timeout 2400 $PY forecast.py --model $M/water_level_model --cycle $(iso $t) --out $E/forecasts --inputs-from $O/forecasts --wind-cache $CACHE/forecast_wind --rain-cache $CACHE/forecast_rain \
         --future-products $(for p in $PRODUCTS; do echo -n "$p=$S/${p}_members.npz "; done) > $E/log/forecast_$t.log 2>&1)
    fi
    [ -e $E/forecasts/$t/forecast_$LAST.csv ] && mm="$mm $t" || echo "$t: no forecast of the members"
  done
  member() {
    local p=$1 t=$2; local B=$E/member_$p t0=$(date -u +%s); mkdir -p $B/forecasts/$t
    [ -e $B/forecasts/$t/forecast.csv ] || { cp $E/forecasts/$t/forecast_$p.csv $B/forecasts/$t/forecast.csv; ln -s $O/forecasts/$t/levels.pkl $B/forecasts/$t/levels.pkl; }
    echo "$p $t: maps$(OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 maps $B $t $E/log/map_${p}_$t.log $O/forecasts/$t/levels.pkl), $(( $(date -u +%s) - t0 )) s"
  }
  export -f maps member; export K O E PY W F G M LA GA TX LM CACHE
  for t in $mm; do for p in $PRODUCTS; do echo "$p $t"; done; done | xargs -r -P $PAR -L 1 bash -c 'member $0 $1'
fi

# 3  the page data and the page of the forecast times of this call
if [ "$PAGE" = 1 ]; then
  Q=$O/page/$(echo $made | tr ' ' '_'); R=$M/river_line; mkdir -p $Q
  river() { [ -e $2 ] || $PY $G/river_line_into_page_data.py --data $1 --dir $R --gauges $R/river_gauges_with_network.csv --not-tied $R/gauges_against_the_terrain_line.csv --out $2 >> $Q/river_line.log 2>&1; }
  page_data $O $Q/product.json.gz $Q/page_data_product.log; river $Q/product.json.gz $Q/product_with_rivers.json.gz; D=$Q/product_with_rivers.json.gz
  if [ "$MEMBERS" = 1 ] && [ "$(echo $mm)" = "$made" ]; then
    mem=""
    for p in $PRODUCTS; do
      page_data $E/member_$p $Q/member_$p.json.gz $Q/page_data_$p.log; river $Q/member_$p.json.gz $Q/member_${p}_with_rivers.json.gz
      [ -e $Q/member_${p}_with_rivers.json.gz ] && mem="$mem --member $p=$Q/member_${p}_with_rivers.json.gz"
    done
    if [ "$(echo $mem | wc -w)" = "$(( 2 * $(echo $PRODUCTS | wc -w) ))" ]; then
      [ -e $Q/with_rivers_and_members.json.gz ] || $PY $G/members_into_page_data.py --data $D $mem --out $Q/with_rivers_and_members.json.gz > $Q/members.log 2>&1
      [ -e $Q/with_rivers_and_members.json.gz ] && D=$Q/with_rivers_and_members.json.gz
    fi
  fi
  T=(); [ "$LOUISIANA_MODEL" = with_bertha ] && T=(--louisiana-training "the Ida, Francine and Bertha runs and operational forecast cycles")
  [ -e $D ] && [ ! -e $Q/page.html ] && $PY $G/floodmap_three_domains_page.py --data $D --out $Q/page.html ${T[@]+"${T[@]}"} > $Q/page.log 2>&1
  echo "page: $([ -e $Q/page.html ] && echo "$Q/page.html from $(basename $D)" || echo FAILED)"
fi
echo "all finished $(date -u '+%Y-%m-%d %H:%M:%S') UTC"
