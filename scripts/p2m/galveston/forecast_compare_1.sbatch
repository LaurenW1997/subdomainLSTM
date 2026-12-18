#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p workq
#SBATCH -N 1 -n 64
#SBATCH -t 01:30:00
#SBATCH -J p2m_fc_compare
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_galveston_v1/logs/forecast_compare_%j.out
# Galveston100m (Hurricane Nicholas) and Texas100m (Hurricane Harvey): the mapping model against the numerical model with the map
# driven by the forecast of the water-level model 1 to 6 h ahead, next to the map driven by the levels of the run and by observed
# levels; the same form as Louisiana100m (Hurricane Francine). The mapping models, the runs and the series `model` and `observed`
# are those of the comparisons made before (nicholas_27_control_points_all, harvey_training_storm_18_control_points).
# Both storms lie inside the training years of the water-level model: the forecasts are in sample.
# Nothing is fitted, no numerical model is run; new files only.
PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; export OMP_NUM_THREADS=28
NAMES=(--names "fed with the levels of the run" "fed with observed levels" 1-h 2-h 3-h 4-h 5-h 6-h)
(
  cd /work/yixuan97/subdomainLSTM/p2m_galveston_v1 || exit 1; F=fit_harvey_and_operational_cycles_27_control_points_all; IN=inputs_Nicholas_27_kept_with_forecasts_v1.npz
  $PY code/inputs_with_forecasts_packed_v1.py --inputs inputs_Nicholas_27_kept_v1.npz --forecasts lstm_forecasts_galveston_gauges_nicholas.npz --landfall "2021-09-14 05:00" --out $IN || exit 1
  $PY code/paper_format_packed_v2.py --runs runs --run Nicholas --model $F/model.npz --land $F/land.npz --inputs $IN:model $IN:observed $IN:lead_1h $IN:lead_2h $IN:lead_3h $IN:lead_4h $IN:lead_5h $IN:lead_6h "${NAMES[@]}" --landfall 2021-09-14T05:00 --out nicholas_27_control_points_all_with_forecasts_v1 | tail -n 60
  echo GALVESTON_DONE
) &
(
  cd /work/yixuan97/subdomainLSTM/p2m_texas_v1 || exit 1; F=fit_harvey_18_control_points; IN=inputs_Harvey_18_control_points_with_forecasts_v1.npz
  $PY code/inputs_with_forecasts_packed_v1.py --inputs inputs_Harvey_18_control_points.npz --forecasts lstm_forecasts_texas_gauges_harvey.npz --landfall "2017-08-26 03:00" --out $IN || exit 1
  $PY code/paper_format_packed.py --runs runs --run Harvey --model $F/model.npz --land $F/land.npz --inputs $IN:model $IN:observed $IN:lead_1h $IN:lead_2h $IN:lead_3h $IN:lead_4h $IN:lead_5h $IN:lead_6h "${NAMES[@]}" --landfall "2017-08-26 03:00" --out harvey_training_storm_18_control_points_with_forecasts_v1 | tail -n 60
  echo TEXAS_DONE
) &
wait
echo ALL_DONE
