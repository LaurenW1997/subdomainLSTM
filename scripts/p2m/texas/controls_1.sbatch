#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 8
#SBATCH -t 00:30:00
#SBATCH -J controls_texas
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_texas_v1/logs/controls_1.out
# Control points of Texas100m by the rules of Louisiana100m and Galveston100m, on the Harvey run (one run, no second storm).
# The run starts 74 hours before the landfall, so the window of five days around the landfall holds 195 hours, not 241:
# a gauge needs 160 observed hours in it (200 of 241 in the other domains).
D=/work/yixuan97/subdomainLSTM/p2m_texas_v1; cd $D
/work/yixuan97/conda_envs/cfml/bin/python -u code/control_cells_packed.py --runs runs --obs code/observations_harvey_beryl.npz --table runs/gauges_cells.csv --run Harvey --landfall "2017-08-26 03:00" --check-run "" --min-hours 160 --out control_points_v1 || exit 1
echo CONTROLS_DONE
