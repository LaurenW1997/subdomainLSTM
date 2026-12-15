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

## 成员接到洪水地图：Louisiana，Francine（2026-12-15）

思路：站点预报做四份（四种产品的风雨）→ 产品在用的出图程序原样各出一套淹没图 → 合成 ensemble 地图。映射模型和出图程序没有改。

做法（sv7 `ensemble_v1/floodmap_francine_v1/`，约 1.5 GB；程序在 `scripts/p2m/ensemble/` 和 `scripts/p2m/forecast_inputs_products.py`）

- 站点预报：控制点（36 站表）、沼泽水位用的 146 站、泄洪道 12 站，各做 HRRR、RAP、NAM、GFS 四份（`station_forecasts/`），格式同原来回放用的文件。
- 出图：`floodmap_cycle_v17.py`（全网格、30 个控制点、沼泽部分、水面贴站、Atchafalaya 泄洪道），选项同 `floodmap_replays_at_v6.sh`，只换三份预报文件。8 个起报时刻：2024-09-11 00 时到 09-12 18 时（UTC），每 6 小时；4 个成员共 32 张，全部正常出完（`member_<产品>/maps/`）。
- 合成（`ensemble_floodmap.py`，`ensemble/`）：逐网格的成员平均水深、成员之间的差（最大减最小）、超过 0.1 / 0.5 / 1.0 m 的成员数；各成员淹没面积；整场风暴的峰值图（`ensemble_peak.nc`）。
- 对实测：同 `floodmap_replay_score.py` 的做法，沼泽站实测水深（实测水位减测量的沼泽面，不小于零）对图上站点周围 3 格的中位数。

结果

成员只在登陆前后那一两次预报里不同，其余时刻四张图几乎一样（登陆约在 9 月 11 日 22 时 UTC）。

| 起报时刻（UTC），6 h 预报 | 水深 ≥ 0.5 m 的陆地面积（km²）：HRRR / RAP / NAM / GFS | 四个成员都 ≥ 0.5 m | 至少一个 ≥ 0.5 m | 成员差 > 0.25 m 的面积（km²） |
|---|---|---|---|---|
| 09-11 00 | 2,466 / 2,627 / 2,414 / 2,487 | 2,362 | 2,676 | 159 |
| 09-11 06 | 4,832 / 4,681 / 4,528 / 4,825 | 4,308 | 5,036 | 160 |
| 09-11 12 | 4,633 / 3,824 / 3,987 / 3,748 | 3,576 | 4,760 | 163 |
| 09-11 18 | 5,988 / 5,284 / 8,031 / 8,969 | 5,165 | 9,632 | 5,266 |
| 09-12 00 | 10,717 / 10,888 / 11,832 / 12,074 | 10,293 | 12,542 | 2,663 |
| 09-12 06 | 10,218 / 10,341 / 10,158 / 10,098 | 10,036 | 10,398 | 63 |
| 09-12 12 | 7,144 / 7,181 / 7,167 / 7,188 | 7,120 | 7,222 | 24 |
| 09-12 18 | 5,900 / 5,902 / 5,909 / 5,896 | 5,849 | 5,953 | 30 |

- 成员之间的差随预报时效增大：有水的网格上平均差，1 h 最多 0.02 m，6 h 最多 0.18 m（都出现在 09-11 18 时那次）。
- 整场风暴的峰值水深：≥ 0.5 m 的面积 HRRR 12,448、RAP 12,315、NAM 13,124、GFS 13,527 km²；四个成员都到的 12,151，至少一个到的 13,839 km²。≥ 1.0 m：3,606 / 3,547 / 4,541 / 4,092，都到的 3,307，至少一个到的 4,888 km²。
- 空间上，差集中在登陆点以东的沼泽和 Pontchartrain 湖西南一带（图 `floodmap_francine_lead6_20240911T18.png`）。

对沼泽站实测水深的 RMSE（m；8 个起报时刻合计，约 1,857 对）

| | 1 h | 3 h | 6 h |
|---|---|---|---|
| HRRR | 0.178 | 0.175 | 0.202 |
| RAP | 0.178 | 0.176 | 0.203 |
| NAM | 0.177 | 0.170 | 0.186 |
| GFS | 0.176 | 0.170 | 0.187 |
| 四个成员的平均水深 | 0.177 | 0.172 | 0.191 |

- 差别全部来自 09-11 18 时那一次（6 h：HRRR 0.39、RAP 0.39、NAM 0.29、GFS 0.32、平均 0.34 m）；其余 7 次各成员相差不到 0.01 m（只有 09-12 00 时 NAM 0.245 对 HRRR 0.206）。
- 这一场里 NAM 和 GFS 在沼泽上反而好一些，和全部站点的结果（HRRR、RAP 更好）相反：全部站点的误差主要在内陆小河，沼泽站看的是风暴潮。只有一场风暴、一个时刻，不能说哪种产品更好。
- 和此前回放的图（再分析风、HRRR 雨）在共同的 3 个时刻比，6 h：0.249 m；HRRR 0.266、RAP 0.268、NAM 0.234、GFS 0.236、平均 0.245 m。
- 出图程序的提示：6 张图里有内陆河站的预报水位“远离训练年份里的任何值”而没有用于沼泽部分（07375170、07375175 在 09-12 12 和 18 时，四个成员都有，是实测本身高；07378083、07379050 在 NAM 和 GFS 的 09-12 00 时）。

图和表（`deliverables/39_ensemble/`，`scripts/p2m/ensemble/ensemble_floodmap_figs.py`）

- `floodmap_francine_peak.png`：峰值水深的成员平均、成员之间的差、峰值 ≥ 0.5 m 的成员数
- `floodmap_francine_peak_members.png`：四个成员各自的峰值水深
- `floodmap_francine_lead6_20240911T18.png`：成员差别最大的那次预报（6 h）
- `floodmap_francine_area.png`：各成员的淹没面积随时间
- `floodmap_francine_area_by_time.csv`、`floodmap_francine_marsh_gauges_rmse.csv`

没做的：只有 4 个成员、1 场风暴，范围是否盖得住实测没有检验；图只在沼泽站对过实测；Galveston 和 Texas 没有做。
