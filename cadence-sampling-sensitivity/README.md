# Temporal cadence thinning of complete recorded-day energy

This is an independent retrospective data-quality extension of the [household energy gap audit](../README.md). Its distinct question is whether retaining one original minute-averaged reading per longer fixed block and treating it as a proxy for the complete interval changes estimated recorded-day energy. Unlike the earlier artificial-gap reconstruction studies, this fixed grid examines every sampling phase at four cadences and contrasts snapshot proxies against exact interval averaging. It does not measure the accuracy of a real meter, infer household occupancy or activities, reconstruct natural missingness, or forecast energy use.

## Findings

The existing pinned public source contains 2,075,259 recorded minute labels and 1,358 complete recorded calendar days of 1,440 valid minute-average active-power observations each. All 84 incomplete or boundary days are excluded, without estimating their missing consumption. For each complete day, each cadence and each possible fixed phase, retain one original minute average per block and multiply its power by the block duration. The reference is the sum of all 1,440 original measured minutes (watt-minutes divided by 60,000 = kWh). Exact integer arithmetic and rational aggregate statistics are used without rounding intermediate totals.

| Cadence (min) | Day-phase cases | MAE (kWh) | P90 absolute error (kWh) | Absolute error >1 kWh | P90 daily worst-phase error (kWh) |
|---:|---:|---:|---:|---:|---:|
| 5 | 6,790 | 0.183 | 0.404 | 0.12% | 0.608 |
| 15 | 20,370 | 0.544 | 1.164 | 14.80% | 1.989 |
| 30 | 40,740 | 0.982 | 2.110 | 39.47% | 3.985 |
| 60 | 81,480 | 1.759 | 3.802 | 61.34% | 7.785 |

- The pooled signed mean error is **exactly zero** at every tested cadence. That is a mathematical identity: the mean of all phase-proxy totals uses each original minute once and equals the reference. It does not establish accuracy for any particular fixed phase. The 60-minute phase-specific mean absolute error ranges from 1.659 to 1.868 kWh across the tested phase options; we do not disclose phase identifiers or individual day totals.
- Coarser cadence proxies show larger pooled absolute error on this fixed cohort. For example, 60-minute proxies exceed 2 kWh absolute error in 34.49% of the crossed day-phase cases, even though pooled bias is exactly zero. The P90 of per-day maximum phase error (7.785 kWh) describes the aggregate distribution of each day's worst phase, not an observed sequence of meter errors.
- An actual exact interval-average calculation is fundamentally different: summing the exact mean of every contiguous interval multiplied by its duration preserves the measured-day total. Across all 619,248 interval blocks and 5,432 cadence-day comparisons, both interval-average and all-phase controls matched the original day total exactly. The original values already represent one-minute averages; selecting one such reading does not turn it into a measurement of the whole wider interval. The study does not assert that any real instrument uses the proxy or how a particular instrument integrates energy.

All numbers are descriptive summaries of crossed fixed day/phase combinations on one historical meter record, not independent trials, population estimates or uncertainty bounds. No occupancy/activity, tariff, cost, savings, operational recommendation, causality or future consumption claim is made. Calendar times are timezone-naive source labels; there is no DST or elapsed-time inference.

## Reproduce and verify

The [original UCI source](https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption) is Hebrail, G. & Berard, A. (2006), *Individual Household Electric Power Consumption*, DOI [10.24432/C58K54](https://doi.org/10.24432/C58K54), CC BY 4.0. Use the existing parent `fetch.py` to retrieve its exact pinned source archive if needed. This extension uses the original ZIP SHA-256 `9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff` and uncompressed text SHA-256 `4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7`. No new data source, license or original source files are redistributed.

From this extension directory in the parent checkout (pinned baseline `45e96a7224c6bca0f61ae63f52c6fc6acac9481d`), with the existing parent NumPy dependency installed and the verified source ZIP locally available:

```sh
python -m unittest -v
python study.py --source ../data/source.zip --out fresh-results
python audit.py --source ../data/source.zip --out fresh-results
diff -qr results fresh-results
```

Tested Python 3.12.16, NumPy 2.3.5 on Linux x86_64. The runner verifies source archive and raw member fingerprints, recorded timestamp continuity, source coverage and exact eligible-day criteria. Independent audit uses separate standard-library CSV/Decimal parser, arbitrary-precision integer phase loops, exact fractional interval means and independently aggregated histogram quantiles and threshold counts. It reparses all 2,075,259 source rows, independently computes all 149,380 day-phase proxies and 619,248 interval control blocks, and agrees with all four exact aggregate summaries and coverage. Seven controls pass, including constant and known linear inputs, phase/interval identities, missing/partial eligibility and exact quantiles. Two full runner executions produced byte-identical aggregate files.

Only [four aggregate cadence rows](results/summary.csv) (exact rational kWh values and threshold proportions) and [coverage totals](results/coverage.json) are distributed. No raw minute values, individual day/phase errors, dates, phase-by-phase measurements or time-of-day profiles are emitted by the extension even locally. The original frozen results and source rights remain unchanged. Existing code license and source attribution apply. Prepared with automated development assistance; not peer reviewed or a claim of novelty or official endorsement.
