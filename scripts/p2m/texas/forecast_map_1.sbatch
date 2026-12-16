#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 16
#SBATCH -t 01:00:00
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_texas_v1/logs/forecast_map_%x_%j.out
# Flood map of Texas100m driven by the forecasts of the water-level model in Hurricane Beryl (July 2024, landfall at Matagorda;
# no run of the numerical model): the mapping model fitted on the Harvey run with the control points of the set TAG (every cell
# uses all), input series of observed levels and of the forecasts issued 1 .. 6 h before; checked at the gauges that are not
# control points. TAG comes from --export (e.g. 18_control_points).
D=/work/yixuan97/subdomainLSTM/p2m_texas_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; F=fit_harvey_$TAG
$PY code/forecast_map_packed.py --runs runs --model $F/model.npz --land $F/land.npz --controls control_points_${TAG}_v1 --inputs code/inputs_beryl_$TAG.npz --out beryl_lstm_forecast_$TAG || exit 1
echo ALL_DONE
