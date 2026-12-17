#!/bin/bash
# After whole_grid_with_bertha_fit.sh (17 December 2026): the mapping model of the whole grid with Tropical Storm Bertha in the
# training, its comparison with the numerical model, and the tie of its water level to the gauges. As
# all_control_points_v1/run_model_2.sh and run_tie_3.sh did for the mapping model in use.
#   1. the twelve parts put together; the 2,273 cells whose depth differs in the operational runs take the fit made without
#      those runs (new, with Bertha), the 46,394 cells whose depth differs in the grid of Francine and Bertha the fit made
#      without both runs (the existing all_control_points_v1/fit_cells_differing_in_francine_without_francine, only read);
#   2. against the numerical model in the form of the paper (code_v14/p2m_paper_format.py, ocean cut at the 200 m isobath), for
#      this mapping model and for the one in use, with the same inputs: Hurricane Ida (levels of the run, observed levels),
#      Hurricane Francine and Tropical Storm Bertha (levels of the run, observed levels, forecasts of lead 1 to 6 h); observed
#      levels and forecasts moved to the level of each run with the datum difference of that run itself
#      (training_storm_combinations_three_storms_v1/inputs_*_own_datum*.npz);
#   3. the fixed amount per 400 m water block that ties the water level of this mapping model to the gauges, made as
#      p2m/water_tie_v3 was made for the mapping model in use (floodmap_click_data.py --tie --tie-crms --tie-scale 20
#      --min-cells 1 --save-tie, the 22 replayed forecast times), and a copy without the blocks deeper than 200 m.
# No numerical model is run. Only reads existing files; writes into all_control_points_with_bertha_v1 and the new folder
# p2m/water_tie_with_bertha_v1.
cd /data/ywan245/subdomainLSTM/p2m || exit 1
PY=../venv/bin/python; W=all_control_points_with_bertha_v1; A=all_control_points_v1; T3=training_storm_combinations_three_storms_v1; M=$T3/runs_and_series
until grep -qE "^finished$|failed" $W/run_fit_1.out; do sleep 60; done
grep -q failed $W/run_fit_1.out && { echo "the fit failed"; exit 1; }
date
parts=""; for p in 1 2 3 4 5 6 7 8 9 10 11 12; do [ -e $W/fit_whole_grid_part$p/model.npz ] || { echo "part $p has no model"; exit 1; }; parts="$parts $W/fit_whole_grid_part$p/model.npz"; done
[ -e $W/fit_cells_differing_in_operational_without_operational/model.npz ] || { echo "the small fit has no model"; exit 1; }
[ -e $W/model_whole_grid ] || $PY code_v15/p2m_put_together.py --parts $parts --other $W/fit_cells_differing_in_operational_without_operational/model.npz $A/fit_cells_differing_in_francine_without_francine/model.npz \
  --cells $A/area_differ_operational.npz:area $A/area_differ_francine.npz:area --out $W/model_whole_grid --check 5000 > $W/model_whole_grid.log 2>&1 || { echo "putting together failed"; exit 1; }
echo "model ready"; date

# 3 first (short), so that the maps of the demo can be made while the comparisons run
cd /data/ywan245/subdomainLSTM || exit 1
TW=p2m/water_tie_with_bertha_v1
if [ ! -e $TW ]; then
  mkdir $TW || exit 1
  T="--levels p2m/marsh_left_out_v2_levels.npz --cells p2m/map_v6/cells.npz --replays floodmap_trial/replay_verified_22_times_ground_passing/maps --dataset data/dataset_v6 --sums p2m/more_v1/sums --ida p2m/more_v1/runs --land p2m/fit_v3/eval_Exp1_fully_coupled.npz --leveed p2m/levee_v1/leveed_area_mask.npz --table repo/config/operational_stations_grid_datum.csv --code floodmap_trial/code --tie --tie-crms --tie-scale 20 --min-cells 1 --box -99 -80 20 40"
  nice venv/bin/python p2m/code_v15/floodmap_click_data.py $T --model p2m/$W/model_whole_grid/model.npz --save-tie $TW/added_to_the_water_blocks.npz --times 20240828T05 20240911T18 2> $TW/run.log > /dev/null; echo "tie exit $?"
  venv/bin/python - $TW <<'PYEOF' > $TW/ocean_cut_at_200m.log 2>&1
