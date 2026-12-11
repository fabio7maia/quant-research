# Legacy replication on the 34-name cohort (Phases 2 and 3)

**The data here is reconstructed, not the lost original.** The original session caches no longer
exist. Prices (Yahoo), SEC facts and membership files were acquired again on 2026-12-11, so any
agreement or difference is between the documented method on today's vintage and the numbers the
dossier reports.

**No period here is a holdout.** 2013-2025 and January to November 2026 were already studied, and
used repeatedly, by the original research. Only the sessions from 2026-12-01 to END (2026-12-09)
are new, which is far too short to say anything.

**Reproduction is not validation.** The legacy engine keeps the original approximations on purpose
(same-day filings, execution-day eligibility, current SIC, approximate fee sizing, adjusted close as
trade price, a cohort made of survivors: findings F01, F03, F04, F05, F19, F20). The engine code was
already in this repository, written to follow the original method, so this is not a clean-room
second implementation. Matching numbers show that the reported figures follow from the documented
rules and public data; they say nothing about whether the strategies work.

## Run identity

| Item | Value |
|---|---|
| Run | `legacy-core34-v2` (engine `legacy`, commit `6299a9817ac6c44f2022a17884acff398721664b`, reproducible: yes) |
| `run.json` sha256 | `c8d88b26435a64b8b5d41680222e01cbce6c50b33f761c84cfb772a6cee52db5` (local, `data/runs/legacy-core34-v2/`) |
| Protocol v2 sha256 | `09e0d23b2b73fdbd37b5e3ba3cc26873b6bd90154168e7ef5316d496275a34f4` |
| Checkpoints sha256 | `6419969912df4b8ece54ce3ae93b384cae2cc7e8903ce61c9f09aad4fd2a01e0` |
| Parity aggregate | `results/independent-audit/legacy/core34-v2.json`, sha256 `be1cbd08c05f71da47ca4983abfe74125649195c5a808ba9c9ef2a03de08b57b` |
| Diagnostics | `results/independent-audit/legacy/core34-v2-diagnostics.json`, sha256 `b1b99a36252d01909b9ea45456517a1ef8fd284e3a220be8ab142ead2ca7d67b` |
| Dataset | `core34-v2`, END 2026-12-09, validation `passed_with_warnings` |
| Sources | `results/independent-audit/sources/core34-v2.json` |

## Result

All ten legacy strategies of this phase and the three controls are **reproduced** under the frozen
rule (CAGR within 0.05 pp, maximum drawdown within 0.10 pp, Sharpe within 0.01, final capital within
0.5% on 2013-2025). Of the checkpoint rows, 517 are within tolerance, 245 have no tolerance
(all agree within 0.008 in their own unit), none diverges and 406 are not computed here (see the last
section). The largest final-capital difference over all computed rows is USD 0.07. S09 (QARP4) is not
run in this phase; it belongs to Phase 6 (see the S09 section at the end).

## 2013-2025: reported against reproduced

USD 10,000 initial capital, 0.10% per traded notional. Each cell is reported / reproduced.

