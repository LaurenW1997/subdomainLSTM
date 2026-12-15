# 39 Ensemble（6 小时预报）

目标：给 6 小时水位预报（以及由它驱动的洪水地图）配上 ensemble。两条线（2026-12-15 定）：

1. 成员来自多种大气预报产品（风、雨喂给同一个 LSTM），只做 6 小时，不往后滚动。
2. 针对一种产品做不确定性分析：把降水预报放大缩小 10%、20%，看结果在时间和空间上的差异。

## 降水扰动试验（2026-12-15）

做法（`scripts/report/rain_perturbation.py`，sv7 `ensemble_v1/rain_perturbation_hrrr_v1`）

- 模型：在用的版本（5 个随机种子的平均），其余输入全部不动（过去的水位、过去的雨、风、流量）。
- 只改未来 6 小时的 HRRR 降水预报：乘 0.8、0.9、1.0、1.1、1.2。过去的雨是实测，不动（这是我的取法）。
- 时段和站点同飓风时段评估：Beryl（2024-07-07 至 10，Texas 和 Galveston 两个域，214 站），Francine（2024-09-10 至 13，Louisiana 域，220 站），每小时起报一次，共 41,805 次预报。

结果

| | Beryl | Francine |
|---|---|---|
| 6 h 预报在五个倍数之间的差（最大减最小），全部预报平均 | 1.1 cm | 0.8 cm |
| 同上，1 h / 3 h 预报 | 0.07 / 0.5 cm | 0.04 / 0.3 cm |
| 6 h 差的最大值 | 92 cm | 54 cm |
| 最大差超过 10 cm 的站 | 101 / 214 | 56 / 220 |
| 最大差超过 50 cm 的站 | 8 | 0 |
| 6 h RMSE（各站中位数），×0.8 / ×1.0 / ×1.2 | 14.4 / 14.2 / 14.1 cm | 7.3 / 7.5 / 7.8 cm |

- 时间上：差只出现在下雨那几个小时，雨停即回到零；预报时效越长差越大（1 h 几乎为零，6 h 最大）。
- 响应接近线性、对称：雨每加 10%，6 h 预报在最敏感的站峰值处约加 20 cm；减 10% 约减同样多。
- 按喂进去的 6 h 雨量分：不到 1 mm 时差 0.03 cm；10 到 30 mm 约 2.5 cm；Beryl 超过 60 mm 时平均 16.5 cm。
- 空间上：Beryl 集中在休斯敦的城市小河（Buffalo Bayou、Cypress Creek、The Woodlands 一带，按类型中位数最大差 26 cm），沿海潮位站几乎不动（3 cm）；Francine 集中在 Baton Rouge 周围的小河（Amite、Comite 支流一带），沼泽和潮位站 2 cm 左右。
- 对误差的影响很小：各站 RMSE 中位数几乎不变。Beryl 雨加大略好，Francine 雨减小略好，方向相反。
- 最敏感的几个站，6 h 预报的峰值误差有 2 到 4 m（例如 Bear Branch 多报约 3.5 m），±20% 的雨只挪动几十厘米，盖不住实测。

和真实的降水预报误差比（两场风暴里 6 h 雨量超过 10 mm 的预报，HRRR 喂入值与实测之比）：10% 到 90% 分位是 0.31 到 2.78（Beryl）、0.43 到 5.75（Francine），落在 0.8 到 1.2 之间的不到两成。注意喂入的是 45 km 范围平均，实测是 15 km 范围平均，口径不完全一样。

读法：±10%、±20% 能回答“水位预报对雨量有多敏感、敏感的地方在哪”，但作为不确定性范围太窄，真实的降水预报误差比它大得多。

图和表（`deliverables/39_ensemble/`，`scripts/report/rain_perturbation_figs.py`）

- `rain_perturbation_hrrr_{beryl,francine}_five_stations_with_the_largest_spread.png`：最敏感的五个站，实测、预报和倍数之间的范围
- `rain_perturbation_hrrr_{beryl,francine}_five_stations_with_the_largest_spread_differences.png`：同五站，各倍数相对原预报的差
- `rain_perturbation_hrrr_{beryl,francine}_maps.png`：各站平均差、最大差、RMSE 变化的分布
- `rain_perturbation_hrrr_{Louisiana100m,Galveston100m,Texas100m}_five_fixed_stations.png`：每个域固定的五个站
- `rain_perturbation_hrrr_per_station.csv`：逐站结果

没做的：通过洪水地图看空间差异（等 Galveston 的映射模型定下来）；多产品成员（产品清单待定）。

## 四种大气产品的成员（2026-12-15）

产品清单（2026-12-15 定）：HRRR、RAP、NAM、GFS。

做法（`scripts/data/forecast_products.py` 取数，`scripts/report/ensemble_products.py` 出预报；sv7 `ensemble_v1/forecast_products_v1`、`ensemble_v1/members_four_products_v1`）

