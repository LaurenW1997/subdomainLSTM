#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 8
#SBATCH -t 00:20:00
#SBATCH -J points_nicholas
#SBATCH -o logs/points_nicholas_%j.out
# Hourly depth of the numerical model and of the mapping model (27 control points, every cell uses all) at the cells around the
# gauges of Harris County, Hurricane Nicholas (the run that is not in the fit). Nothing fitted, no numerical model run.
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D
$PY code/depth_at_points_packed_v1.py --runs runs --run Nicholas --model fit_harvey_and_operational_cycles_27_control_points_all/model.npz --inputs inputs_Nicholas_27_kept_v1.npz:model inputs_Nicholas_27_kept_v1.npz:observed --names model_levels observed_levels --points code/points_gauges_of_harris_county_v1.csv --radius 3 --out points_nicholas_27_control_points_all_gauges_of_harris_county_v1 || exit 1
echo ALL_DONE
