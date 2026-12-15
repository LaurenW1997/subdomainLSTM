#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 16
#SBATCH -t 01:00:00
# The map against observations that are not among its inputs (gauges that are not control points; for Harvey the high-water marks
# of USGS), for one mapping model. MODEL (folder of the fit), KEPT (station ids of its control points), TAG, INH, INN (inputs of
# Harvey and Nicholas) come from --export.
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; G=control_points_with_inland_gauges_v1; N="--names model_levels observed_levels"
$PY code/check_against_observations_packed_v3.py --runs runs --run Harvey --model $MODEL/model.npz --inputs $INH:model $INH:observed $N --landfall 2017-08-26T03:00 --gauges $G --kept $KEPT --hwm code/harvey_high_water_marks_usgs.csv --out observations_check_harvey_$TAG || exit 1
$PY code/check_against_observations_packed_v3.py --runs runs --run Nicholas --model $MODEL/model.npz --inputs $INN:model $INN:observed $N --landfall 2021-09-14T05:00 --gauges $G --kept $KEPT --out observations_check_nicholas_$TAG || exit 1
echo ALL_DONE
