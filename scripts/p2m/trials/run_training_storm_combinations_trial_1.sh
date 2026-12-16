#!/bin/bash
# Trial (16 December 2026, question of the advisor): does the mapping model (P2M) perform differently when it is trained on
# Hurricane Ida only, on Hurricane Francine only, or on both?
# Same program, settings and sample of cells as the trial of 3 December 2026 (all_control_points_trial_v1: one cell of every
# block of 400 m of the whole grid, every cell uses all 30 control points, assumed error of the inputs 0.12 m); only the
# training runs differ:
#   ida_only        the eleven Ida runs other than the hindcast (2,915 h)
#   francine_only   the Francine hindcast, landfall +-5 days (241 h)
#   ida_francine    both (3,156 h)
# (all_control_points_trial_v1 already holds: Ida + operational forecasts, and Ida + operational forecasts + Francine = the
#  training of the product.)
# Each is compared with the numerical model in the form of the paper (code_v14/p2m_paper_format.py): Hurricane Francine fed with
# the forecasts of lead 1 to 6 h and with the observed levels, Hurricane Ida (hindcast, in no training) fed with the observed levels.
# No numerical model is run. Only reads existing files; everything is written into training_storm_combinations_trial_v1.
cd /data/ywan245/subdomainLSTM/p2m
PY=../venv/bin/python; W=training_storm_combinations_trial_v1; S=all_control_points_trial_v1; M=more_v1; I=fcmap_v3/inputs.npz
I11="Exp2_no_wind Exp3_no_precipitation Exp4_river_only Exp5_Ida_base Exp6_absolute_base Exp7_wind_base Exp8_precipitation_base drought_river_storm drought_river_no_storm flood_river_storm flood_river_no_storm"
C="--ida more_v1/runs --sums more_v1/sums --land fit_v3/eval_Exp1_fully_coupled.npz --hours more_v1/hours --noise 0.12"
date
for p in 1 2; do
  $PY code_v12/p2m_paper_v3.py fit $C --area $S/area_sample_part$p.npz --threads 32 --k 30 --train-runs $I11 --out $W/fit_ida_only_part$p > $W/fit_ida_only_part$p.log 2>&1 &
  $PY code_v12/p2m_paper_v3.py fit $C --area $S/area_sample_part$p.npz --threads 32 --k 30 --train-runs Francine_landfall_10_days --out $W/fit_francine_only_part$p > $W/fit_francine_only_part$p.log 2>&1 &
  $PY code_v12/p2m_paper_v3.py fit $C --area $S/area_sample_part$p.npz --threads 32 --k 30 --train-runs $I11 Francine_landfall_10_days --out $W/fit_ida_francine_part$p > $W/fit_ida_francine_part$p.log 2>&1 &
done
wait
echo "fits finished"; date
for v in ida_only francine_only ida_francine; do
  $PY code_v14/p2m_merge_areas.py --parts $W/fit_${v}_part1/model.npz $W/fit_${v}_part2/model.npz --out $W/model_$v > $W/model_$v.log 2>&1 || echo "merge failed: $v"
done
export OMP_NUM_THREADS=8
F="--ida $M/runs --land fit_v3/eval_Exp1_fully_coupled.npz --hull paper_v1/prediction_area_hull.npz --isobath 200"
for v in ida_only francine_only ida_francine; do
  [ -e $W/model_$v/model.npz ] || continue
  $PY code_v14/p2m_paper_format.py $F --model $W/model_$v/model.npz --run Francine_landfall_10_days --inputs $I:lead1 $I:lead2 $I:lead3 $I:lead4 $I:lead5 $I:lead6 $I:lead0 --names 1-h 2-h 3-h 4-h 5-h 6-h "fed with observed levels" \
    --input-times $I:times --landfall 2024-09-11T22 --out $W/francine_trained_on_$v > $W/francine_trained_on_$v.log 2>&1 &
  $PY code_v14/p2m_paper_format.py $F --model $W/model_$v/model.npz --run Exp1_fully_coupled --inputs obs_v3/x_observed.npy --names "fed with observed levels" \
    --landfall 2021-08-29T17 --out $W/ida_trained_on_$v > $W/ida_trained_on_$v.log 2>&1 &
done
wait
echo finished; date; date > $W/run.done
