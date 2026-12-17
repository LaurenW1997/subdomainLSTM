#!/bin/bash
# Trial of 17 December 2026 (see run_training_three_storms_fits_1.sh), part 2: every training against the numerical model of
# each of the three storms, in the form of the paper (code_v14/p2m_paper_format.py):
#   Hurricane Ida (hindcast; in no training, the eleven other runs of the same storm are)   fed with the levels of the run, with the observed levels
#   Hurricane Francine      fed with the levels of the run, with the observed levels, with the forecasts of lead 1 to 6 h
#   Tropical Storm Bertha   fed with the levels of the run, with the observed levels (argument 1: the inputs file; a file that
#                           also holds lead1 .. lead6 adds the forecasts, argument 2 = "leads")
# The observed levels and the forecasts are moved to the level of the numerical model with the datum difference of each run itself
# (storm_inputs_for_the_mapping_model_v2.py: median of run minus observed over the first 72 h of landfall +-5 days; for Ida the
# offsets of the Ida hindcast, obs_v3). run_training_three_storms_compare_1.sh, which took the offsets of the Ida hindcast for
# every storm, was never run.
# 'Fed with the levels of the run' = the mapping model alone. The mapping model only, without the later steps of the product
# (marsh level, water tied to the gauges, 0.35 m added); the numerical model on its own zero.
# No numerical model is run, nothing is fitted. Everything is written into training_storm_combinations_three_storms_v1.
cd /data/ywan245/subdomainLSTM/p2m
PY=../venv/bin/python; W=training_storm_combinations_three_storms_v1; S=all_control_points_trial_v1; O=training_storm_combinations_trial_v1; M=$W/runs_and_series
BN=Bertha_landfall_10_days; FN=Francine_landfall_10_days; IB=${1:-$W/inputs_bertha_own_datum.npz}; TAG=${3:-}
date
IF=$W/inputs_francine_own_datum.npz
[ -e $IF ] && [ -e $IB ] || { echo "inputs missing"; exit 1; }
declare -A MOD=( [ida_only]=$O/model_ida_only [francine_only]=$O/model_francine_only [ida_francine]=$O/model_ida_francine
                 [ida_operational]=$S/model_all_30_control_points_without_francine [ida_operational_francine]=$S/model_all_30_control_points )
for t in bertha_only ida_bertha francine_bertha ida_francine_bertha ida_operational_francine_bertha; do MOD[$t]=$W/model_$t; done
export OMP_NUM_THREADS=8
F="--ida $M/runs --land fit_v3/eval_Exp1_fully_coupled.npz --hull paper_v1/prediction_area_hull.npz --isobath 200"
RUNL="fed with the levels of the run"; OBSL="fed with observed levels"
for t in ida_only francine_only bertha_only ida_francine ida_bertha francine_bertha ida_francine_bertha ida_operational ida_operational_francine ida_operational_francine_bertha; do
  m=${MOD[$t]}/model.npz; [ -e $m ] || { echo "no model: $t"; continue; }
  if [ "${2:-}" = leads ]; then
    [ -e $W/bertha${TAG}_trained_on_$t ] || $PY code_v14/p2m_paper_format.py $F --model $m --run $BN --inputs $IB:run $IB:lead0 $IB:lead1 $IB:lead2 $IB:lead3 $IB:lead4 $IB:lead5 $IB:lead6 --names "$RUNL" "$OBSL" 1-h 2-h 3-h 4-h 5-h 6-h \
      --input-times $IB:times --landfall 2026-07-22T19 --out $W/bertha${TAG}_trained_on_$t > $W/bertha${TAG}_trained_on_$t.log 2>&1 &
    continue
  fi
  [ -e $W/francine_trained_on_$t ] || $PY code_v14/p2m_paper_format.py $F --model $m --run $FN --inputs $IF:run $IF:lead0 $IF:lead1 $IF:lead2 $IF:lead3 $IF:lead4 $IF:lead5 $IF:lead6 --names "$RUNL" "$OBSL" 1-h 2-h 3-h 4-h 5-h 6-h \
    --input-times $IF:times --landfall 2024-09-11T22 --out $W/francine_trained_on_$t > $W/francine_trained_on_$t.log 2>&1 &
  [ -e $W/ida_trained_on_$t ] || $PY code_v14/p2m_paper_format.py $F --model $m --run Exp1_fully_coupled --inputs $M/sums/sums_Exp1_fully_coupled.npz:X obs_v3/x_observed.npy --names "$RUNL" "$OBSL" \
    --landfall 2021-08-29T17 --out $W/ida_trained_on_$t > $W/ida_trained_on_$t.log 2>&1 &
  [ -e $W/bertha_trained_on_$t ] || $PY code_v14/p2m_paper_format.py $F --model $m --run $BN --inputs $IB:run $IB:lead0 --names "$RUNL" "$OBSL" \
    --input-times $IB:times --landfall 2026-07-22T19 --out $W/bertha_trained_on_$t > $W/bertha_trained_on_$t.log 2>&1 &
done
wait
echo finished; date
