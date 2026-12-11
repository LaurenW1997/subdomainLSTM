#!/bin/bash
# Mapping model for the water cells that the rule of the paper left without a model (10 December 2026).
# In the mapping model of the whole grid (all 30 control points per cell) 1,103 km2 of cells that hold water in normal
# conditions are 'low flood risk' and have no model: shallow bays that fall dry in a few hours of a storm. They get a model
# here (code_v16/p2m_fit_water_cells_seldom_dry.py: the three models of the paper, chosen over all five folds), with the
# training of the existing model:
#   the eleven runs of Hurricane Ida other than the hindcast, the usable hours of the operational forecasts, the Francine
#   hindcast (landfall plus and minus five days); assumed error of the inputs 0.12 m; all 30 control points.
#   Cells whose depth differs in the operational runs are fitted without those runs, cells whose depth differs in the
#   Francine run without that run, as in the existing model.
# Then: the existing model with these cells taking their new models (code_v15/p2m_put_together.py, nothing else changes),
# and the comparison with the numerical model in the form of the paper for Hurricane Francine and Hurricane Ida.
# No numerical model is run. Only reads existing files; everything is written into water_cells_seldom_dry_v1.
cd /data/ywan245/subdomainLSTM/p2m
PY=../venv/bin/python; W=water_cells_seldom_dry_v1; A=all_control_points_v1; M=more_v1; I=fcmap_v3/inputs.npz
$PY $W/make_areas.py > $W/make_areas.log 2>&1 || { echo "areas failed"; exit 1; }
IDA="Exp2_no_wind Exp3_no_precipitation Exp4_river_only Exp5_Ida_base Exp6_absolute_base Exp7_wind_base Exp8_precipitation_base drought_river_storm drought_river_no_storm flood_river_storm flood_river_no_storm"
O="$(cat more_v1/operational_runs.txt)"; R="$IDA $O Francine_landfall_10_days"
C="--ida more_v1/runs --sums more_v1/sums --land fit_v3/eval_Exp1_fully_coupled.npz --hours more_v1/hours --noise 0.12 --k 30"
F=code_v16/p2m_fit_water_cells_seldom_dry.py
$PY $F $C --area $W/area_water_cells_without_model.npz --threads 32 --train-runs $R --out $W/fit_water_cells_without_model > $W/fit_water_cells_without_model.log 2>&1 &
$PY $F $C --area $W/area_water_cells_without_model_differing_in_operational.npz --threads 4 --train-runs $IDA Francine_landfall_10_days --out $W/fit_water_cells_without_model_differing_in_operational_without_operational > $W/fit_water_cells_without_model_differing_in_operational_without_operational.log 2>&1 &
$PY $F $C --area $W/area_water_cells_without_model_differing_in_francine.npz --threads 8 --train-runs $IDA $O --out $W/fit_water_cells_without_model_differing_in_francine_without_francine > $W/fit_water_cells_without_model_differing_in_francine_without_francine.log 2>&1 &
wait
others=""; cells=""
for n in water_cells_without_model:fit_water_cells_without_model water_cells_without_model_differing_in_operational:fit_water_cells_without_model_differing_in_operational_without_operational water_cells_without_model_differing_in_francine:fit_water_cells_without_model_differing_in_francine_without_francine; do
  a=${n%%:*}; f=${n##*:}
  if [ -e $W/$f/model.npz ]; then others="$others $W/$f/model.npz"; cells="$cells $W/area_$a.npz:area"; else grep -q "no cell in the area" $W/$f.log || { echo "fit $f failed"; exit 1; }; echo "no cell: $a"; fi
done
echo "fits finished"
$PY code_v15/p2m_put_together.py --parts $A/model_whole_grid/model.npz --other $others --cells $cells --out $W/model_whole_grid --check 5000 > $W/model_whole_grid.log 2>&1 || { echo "putting together failed"; exit 1; }
$PY $W/mark_cells_with_a_new_model.py > $W/mark_cells_with_a_new_model.log 2>&1 || { echo "marking failed"; exit 1; }
echo "model ready"
export OMP_NUM_THREADS=8
C="--ida $M/runs --land fit_v3/eval_Exp1_fully_coupled.npz --model $W/model_whole_grid/model.npz --hull paper_v1/prediction_area_hull.npz --isobath 200"
G1="water cells that got a model on 10 December 2026=$W/cells_with_a_new_model.npz:area"
G2="water cells without a model before 10 December 2026=$W/area_all_water_cells_without_model.npz:area"
$PY code_v16/p2m_paper_format.py $C --groups "$G1" "$G2" --run Francine_landfall_10_days --inputs $I:lead1 $I:lead2 $I:lead3 $I:lead4 $I:lead5 $I:lead6 $I:lead0 --names 1-h 2-h 3-h 4-h 5-h 6-h "fed with observed levels" \
  --input-times $I:times --landfall 2024-09-11T22 --out $W/francine_whole_grid > $W/francine_whole_grid.log 2>&1 &
$PY code_v16/p2m_paper_format.py $C --groups "$G1" "$G2" --run Exp1_fully_coupled --inputs obs_v3/x_observed.npy --names "fed with observed levels" \
  --landfall 2021-08-29T17 --out $W/ida_whole_grid > $W/ida_whole_grid.log 2>&1 &
wait
echo finished
