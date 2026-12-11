"""Cells of the mapping model of the whole grid (all 30 control points) that hold water in normal conditions and have no
model because the rule of the paper put them among the low-flood-risk locations (10 December 2026).
  water in normal conditions = not dry in the run without a hurricane (peak depth there above 0.1 m), as everywhere else;
  low flood risk = type 3 of the model: flooded at times, fewer than two folds with flooded and dry hours.
Three areas that share no cell: those whose depth differs in the operational runs, those whose depth differs in the Francine
run, and the rest. Only reads; writes new files into water_cells_seldom_dry_v1."""
import numpy as np
W = "water_cells_seldom_dry_v1"; m = np.load("all_control_points_v1/model_whole_grid/model.npz", allow_pickle=True); jj, ii, typ, mdl = m["jj"], m["ii"], m["type"], m["model"]
land = np.load("fit_v3/eval_Exp1_fully_coupled.npz")["dmax_no_storm"] <= 0.1; NY, NX = land.shape; g = __import__("netCDF4").Dataset("more_v1/runs/grid_lower_mississippi_100m.nc"); roms = np.asarray(g["domain_mask"][:]) == 1; h = np.asarray(g["h"][:])
sel = (typ == 3) & ~land[jj, ii]; a = np.zeros((NY, NX), bool); a[jj[sel], ii[sel]] = True
d = np.load("all_control_points_v1/area_differ_operational.npz")["area"].astype(bool); f = np.load("all_control_points_v1/area_differ_francine.npz")["area"].astype(bool); assert not (d & f).any()
km = lambda x: f"{int(x.sum()) / 100:,.1f} km2"
print("cells of the model", len(jj), "| type 1, 2, 3, 4:", [int((typ == t).sum()) for t in (1, 2, 3, 4)], "| with a model", int((mdl > 0).sum()))
print("water cells (not dry in the run without a hurricane) of the model:", km(~land[jj, ii]), "| of them without a model:", km(~land[jj, ii] & (mdl == 0)), "= low flood risk", km(sel), "+ never flooded", km(~land[jj, ii] & (typ == 4)))
print("water cells at low flood risk:", km(a), "| of the ocean model", km(a & roms), "| of the land model", km(a & ~roms), "| ocean-model cells deeper than 200 m", km(a & roms & (h > 200)))
print("  bed of the ocean-model cells among them (m below the level zero; minimum, 5%, median, 95%, maximum):", np.round(np.percentile(h[a & roms], [0, 5, 50, 95, 100]), 2).tolist())
print("  depth differs in the operational runs:", km(a & d), "| in the Francine run:", km(a & f), "| the rest:", km(a & ~d & ~f))
np.savez_compressed(f"{W}/area_all_water_cells_without_model.npz", area=a)
np.savez_compressed(f"{W}/area_water_cells_without_model.npz", area=a & ~d & ~f)
np.savez_compressed(f"{W}/area_water_cells_without_model_differing_in_operational.npz", area=a & d)
np.savez_compressed(f"{W}/area_water_cells_without_model_differing_in_francine.npz", area=a & f)
