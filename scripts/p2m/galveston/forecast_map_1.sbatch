#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 16
#SBATCH -t 01:00:00
# Flood map of Galveston100m driven by the forecasts of the water-level model in Hurricane Beryl (July 2024; no run of the
# numerical model): the mapping model with 27 control points (every cell uses all), input series of observed levels and of the
# forecasts issued 1 .. 6 h before; checked at the gauges that are not control points.
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; F=fit_harvey_and_operational_cycles_27_control_points_all
$PY code/forecast_map_packed.py --runs runs --model $F/model.npz --land $F/land.npz --controls control_points_27_kept_v1 --inputs inputs_beryl_27_control_points_v1.npz --out beryl_lstm_forecast_27_control_points_all_v1 || exit 1
echo ALL_DONE
