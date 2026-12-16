# Email draft, 15 December 2026 (to Dr. Xue, Daoyang, Ziyan)

**Subject:** Flood map driven by the LSTM forecast: Hurricane Francine, ensemble, and a real-time test

Dear Dr. Xue, Daoyang and Ziyan,

Attached are the results of the flood map product of Louisiana100m driven by the LSTM forecast: Hurricane Francine, the ensemble, and a real-time test of the last days.

**Setup**

- Product: LSTM forecast 1 to 6 h ahead at the gauges, then P2M, for the whole Louisiana100m grid; a new map from every hour.
- Hurricane Francine (2024): 96 forecast times, 10 to 13 September. Francine is outside the training years of the LSTM, but its hindcast is in the training of the mapping model.
- The sea level of the numerical model lies about 0.35 m below the observed one, so the product adds 0.35 m to the water levels it is fed. For the comparison with the numerical model, the water level of the numerical model is raised by the same 0.35 m.
- Ensemble: following Daoyang's approach, the members take the wind and rain of the next 6 h from different atmospheric forecast products (HRRR, RAP, NAM, GFS); the LSTM is the same.
- Real time: 96 forecast times, 11 to 15 December 2026, the largest event since the trial began on 30 November.

**Hurricane Francine**

| | 1 h | 3 h | 6 h |
|---|---|---|---|
| Against observations: RMSE of the water level at 353 gauges, mean / median (m) | 0.13 / 0.09 | 0.14 / 0.09 | 0.15 / 0.10 |
| Against the numerical model: RMSE of the peak depth, entire area (m) | 0.22 | 0.23 | 0.31 |

The paper reports 0.26 to 0.29 m for the entire area (432 km²); ours is 103,231 km².

**Ensemble: RMSE of the 6 h LSTM forecast, mean / median of the stations (cm)**

| | HRRR | RAP | NAM | GFS | Mean of the four |
|---|---|---|---|---|---|
| Beryl (214 stations) | 23.3 / 15.0 | 25.9 / 15.3 | 24.8 / 15.9 | 22.4 / 13.6 | 23.1 / 14.3 |
| Francine (220 stations) | 9.7 / 8.0 | 9.5 / 7.6 | 11.6 / 8.5 | 12.8 / 8.6 | 10.0 / 7.9 |

Ensemble flood map of Francine: at the peak of the storm, 12,151 km² are deeper than 0.5 m in all four members and 13,839 km² in at least one.

**Real time, 11 to 15 December 2026**

| | 1 h | 3 h | 6 h |
|---|---|---|---|
| LSTM forecast: RMSE at 413 stations of the three domains, mean / median (cm) | 1.7 / 1.0 | 4.2 / 3.0 | 7.4 / 5.4 |
| Flood map: RMSE of the water level at 52 gauges, mean / median (m) | 0.29 / 0.11 | 0.29 / 0.11 | 0.31 / 0.13 |

Ensemble in real time: NAM is not in the public archive after 3 November 2026, so three members. RMSE of the 6 h forecast (cm): HRRR 7.4 / 5.5, RAP 7.6 / 5.6, GFS 6.7 / 5.2, mean of the three 6.8 / 5.4.

**What I see**

- The error of the map grows little from 1 h to 6 h, in Francine and in real time.
- No product is the best in both storms; the mean of the members is about as good as the best single member.
- In real time the members lie closer to each other than to the observation (2.9 cm against 4.2 cm at 6 h), so their range is not yet an error range.
- The depth on land could not be checked in real time, because the marsh gauges are not real-time.

**Galveston100m**

The flood map there is weak at the urban creeks of Houston: the numerical runs the mapping model learns from do not match the gauges there, and the map inherits this. I am working on it.

**Next step**

Add Ziyan's West Texas domain once his data are ready (I have asked him and he is preparing them).

**Attachments**

1. Francine: peak maps of the numerical model and of the product for lead 1 to 6 h
2. Francine: differences of the peak, product minus numerical model
3. Francine: table
4. Ensemble at the stations, 6 h forecast of every member: Louisiana100m (Francine)
5. Ensemble at the stations, 6 h forecast of every member: Galveston100m (Beryl)
6. Ensemble at the stations, 6 h forecast of every member: Texas100m (Beryl)
7. Ensemble at the stations in real time, 6 h forecast of every member: Louisiana100m
8. Ensemble at the stations in real time, 6 h forecast of every member: Galveston100m
9. Ensemble at the stations in real time, 6 h forecast of every member: Texas100m

Comments are welcome.

Best,
Yixuan

---

Attachment files (paths in the repository):

1. `deliverables/35_floodmap/as_in_the_paper_francine_flood_map_product_against_numerical_model_raised_by_0p35m_whole_grid_peak_maps.png`
2. `deliverables/35_floodmap/as_in_the_paper_francine_flood_map_product_against_numerical_model_raised_by_0p35m_whole_grid_peak_differences.png`
3. `deliverables/35_floodmap/as_in_the_paper_francine_flood_map_product_against_numerical_model_raised_by_0p35m_whole_grid_table.png`
4. `deliverables/39_ensemble/four_products_Louisiana100m_five_fixed_stations_member_lines_6h.png`
5. `deliverables/39_ensemble/four_products_Galveston100m_five_fixed_stations_member_lines_6h.png`
6. `deliverables/39_ensemble/four_products_Texas100m_five_fixed_stations_member_lines_6h.png`
7. `deliverables/39_ensemble/realtime_december_2026_three_products_Louisiana100m_five_fixed_stations_member_lines_6h.png`
8. `deliverables/39_ensemble/realtime_december_2026_three_products_Galveston100m_five_fixed_stations_member_lines_6h.png`
9. `deliverables/39_ensemble/realtime_december_2026_three_products_Texas100m_five_fixed_stations_member_lines_6h.png`
