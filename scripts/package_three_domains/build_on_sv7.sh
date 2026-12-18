#!/bin/bash
# Puts everything the flood maps of the three domains need into one new folder on sv7, from the copies that made the demo of
# 18 December 2026. Large files (models, grids) get a second name in the new folder (hard link: the same data, no extra disk
# space); small files are copied. Nothing that exists is changed or removed. PROVENANCE.txt lists where every file comes from.
# Run once on sv7:  bash build_on_sv7.sh       (stops if the folder is there already)
set -eu
R=/data/ywan245/subdomainLSTM; K=$R/flood_map_three_domains_package_v1; P=$R/p2m; T=$R/floodmap_trial; D=$R/three_domains_demo_v1
X=$P/galveston_texas_mapping_models_from_qbd_v1; S=$R/repo_future_products_20261215
test ! -e $K
mkdir -p $K/code/water_level_model/scripts $K/code/flood_map $K/code/page $K/models/water_level_model $K/models/river_line \
  $K/models/louisiana100m/mapping_model_with_bertha $K/models/louisiana100m/mapping_model_without_bertha $K/models/louisiana100m/control_points $K/models/louisiana100m/grid \
  $K/models/galveston100m $K/models/texas100m
V=$K/PROVENANCE.txt; echo "file in this folder <- file it comes from on sv7 (md5 of the content)" > $V
put() { local how=$1 src=$2 dst=$K/$3; test -e $src; test ! -e $dst; if [ $how = link ]; then cp -l $src $dst; else cp -p $src $dst; fi; echo "$3 <- $src ($(md5sum $dst | cut -c1-32))" >> $V; }
# programs
for d in operational data train; do mkdir $K/code/water_level_model/scripts/$d; for f in $S/scripts/$d/*.py; do put copy $f code/water_level_model/scripts/$d/$(basename $f); done; done
cp -rp $S/config $K/code/water_level_model/config; echo "code/water_level_model/config/ <- $S/config/ (whole folder)" >> $V
put copy $T/code/floodmap_cycle_v18.py code/flood_map/floodmap_cycle.py
put copy $T/code/mapping_fit.py code/flood_map/mapping_fit.py
put copy $T/code/p2m_paper.py code/flood_map/p2m_paper.py
put copy $T/code/reading_jump_check_v3.py code/flood_map/reading_jump_check.py
put copy $T/code/forecast_without_gauges_v1.py code/flood_map/forecast_without_gauges.py
put copy $D/code/floodmap_cycle_packed_v3.py code/flood_map/floodmap_cycle_packed.py
put copy $D/code/p2m_paper_v3.py code/flood_map/p2m_paper_v3.py
put copy $D/code/floodmap_three_domains_data_v4.py code/page/floodmap_three_domains_data.py
# water-level model (LSTM), mean of five
for f in $R/runs/v15r_mean5/*; do put copy $f models/water_level_model/$(basename $f); done
# Louisiana100m
L=models/louisiana100m
put link $P/all_control_points_with_bertha_v1/model_whole_grid/model.npz $L/mapping_model_with_bertha/model.npz
put copy $P/water_tie_with_bertha_v1/added_to_the_water_blocks_ocean_cut_at_200m.npz $L/mapping_model_with_bertha/water_tie.npz
put link $P/all_control_points_v1/model_whole_grid/model.npz $L/mapping_model_without_bertha/model.npz
put copy $P/water_tie_v3/added_to_the_water_blocks_ocean_cut_at_200m.npz $L/mapping_model_without_bertha/water_tie.npz
put copy $P/more_v1/sums/controls_used.csv $L/control_points/controls_used.csv
put copy $P/more_v1/sums/xref.npy $L/control_points/xref.npy
put link $P/ida/grid_lower_mississippi_100m.nc $L/grid/grid_lower_mississippi_100m.nc
put link $P/fit_v3/eval_Exp1_fully_coupled.npz $L/land.npz
put copy $P/obs_v3/stations.csv $L/control_point_offsets.csv
put copy $R/repo/config/operational_stations_grid_datum.csv $L/stations_grid_datum.csv
put copy $T/control_point_bounds.csv $L/control_point_bounds.csv
put copy $P/marsh_v9/model.npz $L/marsh_level_model.npz
put link $P/map_v6/cells.npz $L/marsh_cells.npz
put copy $P/floodway_v1/floodway_south_of_30N.npz $L/floodway_south_of_30N.npz
put copy $T/trench_cells_beside_levees.npz $L/trench_cells_beside_levees.npz
put copy $T/reading_jump_limits_from_records_2010_2023.csv $L/reading_jump_limits_from_records_2010_2023.csv
put copy $T/gauges_not_used.csv $L/gauges_not_used.csv
# Galveston100m
G=$X/p2m_galveston_v1; L=models/galveston100m; mkdir $K/$L/control_points
for f in $G/control_points_27_kept_v1/*; do [ -f $f ] && put copy $f $L/control_points/$(basename $f); done
put link $G/fit_harvey_and_operational_cycles_27_control_points_all/model.npz $L/model.npz
put copy $G/fit_harvey_and_operational_cycles_27_control_points_all/land.npz $L/land.npz
put copy $G/fit_harvey_and_operational_cycles_27_control_points_all/fit_summary.txt $L/fit_summary.txt
put link $G/runs/grid.npz $L/grid.npz
put copy $D/galveston_water_tie_v1/added_to_the_water_blocks.npz $L/water_tie.npz
# Texas100m
G=$X/p2m_texas_v1; L=models/texas100m; mkdir $K/$L/control_points
for f in $G/control_points_18_control_points_v1/*; do [ -f $f ] && put copy $f $L/control_points/$(basename $f); done
put link $G/fit_harvey_18_control_points/model.npz $L/model.npz
put copy $G/fit_harvey_18_control_points/land.npz $L/land.npz
put copy $G/fit_harvey_18_control_points/fit_summary.txt $L/fit_summary.txt
put link $G/runs/grid.npz $L/grid.npz
put copy $D/texas_water_tie_v1/added_to_the_water_blocks.npz $L/water_tie.npz
# the Python packages of the environment that made the demo
{ $R/venv/bin/python -V; $R/venv/bin/pip freeze 2>/dev/null; } > $K/python_packages_as_on_sv7.txt
find $K -name __pycache__ -prune -exec echo "pycache left: {}" \;
echo "built $K"; du -sh --apparent-size $K; du -sh $K; wc -l $V; find $K -type f | wc -l