- 同一个模型（5 个随机种子的平均），过去的输入全部相同；成员之间只差未来 6 小时的风和雨来自哪种产品。
- 每个起报时刻，每种产品只用一个起算时次，取“起报时手里已有的最新一次”（这是我的取法）：HRRR 和 RAP 用 1 小时前的（每小时一次），NAM 用至少 3 小时前的、GFS 用至少 4 小时前的（每 6 小时一次）。
- 风：站点所在格点的 10 m 风，未来 1 到 6 小时逐时（HRRR、RAP、NAM 的格点风已转成东西、南北分量）。雨：未来 6 小时总量，站点周围约 45 km 的平均（HRRR 和 NAM 15×15 格，RAP 3×3 格，GFS 0.25 度只取所在格）。
- 数据从 NOAA 在 AWS 的公开存档按字节范围读取，只留站点值；4,570 个场，没有缺。
- 时段和站点同上：Beryl 214 站 20,488 次预报，Francine 220 站 21,317 次预报，每小时起报。
- 对照：此前测试用的输入（未来 6 小时的风来自再分析，雨来自 HRRR）。

RMSE（cm，全部预报合在一起；括号里是各站 6 h RMSE 的中位数）

| | Beryl 1 h | 3 h | 6 h | Francine 1 h | 3 h | 6 h |
|---|---|---|---|---|---|---|
| 此前测试的输入（再分析风，HRRR 雨） | 5.9 | 18.1 | 33.6 (14.2) | 3.2 | 6.7 | 12.2 (7.5) |
| HRRR | 5.7 | 17.6 | 34.0 (15.0) | 3.3 | 6.8 | 12.9 (8.0) |
| RAP | 5.8 | 18.8 | 38.1 (15.3) | 3.3 | 6.6 | 12.5 (7.6) |
| NAM | 5.9 | 18.3 | 34.6 (15.9) | 3.4 | 9.0 | 16.4 (8.5) |
| GFS | 5.9 | 18.5 | 32.5 (13.6) | 3.4 | 9.5 | 18.2 (8.6) |
| 四种的平均 | 5.8 | 17.7 | 33.5 (14.3) | 3.3 | 7.3 | 13.4 (7.9) |

成员之间的差（6 h 预报，四种产品里最大减最小）

| | Beryl | Francine |
|---|---|---|
| 各站平均差的中位数 | 4.2 cm | 3.5 cm |
| 各站最大差的中位数 | 50 cm | 35 cm |
| 最大差超过 10 cm 的站 | 168 / 214 | 182 / 220 |
| 最大差超过 50 cm 的站 | 107 | 83 |

- 比降水 ±20% 的差大得多（那里各站平均差的中位数是 0.7 和 0.4 cm）：这里风也换了，雨的落区和时间也不同。
- 空间上：Beryl 最大的是休斯敦的城市小河和河口（按类型中位数最大差 131 和 115 cm）；Francine 最大的仍是 Baton Rouge 周围的小河，但沿海潮位站也有 36 cm（降水扰动时只有 2 cm），那是风的差别。
- 没有哪一种产品在两场风暴里都最好：Beryl 里 GFS 最好、RAP 最差；Francine 里 HRRR 和 RAP 最好，NAM 和 GFS 明显差（6 h 16 到 18 cm 对 12 到 13 cm）。
- 四种的平均不比最好的单个成员好（两场都接近 HRRR 单独的结果）；比 HRRR 单独好的站约占一半（122 / 214，117 / 220）。
- 换成预报风以后（HRRR 一行对比第一行）误差只略增，说明此前用再分析风做的测试没有明显高估精度。

喂进去的量（`four_products_inputs.csv`）：6 h 雨量对实测的 RMSE，雨量超过 10 mm 时是 20 到 34 mm；预报风与再分析风的矢量差平均 2.0 到 2.5 m/s。

顺带看到的一点（没有改）：业务脚本 `scripts/operational/hrrr_wind.py` 直接用 HRRR 的格点风分量，没有转成东西、南北分量；在这三个域里夹角最多约 6 度，影响应当很小。

图和表（`deliverables/39_ensemble/`，`scripts/report/ensemble_products_figs.py`）

- `four_products_{Louisiana100m,Galveston100m,Texas100m}_five_fixed_stations_members.png`：每个域固定的五个站，每种产品一列，1、3、6 h 连续线
- `four_products_{...}_five_fixed_stations_range.png`：同五站，四种产品之间的范围和平均
- `four_products_{beryl,francine}_maps.png`：各站平均差、最大差、四种平均相对 HRRR 单独的 RMSE 变化
- `four_products_summary.csv`、`four_products_per_station.csv`、`four_products_inputs.csv`

没做的：把成员接到洪水地图（成员的淹没图、超过各深度的成员比例）；5 个随机种子是否也算成员、是否报告实测落在范围内的比例，待定。
