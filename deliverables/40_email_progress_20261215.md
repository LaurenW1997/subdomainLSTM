# Email draft, 15 December 2026 (to Dr. Xue, Daoyang, Ziyan)

**Subject:** LSTM-driven flood map: Hurricane Francine, ensemble, and the real-time test

Dear Dr. Xue, Daoyang and Ziyan,

Here is a summary of where the flood map driven by the LSTM water-level forecast stands. Sections 1 to 3 are for Louisiana100m; section 4 is a note on Galveston100m and section 5 the next step. Figures are attached.

**1. Hurricane Francine (September 2024, a storm neither the LSTM nor the mapping model has seen)**

A 1 to 6 h LSTM forecast from every hour of 10 to 13 September (96 forecast times, HRRR wind and rain), each turned into a whole-grid map with P2M.

Against observations (RMSE, mean / median of the gauges, m):

| Gauges | 1 h | 3 h | 6 h |
|---|---|---|---|
| 300 marsh gauges (CRMS) | 0.11 / 0.09 | 0.11 / 0.09 | 0.12 / 0.10 |
| 16 gauges in the water that are control points | 0.07 / 0.08 | 0.08 / 0.08 | 0.11 / 0.12 |
| 39 gauges in the water that are not control points | 0.34 / 0.14 | 0.35 / 0.17 | 0.37 / 0.17 |

The mean of the last row is lifted by three inland river gauges whose rivers carry no stage in the grid (1.4 to 3.5 m off); without them it is 0.22 / 0.16 m at 6 h.

Against the numerical hindcast, in the form of Table 1 of Bao et al. (2025), peak depth on land (40,530 km²): RMSE 0.28 m at 1 h to 0.31 m at 6 h, NSE 0.52 to 0.40; averaged peak 0.37 m in the numerical model and 0.37 to 0.43 m in the map; land deeper than 0.5 m 11,421 km² against 11,510 to 13,058 km². The maps in the form of his Fig. 3 and Fig. 4 are attached.

Weak places: the 6 h forecast overshoots the peak east of the Mississippi (Caernarvon and Black Bay 1.0 to 1.2 m too high; the 1 h and 3 h forecasts do not); the map is 0.3 to 0.6 m too high around Lake Charles.

**2. Ensemble of the 6 h forecast**

Following Daoyang's ensemble approach, the members differ in the atmospheric forecast product that gives the wind and rain of the six target hours (HRRR, RAP, NAM, GFS); the LSTM and all past inputs are the same. A forecast from every hour of Hurricanes Beryl (214 stations) and Francine (220 stations).

RMSE of the 6 h forecast, mean / median of the stations (cm):

| | HRRR | RAP | NAM | GFS | Mean of the four |
|---|---|---|---|---|---|
| Beryl | 23.3 / 15.0 | 25.9 / 15.3 | 24.8 / 15.9 | 22.4 / 13.6 | 23.1 / 14.3 |
| Francine | 9.7 / 8.0 | 9.5 / 7.6 | 11.6 / 8.5 | 12.8 / 8.6 | 10.0 / 7.9 |

- No product is the best in both storms, and the mean of the four is about as good as the best single member.
- The spread between the members (largest minus smallest 6 h forecast, mean over the forecasts of a station) is 6.5 / 4.2 cm in Beryl and 5.6 / 3.5 cm in Francine (mean / median of the stations). It is largest at the urban creeks of Houston and the creeks around Baton Rouge.
- Ensemble flood map of Francine: the members differ mainly in the forecasts around landfall. In the forecast of 11 September 18 UTC, the land deeper than 0.5 m 6 h ahead is 5,988 / 5,284 / 8,031 / 8,969 km² (HRRR / RAP / NAM / GFS). For the peak of the storm, 12,151 km² are deeper than 0.5 m in all four members and 13,839 km² in at least one.
- Scaling the rainfall of one product by 0.8 to 1.2 changes the forecast far less than changing the product (spread of 0.4 to 0.7 cm, median of the stations).

