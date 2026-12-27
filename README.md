# How missing electricity-meter readings affect daily consumption estimates

A reproducible retrospective data-quality audit prepared for Ankit Singh with automated development assistance. Historical one-household public data; no household identification, occupancy analysis, account linking, forecasts, tariff or savings claims.

## Why the missingness pattern matters

The source contains 2,075,259 contiguous recorded calendar-minute timestamps from December 2006 through November 2010 (timezone-naive wall-clock labels; no DST correction). 2,049,280 active-power values are present and 25,979 missing (1.252%). All timestamps occur exactly once in consecutive recorded minute order.

Although the missing fraction is small, the missingness is highly clustered: 71 consecutive runs, the longest 7,226 minutes (just over five days). 25,691 missing minutes (98.89%) belong to runs at least one hour long and 24,647 (94.87%) belong to runs at least 24 hours long. Uniformly dispersed artificial missing values therefore badly misrepresent the gap lengths of this meter record.

The actual measured values sum to 2,237,024,862 watt-minutes = 37,283.7477 kWh. This is **observed-only energy across the historical recording**, not total consumption including missing durations. Missing and partial boundary minutes remain explicitly recorded in the aggregate tables. There were 1,358 complete days, 82 calendar days with missing active-power measurements and two partial timestamp boundary days.

## Controlled reconstruction sensitivity

304 complete recorded days in January–November 2010 serve as retrospective targets. For each day, four pre-specified masks remove 60 or 240 minutes in either one contiguous block or uniformly dispersed without replacement. Every method sees the same retained measurements; original measurements supply exact day-energy totals. This produces 1,216 day-mask cases and 4,864 daily reconstructions.

Four reconciliation methods:
- Observed-only sum (equivalent to assigning zero energy to missing minutes; a lower bound here because all recorded watts are nonnegative).
- Scale observed mean power by the full 1,440-minute day length.
- Fill missing values with fixed mean watts for the weekday and minute-of-day slot, fit to all valid minutes in 2007–2009 (1,569,894 observations, at least 152 per slot).
- Linear interpolation across observed bracketing minutes within each day, extending the nearest observation at day boundaries. This is retrospective reconstruction, not online imputation or a forecast.

| Removal pattern | Observed only MAE | Mean-scaled MAE | Prior slot MAE | Linear interpolation MAE |
|---|---:|---:|---:|---:|
| 60 minutes dispersed | 1.057 | 0.088 | 0.273 | 0.016 |
| 60 minutes contiguous | 1.051 | 0.582 | 0.515 | 0.229 |
| 240 minutes dispersed | 4.214 | 0.183 | 1.063 | 0.032 |
| 240 minutes contiguous | 4.505 | 2.021 | 1.722 | 1.557 |

Units kWh/day, lower better. For the 240-minute contiguous case, the 90th percentile absolute reconstruction errors are 7.593, 4.237, 4.062 and 3.282 kWh, respectively. Sums without adjustment systematically understate measured-day energy. Mean scaling assumes missing minutes consume the same mean as observed ones; calibration and testing on dispersed missingness alone can make that assumption seem much stronger than it is.

All tested methods show substantially different behavior across missingness patterns. Interpolation has the smallest tested errors on these masks, but 240-minute contiguous masks are far more difficult than 240 randomly dispersed minute values. **The real record's predominant missing gaps are even longer (≥24 h) than either synthetic gap size**, so the results do not validate imputing natural outages. In particular, the 0.032 kWh error on dispersed 240-minute masks should not be interpreted as realistic accuracy over multi-day outages. No artificial mask was selected after observing its outcome.

## Data and provenance

