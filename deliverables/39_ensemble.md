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