import sys
import numpy as np
d = sys.argv[1]
z = np.load(f"{d}/added_to_the_water_blocks.npz", allow_pickle=True); g = np.load("p2m/whole_domain_v1/grid_coarse_400m.npz"); R, C = int(z["rows"]), int(z["cols"]); assert g["ocean_depth"].shape == (R, C), (g["ocean_depth"].shape, R, C)
deep = ((g["ocean_model_share"] > 0.5) & (np.nan_to_num(g["ocean_depth"]) > 200.0)).ravel(); keep = ~deep[z["block"]]; o = {k: z[k] for k in z.files}; o["block"] = z["block"][keep]; o["added_m"] = z["added_m"][keep]; o["ocean_cut_at_isobath_m"] = 200.0
np.savez_compressed(f"{d}/added_to_the_water_blocks_ocean_cut_at_200m.npz", **o)
print(f"water blocks {len(keep):,}, deeper than 200 m and left out {int((~keep).sum()):,}, kept {int(keep.sum()):,}; added {np.nanmin(o['added_m']):+.2f} to {np.nanmax(o['added_m']):+.2f} m, median {np.nanmedian(o['added_m']):+.2f} m")
PYEOF
  echo "cut exit $?"
fi
date; echo "tie ready"

# 2
cd /data/ywan245/subdomainLSTM/p2m || exit 1
export OMP_NUM_THREADS=8
C="--ida $M/runs --land fit_v3/eval_Exp1_fully_coupled.npz --hull paper_v1/prediction_area_hull.npz --isobath 200"
IF=$T3/inputs_francine_own_datum.npz; IB=$T3/inputs_bertha_own_datum_with_forecasts.npz
RUNL="fed with the levels of the run"; OBSL="fed with observed levels"
for v in with_bertha in_use; do
  m=$W/model_whole_grid/model.npz; [ $v = in_use ] && m=$A/model_whole_grid/model.npz
  [ -e $W/compare_francine_mapping_model_$v ] || $PY code_v14/p2m_paper_format.py $C --model $m --run Francine_landfall_10_days --inputs $IF:run $IF:lead0 $IF:lead1 $IF:lead2 $IF:lead3 $IF:lead4 $IF:lead5 $IF:lead6 --names "$RUNL" "$OBSL" 1-h 2-h 3-h 4-h 5-h 6-h \
    --input-times $IF:times --landfall 2024-09-11T22 --out $W/compare_francine_mapping_model_$v > $W/compare_francine_mapping_model_$v.log 2>&1 &
  [ -e $W/compare_bertha_mapping_model_$v ] || $PY code_v14/p2m_paper_format.py $C --model $m --run Bertha_landfall_10_days --inputs $IB:run $IB:lead0 $IB:lead1 $IB:lead2 $IB:lead3 $IB:lead4 $IB:lead5 $IB:lead6 --names "$RUNL" "$OBSL" 1-h 2-h 3-h 4-h 5-h 6-h \
    --input-times $IB:times --landfall 2026-07-22T19 --out $W/compare_bertha_mapping_model_$v > $W/compare_bertha_mapping_model_$v.log 2>&1 &
  [ -e $W/compare_ida_mapping_model_$v ] || $PY code_v14/p2m_paper_format.py $C --model $m --run Exp1_fully_coupled --inputs $M/sums/sums_Exp1_fully_coupled.npz:X obs_v3/x_observed.npy --names "$RUNL" "$OBSL" \
    --landfall 2021-08-29T17 --out $W/compare_ida_mapping_model_$v > $W/compare_ida_mapping_model_$v.log 2>&1 &
  wait
  echo "comparisons of the mapping model $v finished"; date
done
echo finished; date
