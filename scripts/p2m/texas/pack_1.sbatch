#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 8
#SBATCH -t 01:00:00
#SBATCH -J pack_texas
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_texas_v1/logs/pack_1.out
# Packs the Harvey run of Texas100m shared by Ziyan Lei (/work/zlei2/share/P2M, read only) under the author's own folder.
D=/work/yixuan97/subdomainLSTM/p2m_texas_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D
$PY code/pack_run_by_model.py --src /work/zlei2/share/P2M --name Harvey_Exp1_fully_coupled --run Harvey --table code/gauges_texas100m_with_datum.csv --out runs || exit 1
ls -la runs; echo PACK_DONE
