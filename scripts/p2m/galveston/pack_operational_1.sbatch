#!/bin/bash
#SBATCH -J pack_op_GV
#SBATCH -A loni_zxue_lonl
#SBATCH -p single
#SBATCH -N 1
#SBATCH -n 16
#SBATCH -t 01:00:00
#SBATCH -o /work/yixuan97/operational_Galveston100m_cycles/logs/pack_%j.out
# Packs the hourly water depth of the operational Galveston100m forecasts into /work/yixuan97/operational_Galveston100m_cycles/cycles.
# The archive of the operational system is only read. A cycle already packed is skipped. The cycles of the last three days (may still run) are left out.
cd /work/yixuan97/operational_Galveston100m_cycles; PY="/work/yixuan97/conda_envs/cfml/bin/python -u"
A=/work/zlei2/output/LSU_operational_system_qbd/results/Galveston100m
$PY code/pack_operational_cycles.py --archive $A --out test_$SLURM_JOB_ID --cycles 20261211 --max-hours 3 --workers 1 --tag pack || exit 1
$PY code/pack_operational_cycles.py --archive $A --out test_$SLURM_JOB_ID --cycles 20261211 --workers 1 --check --tag 1 || exit 1
TODAY=$(date -u +%Y%m%d); YDAY=$(date -u -d "1 day ago" +%Y%m%d); Y2=$(date -u -d "2 days ago" +%Y%m%d)
CYCLES=$(ls $A | grep -E "^20[0-9]{6}$" | grep -v -e $TODAY -e $YDAY -e $Y2)
$PY code/pack_operational_cycles.py --archive $A --out cycles --workers 14 --tag $SLURM_JOB_ID --cycles $CYCLES | grep -v "too few hours (0)"
$PY code/pack_operational_cycles.py --archive $A --out cycles --workers 14 --tag $SLURM_JOB_ID --check --cycles 20260705 20261003 20261211
du -sh cycles; echo "PACK_FINISHED exit $?"