| Strategy | CAGR % | Max drawdown % | Sharpe | Final capital USD | Delta CAGR / MDD / Sharpe / NAV | Legacy verdict |
|---|---|---|---|---|---|---|
| S01 | 20.49 / 20.486 | -31.73 / -31.728 | 1.05 / 1.050 | 112,633.89 / 112,633.93 | -0.004 / +0.002 / -0.000 / +0.0000% | reproduced |
| S02 | 20.30 / 20.298 | -30.21 / -30.208 | 1.04 / 1.043 | 110,369.53 / 110,369.53 | -0.002 / +0.002 / +0.003 / +0.0000% | reproduced |
| S03 | 19.05 / 19.054 | -27.51 / -27.513 | 0.97 / 0.966 | 96,426.59 / 96,426.66 | +0.004 / -0.003 / -0.004 / +0.0001% | reproduced |
| S04 | 18.38 / 18.377 | -29.97 / -29.970 | 1.02 / 1.022 | 89,539.17 / 89,539.17 | -0.003 / -0.000 / +0.002 / +0.0000% | reproduced |
| S05 | 16.58 / 16.578 | -27.15 / -27.151 | 0.89 / 0.888 | 73,381.88 / 73,381.87 | -0.002 / -0.001 / -0.002 / -0.0000% | reproduced |
| S06 | 18.64 / 18.645 | -28.86 / -28.864 | 0.97 / 0.969 | 92,210.02 / 92,209.99 | +0.005 / -0.004 / -0.001 / -0.0000% | reproduced |
| S07 | 16.57 / 16.575 | -32.59 / -32.590 | 0.93 / 0.925 | 73,358.37 / 73,358.37 | +0.005 / -0.000 / -0.005 / +0.0000% | reproduced |
| S08 | 17.25 / 17.253 | -43.79 / -43.789 | 0.81 / 0.807 | 79,102.86 / 79,102.84 | +0.003 / +0.001 / -0.003 / -0.0000% | reproduced |
| S10 | 17.35 / 17.350 | -35.15 / -35.155 | 0.90 / 0.904 | 79,954.39 / 79,954.39 | -0.000 / -0.005 / +0.004 / +0.0000% | reproduced |
| S11 | 17.31 / 17.306 | -30.96 / -30.956 | 0.94 / 0.936 | 79,569.05 / 79,569.04 | -0.004 / +0.004 / -0.004 / -0.0000% | reproduced |
| EqualWeight | 14.50 / 14.503 | -35.88 / -35.878 | 0.88 / 0.884 | 58,107.84 / 58,107.84 | +0.003 / +0.002 / +0.004 / -0.0000% | reproduced |
| SPY | 14.55 / 14.550 | -33.72 / -33.717 | 0.89 / 0.889 | 58,420.54 / 58,420.57 | -0.000 / +0.003 / -0.001 / +0.0000% | reproduced |
| QQQ | 19.56 / 19.559 | -35.12 / -35.119 | 0.96 / 0.963 | 101,880.20 / 101,880.24 | -0.001 / +0.001 / +0.003 / +0.0000% | reproduced |

The frozen "inconclusive for data" rule does not apply: mean eligible names is 21.7485 against 21.75, and no cohort name lacks fundamentals or prices. It could only replace "not reproduced" anyway.

## 2026

Y26N is January to November (comparable with the reported figures). Y26R resets the capital and runs to 2026-12-09. Y26C is the 2026 segment of the continuous run from 2013. All returns are total returns of the period, not annualised.

| Strategy | Y26N reported % | Y26N reproduced % | Y26R % | Y26C % | Y26R MDD % | Y26C MDD % |
|---|---|---|---|---|---|---|
| S01 | -6.02 | -6.02 | -5.09 | -3.66 | -19.43 | -19.43 |
| S02 | -3.77 | -3.77 | -1.37 | 0.12 | -19.43 | -19.43 |
| S03 | -2.24 | -2.24 | -0.02 | 0.38 | -19.43 | -19.43 |
| S04 | 0.45 | 0.45 | 1.78 | 3.00 | -15.06 | -13.86 |
| S05 | 9.79 | 9.79 | 12.97 | 13.47 | -15.46 | -15.46 |
| S06 | 0.41 | 0.41 | 2.34 | 3.42 | -19.43 | -19.43 |
| S07 | 7.07 | 7.07 | 8.26 | 9.18 | -13.79 | -13.79 |
| S08 | 3.18 | 3.18 | 2.20 | 2.36 | -18.72 | -18.72 |
| S10 | 0.34 | 0.34 | 1.62 | 6.24 | -15.31 | -17.66 |
| S11 | -4.90 | -4.90 | -2.86 | 1.91 | -18.87 | -15.38 |
| EqualWeight | -0.02 | -0.02 | 0.00 | 0.81 | -11.06 | -11.06 |
| SPY | 8.01 | 8.01 | 6.81 | 7.11 | -11.46 | -11.46 |
| QQQ | 7.60 | 7.60 | 6.87 | 6.77 | -19.90 | -19.90 |

## Continuous run 2013 to END