**3. Real-time test (trial under my own account, 30 November to 15 December 2026)**

- The trial ran every 6 h for 59 forecast times. At the 30 control points the RMSE of the forecast is 2.5 / 4.7 / 6.6 cm at 1 / 3 / 6 h; in the largest event of the period (12 to 14 December: rain, then high water of 0.7 to 1.0 m NAVD88 at the coast) it is 4.7 / 8.8 / 12.4 cm.
- A forecast and a map from every hour of 11 to 15 December (96 forecast times, made afterwards), RMSE of the forecast, mean / median of the stations (cm):

| Stations | 1 h | 3 h | 6 h |
|---|---|---|---|
| All three domains (413) | 1.7 / 1.0 | 4.2 / 3.0 | 7.4 / 5.4 |
| Louisiana100m (201) | 1.7 / 1.0 | 4.5 / 3.2 | 8.2 / 5.8 |
| Galveston100m (149) | 1.9 / 1.4 | 5.1 / 4.4 | 8.6 / 7.7 |
| Texas100m (80) | 1.1 / 0.5 | 2.2 / 1.1 | 3.3 / 2.1 |

- Water level of the map at the gauges in the water: 0.06 to 0.10 m at the control points (0 to 6 h); 0.39 / 0.15 m (mean / median) at the other gauges, with the same three inland river gauges 2 to 4 m off as in Francine.
- The 6 h forecast is 0.14 to 0.27 m low at the peak of 14 December on the coast west of the Mississippi.
- The ensemble in the same days: NAM is no longer in the public archive after 3 November 2026, so three members. RMSE at 6 h (mean / median of 409 stations, cm): HRRR 7.4 / 5.5, RAP 7.6 / 5.6, GFS 6.7 / 5.2, mean of the three 6.8 / 5.4. The spread between the members (2.9 cm on average) is smaller than the error (4.2 cm), and the low peak west of the Mississippi is low in all three, so the range of the products cannot yet serve as an error range.
- Not checked in real time: the depth on land (the marsh gauges are not real-time).
- One problem found and fixed: 26 USGS gauges report two series of the water level (for example inside and outside a lock chamber); the fetch now reads one per gauge.

**4. Galveston100m**

The flood map there is weak at the urban creeks of Houston. The numerical runs the mapping model learns from do not match the gauges there (in Harvey, 24 of 30 urban creek gauges are more than 0.5 m off), and the map inherits this: 0.7 to 0.9 m at gauges that are not control points, while the LSTM itself is accurate at the same gauges (0.12 m at 6 h in Beryl). I am working on this.

**5. Next step**

Add Ziyan's West Texas domain once his data are ready (I have asked him and he is preparing them).

Best regards,
Yixuan

---

Attachments (paths in the repository):

1. `deliverables/35_floodmap/as_in_the_paper_francine_flood_map_product_marsh_level_on_ground_below_1m_whole_grid_peak_maps.png` (Francine, form of Fig. 3)
2. `deliverables/35_floodmap/as_in_the_paper_francine_flood_map_product_marsh_level_on_ground_below_1m_whole_grid_peak_differences.png` (form of Fig. 4)
3. `deliverables/35_floodmap/as_in_the_paper_francine_flood_map_product_marsh_level_on_ground_below_1m_whole_grid_table.png` (form of Table 1)
4. `deliverables/39_ensemble/four_products_Louisiana100m_five_fixed_stations_members.png` (ensemble members, Francine)
5. `deliverables/39_ensemble/floodmap_francine_peak.png` (ensemble flood map, Francine)
6. `deliverables/38_floodmap_trial/realtime_hourly_20261211T18_to_20261215T17_forecast_fixed_stations_three_domains.png` (real-time forecast, three domains)
7. `deliverables/38_floodmap_trial/realtime_product_map_forecast_of_20261214T08_marsh_ground_below_1m.png` (real-time map)
8. `deliverables/39_ensemble/realtime_december_2026_three_products_Louisiana100m_five_fixed_stations_range.png` (real-time ensemble)
