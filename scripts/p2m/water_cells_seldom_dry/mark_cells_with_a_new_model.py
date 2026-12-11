"""After the cells took their new models: which cells have a model now and did not before, and a check that nothing else
changed (10 December 2026). Only reads; writes cells_with_a_new_model.npz into water_cells_seldom_dry_v1."""
import numpy as np
W = "water_cells_seldom_dry_v1"; old = np.load("all_control_points_v1/model_whole_grid/model.npz", allow_pickle=True); new = np.load(f"{W}/model_whole_grid/model.npz", allow_pickle=True)
jj, ii = new["jj"], new["ii"]; assert np.array_equal(jj, old["jj"]) and np.array_equal(ii, old["ii"]); a = np.load(f"{W}/area_all_water_cells_without_model.npz")["area"]; marked = a[jj, ii]
mo, mn, tn = old["model"], new["model"], new["type"]; got = (mo == 0) & (mn > 0); assert not got[~marked].any() and (mo[~marked] == mn[~marked]).all() and (old["type"][~marked] == tn[~marked]).all()
for k in ("coef_linear", "coef_logit", "coef_tobit"):
    x, y = old[k], new[k]; assert np.array_equal(x[~marked], y[~marked]), k; del x, y
for k in ("xmean", "xstd", "used", "wet", "k", "noise"):
    assert np.array_equal(old[k], new[k]), k
g = np.zeros(a.shape, bool); g[jj[got], ii[got]] = True; np.savez_compressed(f"{W}/cells_with_a_new_model.npz", area=g)
km = lambda x: f"{int(x.sum()) / 100:,.1f} km2"
print("cells marked", km(marked), "| got a model", km(got), "| still without a model", km(marked & (mn == 0)), "(low flood risk", km(marked & (tn == 3)), ", never flooded", km(marked & (tn == 4)), ")")
print("type of the cells that got a model: flooded in every hour (type 1)", km(got & (tn == 1)), "| flooded in most hours (type 5)", km(got & (tn == 5)), "| models: linear whole series", km(got & (mn == 1)), ", linear flooded hours", km(got & (mn == 2)), ", hurdle", km(got & (mn == 3)), ", Tobit", km(got & (mn == 4)))
print("cells with a model: before", int((mo > 0).sum()), "after", int((mn > 0).sum()), "| every cell not marked: type, model and coefficients equal to the existing model; means and standard deviations of the inputs, control points, wet depth, k and noise equal")
