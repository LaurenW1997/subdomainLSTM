#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p workq
#SBATCH -N 1 -n 64
#SBATCH -t 03:45:00
# Whole-grid mapping model of Galveston100m with the 27 control points kept (the 18 of the first selection and the 9 inland gauges
# whose observed input agrees with the level of the Harvey run within 0.5 m RMSE), fitted on the Harvey run and the forecast cycles
# of the operational model, compared with the Nicholas run (not in the fit) and with the Harvey run itself.
# TAG and K (0: every cell uses all control points; K: its K nearest) come from --export.
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; F=fit_harvey_and_operational_cycles_27_control_points_$TAG; C=control_points_27_kept_v1
N="--names model_levels observed_levels"; IN=inputs_Nicholas_27_kept_v1.npz; IH=inputs_Harvey_27_kept_v1.npz
$PY code/fit_packed_runs_v2.py --runs runs --controls $C --train-run Harvey --cycles /work/yixuan97/operational_Galveston100m_cycles/cycles --k $K --workers 12 --threads 64 --dry-before "2017-08-21 03:00" --out $F || exit 1
echo FIT_DONE
$PY code/paper_format_packed_v2.py --runs runs --run Nicholas --model $F/model.npz --land $F/land.npz --inputs $IN:model $IN:observed $N --landfall 2021-09-14T05:00 --out nicholas_27_control_points_$TAG | tail -n 14
$PY code/paper_format_packed_v2.py --runs runs --run Nicholas --model $F/model.npz --land $F/land.npz --area-file control_points_of_the_paper_8/area.npz:area --inputs $IN:model $IN:observed $N --landfall 2021-09-14T05:00 --out nicholas_27_control_points_${TAG}_in_the_area_of_the_paper | tail -n 14
$PY code/paper_format_packed_v2.py --runs runs --run Harvey --model $F/model.npz --land $F/land.npz --inputs $IH:model $IH:observed $N --landfall 2017-08-26T03:00 --out harvey_training_storm_27_control_points_$TAG | tail -n 14
echo ALL_DONE