| Strategy | CAGR % | Total return % | MDD % | Sharpe | Final capital USD | Annual turnover | Forced exits |
|---|---|---|---|---|---|---|---|
| S01 | 18.66 | 985.10 | -31.73 | 0.958 | 108,510.36 | 2.11 | 0 |
| S02 | 18.82 | 1005.02 | -30.21 | 0.965 | 110,502.29 | 2.19 | 0 |
| S03 | 17.69 | 867.91 | -27.51 | 0.900 | 96,791.09 | 3.33 | 0 |
| S04 | 17.29 | 822.26 | -29.97 | 0.963 | 92,226.20 | 1.94 | 0 |
| S05 | 16.43 | 732.63 | -27.15 | 0.874 | 83,263.37 | 3.12 | 0 |
| S06 | 17.57 | 853.61 | -28.86 | 0.908 | 95,361.06 | 3.24 | 0 |
| S07 | 16.11 | 700.92 | -32.59 | 0.902 | 80,091.73 | 0.91 | 0 |
| S08 | 16.20 | 709.68 | -43.79 | 0.766 | 80,967.69 | 1.91 | 3 |
| S10 | 16.60 | 749.42 | -35.15 | 0.870 | 84,941.66 | 1.20 | 0 |
| S11 | 16.21 | 710.92 | -30.96 | 0.879 | 81,092.38 | 2.32 | 4 |
| EqualWeight | 13.53 | 485.76 | -35.88 | 0.842 | 58,575.75 | 0.58 | 6 |
| SPY | 14.07 | 525.75 | -33.72 | 0.868 | 62,574.81 | 0.07 | 0 |
| QQQ | 18.68 | 987.80 | -35.12 | 0.920 | 108,780.43 | 0.07 | 0 |

## Subperiods restarted at USD 10,000

| Strategy | 2013-2016 CAGR / MDD / Sharpe | 2017-2020 CAGR / MDD / Sharpe | 2021-2025 CAGR / MDD / Sharpe |
|---|---|---|---|
| S01 | 14.91 / -12.16 / 0.88 | 24.67 / -27.51 / 1.22 | 21.97 / -31.73 / 1.05 |
| S02 | 14.99 / -10.34 / 0.89 | 20.37 / -30.21 / 1.05 | 24.61 / -29.49 / 1.14 |
| S03 | 18.04 / -16.14 / 1.00 | 22.14 / -27.51 / 1.04 | 17.62 / -27.18 / 0.89 |
| S04 | 14.87 / -11.29 / 0.94 | 22.04 / -30.15 / 1.10 | 18.37 / -27.11 / 1.02 |
| S05 | 13.38 / -13.30 / 0.78 | 17.26 / -24.93 / 0.89 | 18.89 / -27.15 / 0.98 |
| S06 | 18.88 / -12.73 / 1.03 | 22.38 / -25.97 / 1.14 | 15.60 / -28.86 / 0.80 |
| S07 | 9.86 / -16.08 / 0.72 | 21.63 / -32.59 / 0.97 | 18.55 / -18.15 / 1.07 |
| S08 | 14.78 / -24.27 / 0.76 | 22.26 / -43.79 / 0.89 | 14.78 / -36.11 / 0.74 |
| S10 | 15.27 / -17.88 / 0.83 | 19.32 / -35.15 / 0.92 | 16.96 / -30.51 / 0.93 |
| S11 | 12.76 / -12.94 / 0.81 | 24.00 / -29.54 / 1.17 | 17.39 / -30.97 / 0.90 |
| EqualWeight | 14.09 / -11.36 / 0.97 | 18.18 / -35.88 / 0.93 | 12.02 / -21.28 / 0.80 |
| SPY | 13.50 / -13.02 / 1.05 | 15.67 / -33.72 / 0.83 | 14.66 / -24.50 / 0.89 |
| QQQ | 16.63 / -16.10 / 1.09 | 28.32 / -28.56 / 1.19 | 15.42 / -35.12 / 0.75 |

Reported subperiod and annual-table rows are all within tolerance or within rounding (tables `v8-subperiods`, `v6-subperiods`, `v8-annual` in the aggregate).

## Costs and rebalancing calendar (2013-2025, CAGR %)

Reproduced values; they match the reported cost tables.

