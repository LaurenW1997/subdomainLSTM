#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 8
#SBATCH -t 01:30:00
#SBATCH -J pack_galveston
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_galveston_v1/logs/pack_1.out
# Packs the Harvey and Nicholas runs of Galveston100m shared by Daoyang Bao (read only) under the author's own folder.
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY=/work/yixuan97/conda_envs/cfml/bin/python
G=/work/yixuan97/subdomainLSTM/gridmap/Galveston100m_grid_small.nc
$PY $D/code/pack_shared_run.py --src /work/ray/share/Harvey_coupled_run --run Harvey --table $D/code/gauges_galveston100m.csv --grid $G --out $D/runs > $D/logs/pack_Harvey.log 2>&1 &
sleep 60
$PY $D/code/pack_shared_run.py --src /work/ray/share/Nicholas_coupled_run --run Nicholas --table $D/code/gauges_galveston100m.csv --grid $G --out $D/runs > $D/logs/pack_Nicholas.log 2>&1 &
wait
ls -la $D/runs; tail -n 2 $D/logs/pack_Harvey.log $D/logs/pack_Nicholas.log; echo PACK_DONE
