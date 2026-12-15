#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 16
#SBATCH -t 00:50:00
# One configuration of control points tried on a sample of the grid (every sixth cell in both directions):
# fitted on the Harvey run and the forecast cycles, compared with the Nicholas run. TAG, CONTROLS, INPUTS, K come from --export.
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; F=sample_tests_1/fit_$TAG
$PY code/fit_packed_runs_v2.py --runs runs --controls $CONTROLS --train-run Harvey --cycles /work/yixuan97/operational_Galveston100m_cycles/cycles --cells sample_tests_1/sample.npz:area --k $K --workers 8 --threads 16 --dry-before "2017-08-21 03:00" --out $F | grep -v "hour .* read\|^  cells" || exit 1
$PY code/paper_format_packed_v2.py --runs runs --run Nicholas --model $F/model.npz --land $F/land.npz --area-file sample_tests_1/sample.npz:area --inputs $INPUTS:model $INPUTS:observed --names model_levels observed_levels --landfall 2021-09-14T05:00 --out sample_tests_1/nicholas_$TAG | tail -n 14
echo SAMPLE_DONE
