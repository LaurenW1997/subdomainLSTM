#!/bin/bash
# Trial (17 December 2026, the advisor: "now you have three storms to train P2M ... different combinations of numerical
# simulations ... what are the gains and losses, and where do the uncertainties come from?"): the mapping model (P2M) of
# Louisiana100m trained on every combination of the runs of Hurricane Ida, Hurricane Francine and Tropical Storm Bertha.
# Same program, settings and sample of cells as the trial of 16 December 2026 (training_storm_combinations_trial_v1: one cell of
# every block of 400 m of the whole grid, every cell uses all 30 control points, assumed error of the inputs 0.12 m); only the
# training runs differ. Part 1, this script: the Bertha run made readable for the fit, then the fits that hold Bertha:
#   bertha_only                        the Bertha hindcast, landfall +-5 days (241 h)
#   ida_bertha                         the eleven Ida runs other than the hindcast (2,915 h) + Bertha
#   francine_bertha                    the Francine hindcast, landfall +-5 days (241 h) + Bertha
#   ida_francine_bertha                all three
#   ida_operational_francine_bertha    the training of the product (Ida, operational forecasts, Francine) + Bertha
# (training_storm_combinations_trial_v1 holds ida_only, francine_only, ida_francine; all_control_points_trial_v1 holds
#  Ida + operational forecasts, and Ida + operational forecasts + Francine = the training of the product.)
# No numerical model is run. Only reads existing files; everything is written into training_storm_combinations_three_storms_v1.
cd /data/ywan245/subdomainLSTM/p2m
PY=../venv/bin/python; W=training_storm_combinations_three_storms_v1; S=all_control_points_trial_v1; M=$W/runs_and_series
BP=/data/ywan245/subdomainLSTM/bertha_case/packed; BN=Bertha_landfall_10_days; FN=Francine_landfall_10_days
date
# 1. a folder of links: the runs and the control-point series of more_v1, plus Bertha
mkdir -p $M/runs $M/sums $M/hours
for d in runs hours; do for f in more_v1/$d/*; do [ -e $M/$d/$(basename $f) ] || ln -s $(readlink -f $f) $M/$d/$(basename $f); done; done
for f in more_v1/sums/sums_*.npz; do [ -e $M/sums/$(basename $f) ] || ln -s $(readlink -f $f) $M/sums/$(basename $f); done
[ -e $M/runs/water_level_$BN.nc ] || ln -s $BP/water_level_$BN.nc $M/runs/water_level_$BN.nc
$PY code_v12/prepare_more_runs.py series --ida $M/runs --old-sums more_v1/sums --runs $BN --out $M/sums --workers 2 > $W/series_bertha.log 2>&1 || { echo "series failed"; exit 1; }
$PY code_v12/prepare_more_runs.py differ --ida $M/runs --grid $BP/grid_$BN.nc --name Bertha --out $W > $W/differ_bertha.log 2>&1 || { echo "differ failed"; exit 1; }
$PY -c "
import numpy as np
a=np.load('$W/differ_Bertha.npz')['differ']; b=np.load('more_v1/differ_Francine.npz')['differ']
print('cells whose ocean depth differs from the Ida grid: Bertha', int(a.sum()), 'Francine', int(b.sum()), '; the same cells:', bool((a==b).all()))
s=np.load('$S/area_sample.npz'); k=[x for x in s.files]; print('sample file keys', k)
" >> $W/differ_bertha.log 2>&1
echo "series and grid check finished"; date
# 2. fits
I11="Exp2_no_wind Exp3_no_precipitation Exp4_river_only Exp5_Ida_base Exp6_absolute_base Exp7_wind_base Exp8_precipitation_base drought_river_storm drought_river_no_storm flood_river_storm flood_river_no_storm"
OP="$(cat more_v1/operational_runs.txt)"
C="--ida $M/runs --sums $M/sums --land fit_v3/eval_Exp1_fully_coupled.npz --hours $M/hours --noise 0.12"
fit() { n=$1; shift; for p in 1 2; do $PY code_v12/p2m_paper_v3.py fit $C --area $S/area_sample_part$p.npz --threads 24 --k 30 --train-runs "$@" --out $W/fit_${n}_part$p > $W/fit_${n}_part$p.log 2>&1 & done; }
fit bertha_only $BN
fit ida_bertha $I11 $BN
fit francine_bertha $FN $BN
fit ida_francine_bertha $I11 $FN $BN
fit ida_operational_francine_bertha $I11 $OP $FN $BN
wait
echo "fits finished"; date
for v in bertha_only ida_bertha francine_bertha ida_francine_bertha ida_operational_francine_bertha; do
  $PY code_v14/p2m_merge_areas.py --parts $W/fit_${v}_part1/model.npz $W/fit_${v}_part2/model.npz --out $W/model_$v > $W/model_$v.log 2>&1 || echo "merge failed: $v"
done
echo finished; date; date > $W/fits.done
