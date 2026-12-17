#!/bin/bash
# Mapping model of Louisiana100m for the whole grid with Tropical Storm Bertha added to the training (17 December 2026, for the
# demo of the three domains; the trial product and its mapping model p2m/all_control_points_v1 are not touched).
# Same program (code_v12/p2m_paper_v3.py), cells, parts and settings as all_control_points_v1/run_fit_1.sh; only the training
# runs differ: the Bertha hindcast, landfall plus and minus five days (241 h), is added to
#   the eleven runs of Hurricane Ida other than the hindcast, the usable hours of the operational forecasts, the Francine
#   hindcast (landfall plus and minus five days); assumed error of the inputs 0.12 m; every cell uses all 30 control points.
# Twelve parts, six side by side. Beside them one small fit for the 2,273 cells that must not learn from the operational
# forecasts (their grid differs there): Ida + Francine + Bertha.
# The 46,394 cells whose ocean depth differs in the grid of Francine are the same cells in the grid of Bertha (the two runs
# share a grid: training_storm_combinations_three_storms_v1/differ_bertha.log). They must learn from neither run, which is the
# fit that exists already, all_control_points_v1/fit_cells_differing_in_francine_without_francine: it is read, not made again.
# No numerical model is run. Only reads existing files; everything is written into all_control_points_with_bertha_v1.
cd /data/ywan245/subdomainLSTM/p2m || exit 1
PY=../venv/bin/python; W=all_control_points_with_bertha_v1; A=all_control_points_v1; M=training_storm_combinations_three_storms_v1/runs_and_series
BN=Bertha_landfall_10_days; FN=Francine_landfall_10_days
date
I="Exp2_no_wind Exp3_no_precipitation Exp4_river_only Exp5_Ida_base Exp6_absolute_base Exp7_wind_base Exp8_precipitation_base drought_river_storm drought_river_no_storm flood_river_storm flood_river_no_storm"
O="$(cat more_v1/operational_runs.txt)"; R="$I $O $FN $BN"
C="--ida $M/runs --sums $M/sums --land fit_v3/eval_Exp1_fully_coupled.npz --hours $M/hours --noise 0.12 --k 30"
[ -e $W/fit_cells_differing_in_operational_without_operational ] || $PY code_v12/p2m_paper_v3.py fit $C --area $A/area_differ_operational.npz --threads 4 --train-runs $I $FN $BN --out $W/fit_cells_differing_in_operational_without_operational > $W/fit_cells_differing_in_operational_without_operational.log 2>&1 &
for p in 1 2 3 4 5 6 7 8 9 10 11 12; do
  [ -e $W/fit_whole_grid_part$p ] || $PY code_v12/p2m_paper_v3.py fit $C --area $A/area_whole_grid_part$p.npz --threads 32 --train-runs $R --out $W/fit_whole_grid_part$p > $W/fit_whole_grid_part$p.log 2>&1 &
  if [ $p -eq 6 ]; then wait; echo "first six parts finished"; date; fi
done
wait
echo finished; date