| Strategy | 0% | 0.10% | 0.25% | 0.50% |
|---|---|---|---|---|
| S05 | 16.94 | 16.58 | 16.03 | 15.13 |
| E2 6M | 18.47 | 18.23 | 17.87 | 17.27 |
| S04 | 18.61 | 18.38 | 18.03 | 17.45 |
| S11 | 17.58 | 17.31 | 16.89 | 16.21 |
| S01 | 20.75 | 20.49 | 20.09 | 19.43 |
| S02 | 20.57 | 20.30 | 19.89 | 19.22 |
| CFOBlend/PO1/N5/6M | 20.49 | 20.23 | 19.83 | 19.16 |
| S03 | 19.45 | 19.05 | 18.46 | 17.47 |
| S06 | 19.03 | 18.64 | 18.07 | 17.11 |
| S10 | 17.49 | 17.35 | 17.14 | 16.78 |

| Six-month rule | months 1/7 | months 2/8 | months 3/9 | months 4/10 | months 5/11 | months 6/12 |
|---|---|---|---|---|---|---|
| CFOGrowth PO5 | 20.49 | 17.95 | 15.02 | 13.80 | 16.91 | 18.21 |
| CFOBlend PO5 | 20.30 | 17.06 | 15.13 | 12.06 | 17.45 | 16.54 |
| CFOBlend PO1 | 20.23 | 17.44 | 16.48 | 13.02 | 14.34 | 14.37 |

The reported January/July figures of S01 and S02 are each the best of the six calendar phases (mean over phases: CFOGrowth 17.06%, CFOBlend 16.42%), which supports finding F02.

## Structural checkpoints

| Item | Reported | Reproduced | Result |
|---|---|---|---|
| monthly_signals | 167 | 167 | pass |
| eligible_min | 15 | 15 | pass |
| eligible_max | 27 | 27 | pass |
| eligible_mean | 21.75 | 21.75 | pass |
| yahoo_sessions | 4505 | 4505 | pass |
| yahoo_sessions_dg | 4286 | 4286 | pass |
| quarterly_evaluations | 56 | 56 | pass |
| quarterly_evaluations_2013_2025 | 52 | 52 | pass |
| eligible_mean_quarterly | 21.7 | 21.7 | pass |
| ff5_count Cnsmr | 11 | 11 | pass |
| ff5_count Other | 8 | 8 | pass |
| ff5_count Manuf | 6 | 6 | pass |
| ff5_count HiTec | 6 | 6 | pass |
| ff5_count Hlth | 3 | 3 | pass |
| ff12_count BusEq | 6 | 6 | pass |
| ff12_count NoDur | 6 | 6 | pass |
| ff12_count Shops | 5 | 5 | pass |
| ff12_count Other | 4 | 4 | pass |
| ff12_count Money | 4 | 4 | pass |
| ff12_count Utils | 3 | 3 | pass |
| ff12_count Hlth | 3 | 3 | pass |
| ff12_count Manuf | 2 | 2 | pass |
| ff12_count Enrgy | 1 | 1 | pass |

First execution date 2013-01-02, target holdings:

| Strategy | Names |
|---|---|
| S01 | CRM, FAST, MA, MKC, SYK |
| S02 | CRM, HAS, MA, MKC, PNR |
| S03 | CRM, FAST, MA, MKC, SYK |
| S04 | A, CRM, EBAY, FAST, HAS, MA, MKC, PM, PNR, SYK |
| S05 | CRM, FAST, HAS, MA, MKC |
| S06 | CRM, FAST, HAS, MA, MKC |
| S07 | A, FAST, MA, PM, SYK |
| S08 | CRM, MA, OKE, PEG, PNR |
| S10 | CRM, EBAY, MA, PM, PNR |
| S11 | CRM, FAST, MA, MKC, SYK |
| EqualWeight | A, AON, BBWI, CRM, EBAY, FAST, FSLR, HAS, JBL, MA, MKC, NRG, OKE, PEG, PM, PNR, SYK, TSN |
| SPY | SPY |
| QQQ | QQQ |

The dossier gives no list of first-signal holdings to compare with, so these are recorded, not judged.

## Divergences and their causes

No strategy is outside tolerance, so there is no divergence to attribute and no share to measure. In
CAGR, drawdown and Sharpe the remaining differences are at most 0.005, and final capital differs by at
most USD 0.07: consistent with the rounding of the reported figures, not isolated further. One group is
slightly larger than rounding and stays unexplained: the v7-table annual turnover, which has no
tolerance (largest difference 0.007, S01 2.187 against 2.18). By category:

| Category | What this phase shows |
|---|---|
| Data and coverage | Reconstructed Yahoo and SEC data reproduce the reported figures; session counts, eligibility counts and sector counts match |
| Factor formulas | No divergence; changing tag priority (V4) or the CFO chain (V10) would break the match for some strategies |
| Availability timing | Not measured here (same-day filing is kept); measured in Phase 7 (A2, A3) |
| Company selection | Not measured: the cohort is given by the dossier; the cohort bias (F01) is Phases 5 and 7 |
| Rebalancing and eligibility | Eligible counts match exactly; V5 and V6 have small effects |
| Costs | The four reported fee levels are reproduced |
| Corporate actions and delisting | All 34 names have prices to END; no series ends inside the cohort; only membership exits occur |

No parity bug fix was needed and the legacy engine was not changed.

## Interpretation variants V1-V10

The protocol asks for variants on strategies outside tolerance, of which there are none. They were
still run for every strategy, one at a time on 2013-2025, to quantify findings F12, F18 and F23 and to
show which interpretations the match can tell apart. None is adopted. Cells are the change in CAGR
(pp) / final capital (USD) against the legacy rule; `=` means no change and `n/a` not applicable.

| Strategy | V1 | V2 | V3 | V4 | V5 | V6 | V7 | V8 | V9 | V10 |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | = | = | = | = | = | = | -0.009 / +0 | = | n/a | = |
| S02 | = | = | = | = | = | = | -0.009 / +0 | = | n/a | = |
| S03 | = | = | = | = | = | = | -0.009 / +0 | = | n/a | = |
| S04 | = | = | = | -0.124 / -1,207 | = | = | -0.008 / +0 | = | n/a | +0.017 / +166 |
| S05 | = | = | = | +0.110 / +903 | = | = | -0.008 / +0 | = | n/a | = |
| S06 | = | = | = | = | = | = | -0.009 / +0 | = | n/a | = |
| S07 | = | = | = | = | = | = | -0.008 / +0 | = | = | +0.081 / +662 |
| S08 | = | = | = | = | = | -0.031 / -275 | -0.008 / +0 | = | = | +0.220 / +1,953 |
| S10 | = | = | = | -0.561 / -4,827 | = | = | -0.008 / +0 | = | n/a | = |
| S11 | = | = | = | = | = | +0.008 / +74 | -0.008 / +0 | = | n/a | = |
| EqualWeight | = | = | = | = | -0.010 / -65 | +0.020 / +129 | -0.007 / +0 | = | n/a | -0.040 / -260 |
| SPY | n/a | n/a | n/a | n/a | n/a | n/a | -0.007 / +0 | n/a | n/a | n/a |
| QQQ | n/a | n/a | n/a | n/a | n/a | n/a | -0.009 / +0 | n/a | n/a | n/a |

V1 ordinal ties, V2 volatility window, V3 annual duration plus one day, V4 per-tag latest then
priority, V5 execution-day membership filter off, V6 forced exit on the last member day, V7 CAGR
anchored the day before the first execution, V8 M12 on the stock's own sessions, V9 v6 against v7
eligibility (S07, S08), V10 eight-quarter CFO chain.

- V1, V2, V3, V8 and V9 change nothing, so these data cannot tell those readings apart. F12 (the S08
  eligibility profile) and F23 (duration convention) have no effect on this cohort.
- V4 moves S10 by -0.56 pp, S04 by -0.12 pp and S05 by +0.11 pp, above the CAGR tolerance: the reported
  figures are consistent with "latest filing across tags", the rule in the code.
- V10 moves S08 by +0.22 pp and S07 by +0.08 pp: the figures are consistent with the nine-quarter chain.

F18 count: periods where a later filing under a lower-priority tag overrides a different earlier value:
net income 59 of 4196, revenue 46 of 3806, cash 336 of 2489.

## Data coverage by name

- Prices: all 34 names plus SPY and QQQ have usable adjusted closes with no missing session inside
  their coverage. DG starts at its 2009 listing (4,286 sessions against 4,505).
