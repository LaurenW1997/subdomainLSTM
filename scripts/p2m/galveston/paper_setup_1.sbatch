#!/bin/bash
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1 -n 16
#SBATCH -t 00:40:00
#SBATCH -J p2m_paper_setup
#SBATCH -o /work/yixuan97/subdomainLSTM/p2m_galveston_v1/logs/paper_setup_1.out
# The set-up of Bao et al. (2025): its eight control points and its prediction area, fitted on Harvey, compared with Nicholas.
D=/work/yixuan97/subdomainLSTM/p2m_galveston_v1; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"; cd $D; C=control_points_of_the_paper_8; O=observations_harvey_nicholas.npz
N="--names model_levels observed_levels --landfall 2021-09-14T05:00"
$PY code/controls_given_cells.py --runs runs --obs $O --cells code/control_cells_of_the_paper.csv --area-txt /project/zxue/ray/Harvey/RNN/gen_map/1_pre_check/input/8_cells_within_sms_edited.txt --out $C || exit 1
$PY code/inputs_packed.py --controls $C --run Nicholas --out inputs_Nicholas_paper_8.npz || exit 1
for n in 0.0 0.12; do
  $PY code/fit_packed_v2.py --runs runs --controls $C --cells $C/area.npz:area --train-run Harvey --dry-before "2017-08-21 03:00" --noise $n --threads 16 --out fit_paper_setup_noise_$n | tail -n 12
  $PY code/paper_format_packed_v2.py --runs runs --run Nicholas --model fit_paper_setup_noise_$n/model.npz --land fit_paper_setup_noise_$n/land.npz --area-file $C/area.npz:area --inputs inputs_Nicholas_paper_8.npz:model inputs_Nicholas_paper_8.npz:observed $N --out nicholas_paper_setup_noise_$n | tail -n 16
done
$PY code/paper_format_packed_v2.py --runs runs --run Nicholas --model fit_harvey_18_control_points_v1/model.npz --land fit_harvey_18_control_points_v1/land.npz --area-file $C/area.npz:area --inputs inputs_Nicholas_v1.npz:model inputs_Nicholas_v1.npz:observed $N --out nicholas_18_points_in_the_area_of_the_paper | tail -n 16
echo PAPER_SETUP_DONE
