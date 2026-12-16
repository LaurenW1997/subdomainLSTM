#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p workq
#SBATCH -N 1 -n 64
#SBATCH -t 01:30:00
#SBATCH -J p2m_texas
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_texas_v1/logs/fit_1.out
# Mapping model of Texas100m, first version: whole grid, every cell uses all control points, fitted on the Harvey run
# (264 hours), compared with the Harvey run itself (the storm of the training: there is no second run for this domain).
# Land for the tables = dry in more than half of the first 48 hours of the run (before 2017-08-25 01:00, a day before the landfall).
D=/work/yixuan97/subdomainLSTM/p2m_texas_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; C=control_points_v1; F=fit_harvey_v1
$PY code/fit_packed.py --runs runs --controls $C --train-run Harvey --dry-before "2017-08-25 01:00" --threads 64 --out $F || exit 1
echo FIT_DONE
$PY code/inputs_packed.py --controls $C --run Harvey --out inputs_Harvey_v1.npz || exit 1
$PY code/paper_format_packed.py --runs runs --run Harvey --model $F/model.npz --land $F/land.npz --inputs inputs_Harvey_v1.npz:model inputs_Harvey_v1.npz:observed --names "levels of the run at the control points" "observed levels" --landfall "2017-08-26 03:00" --out harvey_training_storm_v1 | tail -n 20
echo ALL_DONE