- Fundamentals: all 34 names have SEC facts. Two source facts dated after their own filing date are
  quarantined (McCormick cash, NRG shares outstanding; filer context typos). Neither changes any legacy
  feature on the 168 monthly signals to END (checked by re-adding the McCormick one; the NRG tag is
  not read by the legacy engine).
- Eligibility: **GL, BEN, GE and WU are never eligible** (no usable ROIC inputs), so the cohort behaves
  as at most 30 names. These gaps follow from the XBRL tags the rules read; the matching eligible
  counts indicate the original had them too.

Names with at least one excluded monthly signal (January 2013 to November 2026, 167 signals):

| Name | First CFO growth | First ROIC | Signals excluded, by reason |
|---|---|---|---|
| DLTR | 2013-01-02 | 2013-01-02 | missing_CFOGrowth 18, missing_CashQuality 20, missing_RevenueGrowth 75 |
| EXPE | 2020-03-02 | 2013-01-02 | missing_CFOGrowth 86, missing_CashQuality 50, missing_RevenueGrowth 12 |
| GL | 2013-01-02 | never | missing_CFOGrowth 35, missing_CashQuality 28, missing_Profitability 16, missing_ROIC 167, missing_RevenueGrowth 16 |
| YUM | 2020-03-02 | 2013-01-02 | missing_CFOGrowth 86, missing_CashQuality 36, missing_ROIC 6, missing_RevenueGrowth 36 |
| ZBH | 2013-01-02 | 2013-01-02 | missing_CFOGrowth 109, missing_CashQuality 84, missing_RevenueGrowth 74 |
| WY | 2013-01-02 | 2014-03-03 | missing_CFOGrowth 3, missing_ROIC 14 |
| JBL | 2013-01-02 | 2013-01-02 | not_member_at_signal 109 |
| BBWI | 2013-01-02 | 2013-01-02 | not_member_at_signal 25 |
| APH | 2018-11-01 | 2013-01-02 | missing_CFOGrowth 70, missing_CashQuality 62, missing_RevenueGrowth 74 |
| FSLR | 2013-01-02 | 2013-01-02 | not_member_at_signal 69 |
| HAS | 2013-01-02 | 2013-01-02 | missing_CFOGrowth 47 |
| CRM | 2013-01-02 | 2013-01-02 | missing_RevenueGrowth 12 |
| MMM | 2018-11-01 | 2013-01-02 | missing_CFOGrowth 70, missing_CashQuality 62, missing_ROIC 38 |
| DG | 2019-01-02 | 2013-01-02 | missing_CFOGrowth 72, missing_CashQuality 63, missing_RevenueGrowth 75 |
| BEN | 2013-01-02 | never | missing_ROIC 167 |
| NBR | 2013-04-01 | 2013-01-02 | missing_CFOGrowth 3, not_member_at_signal 140 |
| PNR | 2013-01-02 | 2013-01-02 | missing_CFOGrowth 2 |
| EBAY | 2013-01-02 | 2013-01-02 | missing_CFOGrowth 14 |
| GE | 2013-01-02 | never | missing_CashQuality 148, missing_Profitability 148, missing_ROIC 167, missing_RevenueGrowth 148 |
| WU | 2013-01-02 | never | missing_ROIC 108, not_member_at_signal 59 |
| VIAV | 2013-06-03 | 2013-01-02 | missing_CFOGrowth 5, not_member_at_signal 155 |
| CAG | 2013-01-02 | 2013-01-02 | missing_ROIC 3, missing_RevenueGrowth 43, not_member_at_signal 5 |
| GIS | 2013-01-02 | 2013-01-02 | missing_CFOGrowth 28, missing_CashQuality 24, missing_RevenueGrowth 78 |

## Not computed here

| Rows | Reason |
|---|---|
| PO2, PO3, PO4 configurations | Implemented in Phase 10 (F13) |
| QARP tables and S09 | Not in this aggregate; see the S09 section below (`s09.json`) |
| E1, E34, E4 blends, dynamic and static weighting and other labels outside S01-S11 | Not part of the audited strategies; not implemented |
| QARP structural items | See the S09 section below |

The 23 structural items of the 34-name cohort appear above; the aggregate lists them as not computed
because they are produced by the diagnostics.

