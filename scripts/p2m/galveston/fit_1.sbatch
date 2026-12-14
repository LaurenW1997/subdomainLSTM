#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p workq
#SBATCH -N 1 -n 64
#SBATCH -t 02:00:00
#SBATCH -J p2m_galveston
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_galveston_v1/logs/fit_1.out
# Mapping model of Galveston100m: fitted on the Harvey run, compared with the Nicholas run (and with the Harvey run itself).
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; C=control_points_v1; F=fit_harvey_18_control_points_v1
$PY code/fit_packed.py --runs runs --controls $C --train-run Harvey --dry-before "2017-08-21 03:00" --threads 64 --out $F || exit 1
for r in Nicholas Harvey; do $PY code/inputs_packed.py --controls $C --run $r --out inputs_${r}_v1.npz || exit 1; done
$PY code/paper_format_packed.py --runs runs --run Nicholas --model $F/model.npz --land $F/land.npz --inputs inputs_Nicholas_v1.npz:model inputs_Nicholas_v1.npz:observed --names "levels of the run at the control points" "observed levels" --landfall "2021-09-14 05:00" --out nicholas_v1
$PY code/paper_format_packed.py --runs runs --run Harvey --model $F/model.npz --land $F/land.npz --inputs inputs_Harvey_v1.npz:model inputs_Harvey_v1.npz:observed --names "levels of the run at the control points" "observed levels" --landfall "2017-08-26 03:00" --out harvey_training_storm_v1
echo FIT_DONE
