# Email draft, 21 December 2026 (to Dr. Xue)

**Subject:** Rain product (precip.ai) and progress with the HCFCD gauge data

Dear Dr. Xue,

Two short updates.

**1. The rain product I mentioned (precip.ai) does not help us.**

- Its observed rainfall is essentially MRMS (radar, then the gauge-corrected MRMS, then a blend with URMA). In the company's own comparison its hourly error at rain gauges is the same as that of MRMS, which we already use in real time.
- The hourly archive starts in 2019 at the earliest, so it does not cover our training years (2014 to 2022), and no archive of its forecasts is offered to test with.
- Access is by single point and paid; no terms for research use are given.

**2. HCFCD gauge data (the September 2021 set prepared for Daoyang's paper).**

- Flood map check, Nicholas, 160 gauges: on the small creeks the numerical model gives about one third of the observed rise, and the flood map trained on it about half. The 100 m grid has no channel at most of these gauges. On the three main channels it is fine, as Daoyang found.
- Between two gauges of the same creek the level can be taken from the gauges upstream and downstream: RMSE at a hidden gauge 0.47 / 0.35 m (mean / median) during Nicholas.
- HCFCD publishes the full record of all its gauges (5-minute, 1986 to now). I checked 2021 against the set we were given: same data.
- LSTM on the urban creeks (71 USGS gauges, rises of 1 m or more in 2024 to 2025): RMSE 6 / 6 cm at 1 h and 31 / 29 cm at 6 h (mean / median); with the observed rain of the next 6 h the 6 h error drops to 20 / 20 cm. So the 6 h forecast there is limited by the rain forecast, not by the number of gauges.

My plan is to add the HCFCD gauges to the LSTM and to the flood map of Galveston100m (more points on the creeks, mainly for 1 to 3 h). Is it fine with you and Daoyang that I use the whole set for this?

Best,
Yixuan