## Reproduce

From a clean tree, with the local `core34-v2` snapshot:

```sh
python -m backtesting.run --dataset core34-v2 --periods protocol --out data/runs/legacy-core34-v2
python -m validation.parity --run data/runs/legacy-core34-v2/run.json --out results/independent-audit/legacy/core34-v2.json
python -m validation.legacy_diagnostics --dataset core34-v2 --comparison results/independent-audit/legacy/core34-v2.json --all-variants --out results/independent-audit/legacy/core34-v2-diagnostics.json
```

## S09 (QARP4) and its controls on the 150-name sample (Phase 6)

Legacy rules only: no identity overrides, successor linking or cash flow fallback (protocol v3 changes only
the corrected engine). Cohort: 150 labels of the 2013-01-02 members by hash order, current SEC ticker table,
at least one `OperatingIncomeLoss` filed by 2013-01-01; prices are the `sp500-v1` rows with source `yahoo`.

| Item | Value |
|---|---|
| Run | `legacy-s09` (commit `3fc357f6d539cc63b3daaa9032efe342b8ab488c`, reproducible: yes) |
| `run.json` sha256 | `0cde9157d19b33c0ed6d96db02ccc473f1194568d6a44380be1b99aa3bf2b232` (local, `data/runs/legacy-s09/`) |
| Aggregate | `results/independent-audit/legacy/s09.json`, sha256 `1b2e0e7bd82ef71277347cb31e60c76424014fad3d95fe2ac281ca7595b6a9f6` |
| Datasets | `sp500-v1`, `sec-universe-v1` facts, `sec-index-v1` ticker table |

**Legacy verdict for S09: not reproduced.** CAGR differs by -1.014 pp, which is outside the 1 pp bound of
`partially_reproduced` by 0.014 pp; maximum drawdown matches to 0.004 pp and the excess against SPY and QQQ
keeps the reported sign (+0.64 and -4.36 pp against +1.65 and -3.35 pp). The data rule does not apply: the
mean number of eligible names is 45.84 against 45.4 (within 5%) and no cohort name lacks prices or
fundamentals. The protocol writes that rule for the 34-name cohort; applying it to this cohort and its
reported mean is an interpretation, fixed in the code before the run. The threshold was not moved and no
variant was searched to cross it.

### 2013-2025: reported against reproduced

| Strategy | CAGR % | Max drawdown % | Sharpe | Final capital USD | Delta CAGR / MDD / Sharpe / NAV |
|---|---|---|---|---|---|
| S09 (QARP4) | 16.21 / 15.20 | -35.11 / -35.11 | 0.90 / 0.85 | 70,434 / 62,848 | -1.01 / -0.00 / -0.05 / -10.8% |
| QARP1 | 13.15 / 12.72 | -44.11 / -42.55 | 0.74 / 0.71 | 49,768 / 47,364 | -0.43 / +1.56 / -0.03 / -4.8% |
| QARP2 | 10.54 / 9.72 | -50.39 / -52.68 | 0.61 / 0.57 | 36,748 / 33,372 | -0.82 / -2.29 / -0.04 / -9.2% |
| QARP3 | 13.63 / 13.12 | -44.11 / -45.46 | 0.75 / 0.72 | 52,632 / 49,634 | -0.51 / -1.35 / -0.03 / -5.7% |
| ROIC | 12.26 / 11.64 | -39.17 / -39.87 | 0.73 / 0.70 | 44,957 / 41,813 | -0.62 / -0.70 / -0.03 / -7.0% |
| EqualWeight (all eligible) | 13.93 / 13.54 | -39.36 / -39.58 | 0.87 / 0.84 | 54,451 / 52,053 | -0.39 / -0.22 / -0.03 / -4.4% |
| SPY | 14.56 / 14.56 | -33.70 / -33.70 | 0.89 / 0.89 | 58,469 / 58,469 | -0.00 / +0.00 / -0.00 / +0.0% |
| QQQ | 19.56 / 19.56 | -35.12 / -35.12 | 0.96 / 0.96 | 101,888 / 101,888 | -0.00 / -0.00 / +0.00 / +0.0% |

### Subperiods (CAGR %; 2026 is the return of January to November)