Hebrail, G. & Berard, A. (2006). *Individual Household Electric Power Consumption*. UCI Machine Learning Repository. DOI [10.24432/C58K54](https://doi.org/10.24432/C58K54). [Official data page](https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption); source license [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Source documentation describes minute-averaged active power in kilowatts. The exact decimal parser converts values to integer watts; each minute contributes watts/60,000 kWh.

Official archive SHA256 9f84b46ade8a2d8e1286ec4b2b6c2987a45a755c59f263be3b3b3d10dfbda3ff; uncompressed text SHA256 4259c9d7ece5dbee9ab8d53682baac68d791c864f0f64a52b4043cb3b90894b7. Source uses missing markers represented by '?' or blank; parser accepts both, never treats either as zero. No individual identification, address reconstruction or appliance/occupancy inferences were attempted. Raw minute-level data, daily energy totals and individual dated mask outcomes are deliberately not redistributed in this archive. Only aggregate monthly coverage and pooled metrics are included; detailed results can be regenerated locally for verification. Derived aggregates retain source attribution.

The protocol was frozen and hashed before downloading the dataset. SHA256 8bd8df21af65c4d6ddb8aa41806ed6f3eaa545b231d5a1e6d7f93eccbf17e5a8.

## Reproduce and verify

Python 3.12.16, NumPy 2.3.5 on Linux cloud CPU. Install pinned requirements in an isolated environment, then run:

    python fetch.py
    sh run.sh

The historical shell runner writes into `results/` and requires exact Linux-reference bytes. For a non-destructive replay that also runs the strict coverage audit and distinguishes the documented Python-version-only metadata difference, see [optional portable replay](PORTABLE-REPLAY.md).

The official download fetcher verifies the pinned archive digest before writing. The study operates on the original ZIP and generates local aggregate daily/monthly coverage and simulated masking results. Four independent tests run a second streaming parser based on Decimal rather than integer string splitting over all 2,075,259 rows; independently verify raw source hash, exact total and daily/monthly energy, timestamp continuity and missing runs, full simulation eligibility and metrics. On a fixed subset of complete days, an independent rational linear-interpolation and slot-mean oracle verifies all methods, and perturbing hidden readings leaves reconstructed values unchanged. Both full runs regenerate all four output files byte-for-byte on the stated environment. REPLAY_HASHES.txt records the expected fingerprint of each output without redistributing dated daily or mask records. Those detailed output files and the source archive are explicitly gitignored. The optional stricter entry point, `python3 audit_strict.py data/source.zip results`, runs the unchanged original audit and additionally requires exact complete daily/monthly keys, every protocol scenario/day pair, all methods and metric counts, and source coverage/truth totals. Its extra regression rejects omitted or duplicate coverage in locally generated records. This preserves original audit.py and historical checksums/result fingerprints.

## Limits

This is one historical household, not a representative building stock. Artificial masks differ from natural missingness, and their day-energy error estimates do not establish recovery of missing actual energy. Some measured days are excluded as they lack a complete reference; selection may alter the sample. No causal, prospective, business ROI, nationwide generalization or deployment claims. No new licensing terms are granted for original study code.

## Follow-up: whole-day and multi-day gaps

[Multi-day gap sensitivity](multiday-gap-sensitivity/README.md) compares 24-, 72- and 120-hour artificial contiguous gaps on 119 matched historical rolling anchors plus 22 fixed nonoverlapping blocks. Bracketing-week estimates use later observed context and are not forecasts. Five independent tests and Mac replay matched all numerical metrics; only interpreter metadata differed. Published aggregate results only, no raw readings or individual dated predictions. This does not establish recovery of actual outages or general household behavior.

## Follow-up: measurement cadence and phase sensitivity

[Cadence thinning sensitivity](cadence-sampling-sensitivity/README.md) retrospectively compares 149,380 fixed day-phase proxies across 1,358 source-complete days and four cadences. Pooled bias is exactly zero by the all-phase identity, but pooled MAE rises from .183 kWh (5 minutes) to 1.759 kWh (60 minutes); exact interval means preserve the recorded-day energy. Independent Decimal source audit, seven tests and byte-identical cloud replay pass. Aggregate-only measurement proxy, no occupancy, actual meter, tariff, savings or forecast claim.
