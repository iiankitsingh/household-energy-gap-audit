# Whole-day and multi-day missing-block reconstruction sensitivity

A retrospective extension of [Household Energy Gap Audit](../README.md), prepared for Ankit Singh with automated development assistance. Same historical source snapshot, no new measurements. Earlier tests removed 60 or 240 minutes, while almost 95% of naturally missing measurements in the source belonged to gaps at least 24 hours long. Here we mask whole 24-, 72-, and 120-hour blocks to evaluate a different, difficult missingness scenario. We estimate total recorded energy over these hypothetical gaps, not forecasts, tariffs, savings, household behavior or actual missing energy.

## Design

The source records calendar-minute active power (kW); a complete recorded day contains exactly 1,440 nonmissing minutes. Each complete day is summed from integer watts, dividing watt-minutes by 60,000 to convert to kWh. Recorded wall-clock dates are timezone naive, without DST correction. Historical references are fit only on 1,041 complete days in 2007–2009. 304 days in 2010 have complete measurements.

An eligible 2010 anchor has three complete 5-day windows: the target window and matching windows one week earlier and one week later. This same eligibility cohort supports all tested gap lengths beginning on the anchor date. Eligibility depends on completeness rather than actual energy. There are 119 rolling anchors, targeting 119, 165 and 211 unique days respectively for 1-, 3- and 5-day gaps. A fixed every-five-days secondary anchor grid yields 22 nonoverlapping target blocks at each duration (22/66/110 unique target days). The primary rolling cases and distinct secondary blocks reuse contextual observations and are not independent samples.

At each anchor, mask the first 1, 3 or 5 complete days. Five methods reconstruct the hidden daily totals (then sum to block total): observed-only zero, 2007–2009 complete-day average, historical weekday-specific average, matching observed prior-week days, and average of matching prior- and following-week days. The last method uses **retrospective** observed context only, not hidden days; it is not an online or forecasting method. Every target day is absent from the estimator's context and the historical references were fit before 2010. The independent test perturbs every hidden target total at every rolling anchor and verifies predictions and eligibility stay unchanged.

## Findings

Table: mean absolute error of total simulated block energy, kWh (lower better). The zero estimate is an observed-only lower bound because all recorded active-power values are nonnegative.

| Rolling cohort | 24h | 72h | 120h |
|---|---:|---:|---:|
| Observed-only | 23.603 | 70.859 | 117.423 |
| Historical average | 6.209 | 16.769 | 25.933 |
| Historical weekday | 6.108 | 16.921 | 26.316 |
| Prior matching week | 6.246 | 13.281 | 19.158 |
| Bracketing matching weeks | 5.505 | 11.383 | 15.224 |

The prior-plus-following-week average has smallest tested block MAE on the rolling cohort; over five days its 90th percentile absolute block error is still 33.630 kWh. Five-day block MAE divided by five (3.045 kWh/day equivalent) is not the same as mean daywise absolute error (5.281 kWh/day): opposing daily errors can cancel in totals. The historical weekday reference does not consistently improve on the global historical average.

| Fixed nonoverlapping cohort | 24h | 72h | 120h |
|---|---:|---:|---:|
| Observed-only | 23.216 | 69.580 | 117.501 |
| Historical average | 6.754 | 16.477 | 25.605 |
| Historical weekday | 6.858 | 17.219 | 26.290 |
| Prior matching week | 8.136 | 15.859 | 19.944 |
| Bracketing matching weeks | 7.126 | 12.295 | 15.912 |

The historical average has the smallest 24-hour block MAE in the secondary cohort, unlike the rolling cohort; the bracketing estimator retains the smallest 72- and 120-hour block errors. The fixed nonoverlapping cohort is small. The findings do not establish a universally best estimator or an unbiased recovery of real outages. Natural outages may cluster differently, start mid-day, span more than five days, or lack complete prior/following reference days. The eligibility rule selects unusually well-observed periods; only 211 distinct 2010 days contribute to the five-day rolling cohort.

All error measures, including bias, RMSE, medians, 90th percentiles and daywise absolute errors, are available in aggregate-only `metrics.json`. No row-level outcomes, source minute-level inputs, dated predictions, or day-level actual usage totals are shipped.

## Source and replay

Hebrail, G. & Berard, A. (2006). *Individual Household Electric Power Consumption*. UCI Machine Learning Repository. [DOI 10.24432/C58K54](https://doi.org/10.24432/C58K54). [Official dataset](https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption), CC BY 4.0. Exact archive SHA256 9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff; raw text SHA256 4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7. Source values remain in the original local ZIP; derived aggregate metrics retain UCI attribution.

The study protocol was frozen before computing the multi-day results (SHA256 7964dd516163c7c179855be6c5ed649e39e5e72e8cf96a277de83773d5ece9cf). Python 3.12.16, standard library only. Fetch with the pinned independent fetch helper or use the unchanged ZIP from the parent study:

```sh
python fetch.py
sh run.sh
# Or, using an existing pinned source ZIP:
sh run.sh ../data/source.zip
```

Independent audit re-parses all 2,075,259 source rows using Decimal and CSV, checks exact timestamp continuity and complete-day totals, independently enumerates eligibility by intersecting shifted sets of five-day-complete windows, uses rational arithmetic on daily and block errors, checks all 270 aggregate metric values and every hidden-target perturbation, and validates lower-bound and cancellation invariants. The aggregate reproduction writes no sensitive granular artifacts. No new license is granted for original study code, and no novelty, prospective validity, engineering/tariff, optimization or investment claim is made.