| Strategy | 2013-2016 | 2017-2020 | 2021-2025 | 2026 |
|---|---|---|---|---|
| S09 | 17.29 / 15.88 | 11.62 / 9.59 | 19.33 / 19.66 | 10.36 / 10.36 |
| QARP1 | 19.28 / 16.83 | 6.03 / 6.06 | 14.68 / 15.41 | 20.89 / 20.89 |
| QARP2 | 18.47 / 15.99 | 2.51 / 1.34 | 11.52 / 12.26 | 24.72 / 24.72 |
| QARP3 | 20.71 / 18.60 | 6.14 / 5.39 | 14.84 / 15.68 | 23.76 / 20.91 |
| ROIC | 18.03 / 16.40 | 4.95 / 4.51 | 14.10 / 14.12 | 12.58 / 12.58 |
| EqualWeight | 17.36 / 17.10 | 13.29 / 12.85 | 12.06 / 11.60 | 11.20 / 12.41 |
| SPY | 13.51 / 13.51 | 15.68 / 15.68 | 14.67 / 14.67 | 8.01 / 8.01 |
| QQQ | 16.63 / 16.63 | 28.32 / 28.32 | 15.41 / 15.41 | 7.60 / 7.60 |

### Sensitivity (2013-2025 CAGR %)

| Model | N10 quarterly | N10 semiannual 1/7 | N20 quarterly | N20 semiannual 1/7 |
|---|---|---|---|---|
| ROIC | 12.26 / 11.64 | 11.98 / 11.60 | 13.49 / 13.82 | 13.53 / 13.58 |
| QARP1 | 13.15 / 12.72 | 12.02 / 10.79 | 15.88 / 14.72 | 15.88 / 14.48 |
| QARP2 | 10.54 / 9.72 | 10.78 / 9.16 | 14.11 / 13.62 | 14.70 / 13.92 |
| QARP3 | 13.63 / 13.12 | 12.68 / 11.80 | 14.77 / 14.34 | 14.36 / 14.10 |
| QARP4 | 16.21 / 15.20 | 14.50 / 13.27 | 14.69 / 14.86 | 14.19 / 14.13 |

### Structural checkpoints

| Item | Reported | Reproduced |
|---|---|---|
| `members_2013` | 500 | 500 |
| `sample_selected` | 150 | 150 |
| `sample_mapped` | 110 | 110 |
| `sample_ebit_history` | 76 | 79 |
| `roic_eligible_min` | 53 | 54 |
| `roic_eligible_max` | 68 | 68 |
| `qarp_eligible_min` | 39 | 40 |
| `qarp_eligible_max` | 50 | 50 |
| `qarp_eligible_mean` | 45.4 | 45.84 |
| `qarp_monthly_signals` | 167 | 167 |

### What the differences show

- 30 QARP and structural rows are within tolerance, 64 diverge.
- SPY and QQQ match in every window, so the benchmark data and the accounting agree. In 2026 the returns of
  S09, QARP1, QARP2 and ROIC also match; QARP3 and EqualWeight do not.
- Most of the S09 gap is in 2013-2020. The sample has 79 names with operating income by 2013 against 76
  reported, so today's company facts or ticker table pass three more names (the dossier lists neither). Data
  vintage and cohort composition are the likely causes; this was not established.
- Diagnostic V5 (execution-day membership filter off, not adopted): CAGR 15.17%, drawdown -35.11%. It does not
  change the verdict.
- Phase 7 diagnostic (not adopted, [ATTRIBUTION.md](ATTRIBUTION.md)): reading the cohort filter as annual
  10-K operating income gives the 76 names and all the reported 2026 returns, and 0.42 of the 1.01 points of
  the S09 gap; 0.59 points stay unexplained. The verdict is unchanged.
- The reported advantage of QARP4 over EqualWeight (+2.28 pp) is +1.66 pp here, and over ROIC +3.56 pp
  (reported +3.95). This is a survivor cohort with same-day filings; it is not evidence that the model works.

Reproduce, from a clean tree (it refuses to overwrite the committed aggregate and the run directory):

```sh
python -m validation.qarp_replication --out data/runs/legacy-s09-rerun --report data/runs/s09-rerun.json
```
