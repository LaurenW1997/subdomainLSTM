#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p workq
#SBATCH -N 1 -n 64
#SBATCH -t 03:30:00
#SBATCH -J p2m_gv_runs
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_galveston_v1/logs/fit_runs_1.out
# Whole-grid mapping model of Galveston100m fitted on the Harvey run and the forecast cycles of the operational model
# (18 control points as before), compared with the Nicholas run (not in the fit) and with the Harvey run itself.
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; F=fit_harvey_and_operational_cycles_18_control_points_v1
N="--names model_levels observed_levels"
$PY code/fit_packed_runs.py --runs runs --controls control_points_v1 --train-run Harvey --cycles /work/yixuan97/operational_Galveston100m_cycles/cycles --workers 12 --threads 64 --dry-before "2017-08-21 03:00" --out $F || exit 1
echo FIT_DONE
$PY code/paper_format_packed_v2.py --runs runs --run Nicholas --model $F/model.npz --land $F/land.npz --inputs inputs_Nicholas_v1.npz:model inputs_Nicholas_v1.npz:observed $N --landfall 2021-09-14T05:00 --out nicholas_harvey_and_cycles_v1 | tail -n 16
$PY code/paper_format_packed_v2.py --runs runs --run Nicholas --model $F/model.npz --land $F/land.npz --area-file control_points_of_the_paper_8/area.npz:area --inputs inputs_Nicholas_v1.npz:model inputs_Nicholas_v1.npz:observed $N --landfall 2021-09-14T05:00 --out nicholas_harvey_and_cycles_in_the_area_of_the_paper_v1 | tail -n 16
$PY code/paper_format_packed_v2.py --runs runs --run Harvey --model $F/model.npz --land $F/land.npz --inputs inputs_Harvey_v1.npz:model inputs_Harvey_v1.npz:observed $N --landfall 2017-08-26T03:00 --out harvey_training_storm_harvey_and_cycles_v1 | tail -n 16
echo ALL_DONE
