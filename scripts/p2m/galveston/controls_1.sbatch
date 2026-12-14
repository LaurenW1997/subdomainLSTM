#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 8
#SBATCH -t 00:30:00
#SBATCH -J controls_galveston
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_galveston_v1/logs/controls_1.out
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; cd $D
/work/yixuan97/conda_envs/cfml/bin/python code/control_cells_packed_v2.py --runs runs --obs observations_harvey_nicholas.npz --table code/gauges_galveston100m_with_datum.csv --out control_points_v1
echo CONTROLS_DONE
