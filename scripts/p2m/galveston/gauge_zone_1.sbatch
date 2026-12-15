#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 8
#SBATCH -t 00:40:00
# Trial: around the gauges that are not control points, the water level of the gauge instead of the mapping model (gauge_zone_packed.py),
# for Harvey and Nicholas, next to the numerical model and the mapping model with 27 control points (every cell uses all of them).
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; M=fit_harvey_and_operational_cycles_27_control_points_all
C="--runs runs --model $M/model.npz --land $M/land.npz --gauges control_points_with_inland_gauges_v1 --datum code/gauges_galveston100m_with_datum.csv --kept code/control_points_kept_27.txt --radius-km 5"
$PY code/gauge_zone_packed.py $C --run Harvey --inputs inputs_Harvey_27_kept_v1.npz:observed --landfall 2017-08-26T03:00 --out level_of_the_gauge_trial_harvey_v1 || exit 1
$PY code/gauge_zone_packed.py $C --run Nicholas --inputs inputs_Nicholas_27_kept_v1.npz:observed --landfall 2021-09-14T05:00 --out level_of_the_gauge_trial_nicholas_v1 || exit 1
echo ALL_DONE
