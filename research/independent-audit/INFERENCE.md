# Search-space inference, walk-forward, factor regressions (Phase 10, protocol v3, dataset v3)

**The data is reconstructed, no window is a holdout, and nothing here validates a strategy or is investment
advice.** Every corrected result had been seen before this phase; nothing was tuned. Final verdicts and
scores are Phase 11.

## Reading

- **The 144-configuration search does not survive its own correction.** Neither White's Reality Check nor
  Hansen's SPA rejects "no configuration beats the benchmark", on the original 34 names or on the whole index,
  against SPY or equal weight: every p-value is 0.31 or higher. This holds even on the 34 names, where the best
  configuration is S01 with 20.49% against SPY's 14.55%.
- **No strategy passes the multiple-testing test.** On U_PIT (the frozen family S01-S11) the smallest raw
  p-value is 0.08 (S02); the smallest Holm-adjusted value is 0.88. On the 34 names the smallest raw values are
  0.03 (S02, S01) and the smallest Holm value is about 0.35. No strategy can therefore be "supported" under the
  protocol.
- **Deflated Sharpe.** Against its own equal weight (active return) no strategy exceeds 0.52 on the 34 names
  or 0.45 on U_PIT, far from 0.95. The high values of the total-return Sharpe on the 34 names (0.99 or more)
  measure mostly market exposure, not selection skill.
- **Factor regressions.** No strategy has a positive FF5 plus momentum alpha with t above 2, in any context.
  On U_PIT S10 (-12.9% a year, t -3.7) and S05 (-7.2%, t -2.3) are negative beyond that bound. On the 34 names
  every alpha is positive (0.2% to 5.0% a year, t 0.1 to 1.5); on the index only S02, S07 and S08 keep a
  positive one (1.3%, 0.1% and 8.6%, t at most 1.5).
- **Picking the best past configuration does not work on the 34 names**: chaining each January's best trailing
  three years gives 9.67% a year in 2016-2025, below **all** 144 fixed configurations (the in-sample winner
  made 21.21% over the same span, equal weight 14.66%). On U_PIT it gives 16.22% (equal weight 12.63%, SPY
  14.89%, median configuration 13.44%) against 21.34% for the in-sample winner, with a -45% drawdown; past and
  next-year ranks of the configurations are barely related (mean correlation 0.13).
- **Ranking power is not detectable.** On U_PIT the mean quarterly rank IC of every score is between -0.004
  and +0.014 (all |t| below 1). Annual non-overlapping cohorts give 0.00 to 0.07 (t at most 1.54). A few top
  quintile or top 5 spreads are positive, one with t 2.3 among many uncorrected tests.
- **PO2, PO3 and PO4 now exist** and all their dossier checkpoints are reproduced (F13).

## Run identity

| Item | Value |
|---|---|
| Command | `python -m validation.inference_run` |
| Run | `inference-v3`, commit `cc64a77f051e45a5e27ff71f569162ff2d3d6a0b`, 0 failed |
| `data/runs/inference-v3/run.json` sha256 | `1f35ad72e18abb262cc2e511ccc00d784514771b982d13b03d31d70d77c14438` |
| Parity run | `legacy-core34-v2-p10`, commit `bfd70d20911ccc43689befa1fb5ad33e6180145f`, run.json `23e2355d61464cb37d516ec2248c13b0e1a41dfa4d3b27daaf88fe9946264c5f` |
| Base series | `robustness-v3` (checksum verified); 12 grid cells equal them to 1e-9 |
| Factor data | French FF5 2x3 and momentum, to 2026-10; `academic_monthly_returns.parquet` `e83f05fa3ec62edac278dc13e4ecf1a69b46c334c89525ba174ecaf6dec164fd` |
| Runs | 288 grid backtests, 363 yearly folds, 66 centred bootstraps (5,000), 4 search-space tests (5,000) |

Aggregates in `results/independent-audit/inference/`:

| File | sha256 |
|---|---|
| `deflated_sharpe.json` | `f7165029816229980f82519e7226dad4461fe595723dbcc074a29a1f725ee074` |
| `grid.json` | `123b59543f2e8d3f231576e62fff603b0faab121ed87226224e7ed60388a1a7b` |
| `multiplicity.json` | `359e4ab1645350806880113d25cb092f36cc21099e81083e5afd7f46837379b0` |
| `parity_po.json` | `7348caba3f14385934abb4e0034ed676c699550cf4114ff1507f7ac509b38d58` |
| `ranking.json` | `3e27150a334b72c7cfe98c9974000025d371fcc86ed619f7062ba318127f9558` |
| `regressions.json` | `a27927081c3192abd5438f6b2e02e62262cb5332bad217a70c8b97359db63c27` |
| `search_space.json` | `26f6bfbdb91bc7db24405a2e084596807864618206f3975ba1bf38c1c8f91640` |
| `walk_forward.json` | `b4a6c84dedde94b797004a1e11bf7acd31fdb27d79500136773e92be8f65c16b` |

The runner was executed once before its commit, into a temporary directory, to check that it runs. The
committed run gives identical aggregates, and no rule or choice was changed between the two.

## Choices the protocol left open

They are listed in `validation/inference_run.py`. The ones that matter:

- Search-space statistic: mean daily log excess over 2013-2025; "equal weight" is the quarterly control.
- p-values are reported for both frozen block lengths (21 and 63), and "Holm p < 0.05" needs both, as the
  refutation rule does.
- Deflated Sharpe: trial variance from the 144 grid of the same engine and universe. S09 has no grid and uses
  the same one.
- Selection walk-forward: trailing three calendar years; the pick earns the next year; a change costs 0.10% of
  traded weight.
- Folds restart the capital each year (`validation/independent.py` was not reworked; its frozen
  curated-cohort protocol is a different design).

## 1. The 144 configurations

Four selectors x PO1-PO6 x (5 names monthly, quarterly, semiannual, annual; 10 and 15 names quarterly).

| Grid, 2013-2025 | Best CAGR | Median | Worst | Rank of S01 | Rank of S02 |
|---|---|---|---|---|---|
| legacy/U34 | `CFOGrowth/PO5/N5/6M` 20.49% | 15.09% | `CFOGrowth/PO3/N15/3M` 11.62% | 1 | 2 |
| corrected/U_PIT | `CFOBlend/PO5/N5/12M` 21.54% | 12.92% | `EqualFactors/PO5/N5/3M` 2.64% | 104 | 2 |

| Grid | Benchmark | Configurations ahead (of 144) | Reality Check p | SPA p (consistent) | SPA p lower / upper | Best studentised |
|---|---|---|---|---|---|---|
| legacy/U34 | SPY | 92 | 0.352 | 0.423 | 0.397 / 0.423 | `CFOGrowth/PO5/N5/6M` |
| legacy/U34 | equal weight | 92 | 0.313 | 0.452 | 0.395 / 0.454 | `CFOGrowth/PO5/N5/6M` |
| corrected/U_PIT | SPY | 48 | 0.542 | 0.624 | 0.487 / 0.628 | `CFOBlend/PO5/N5/12M` |
| corrected/U_PIT | equal weight | 71 | 0.382 | 0.474 | 0.406 / 0.475 | `CFOBlend/PO5/N5/12M` |

SPA is studentised and reported with Hansen's three recentrings. The tests cover this grid only, not the
other experiments of the dossier (ensembles, calendar phases, factor screens, QARP, momentum families), so
the real search is larger than what is corrected here.

## 2. Multiple testing on the frozen primary hypotheses

H_k: the net excess of strategy k over its matched equal weight is above zero, 2013-2025. Centred circular
block bootstrap, one-sided. **The U_PIT family is the frozen one**; the other two are secondary and are not
pooled with it. Excess is the annualised geometric relative return. S09 legacy is on U150.

| Strategy | Control | U_PIT excess %/yr | raw p (21 / 63) | Holm (21 / 63) | BH (21 / 63) | legacy U34: excess, p, Holm (21) | U_UNSEEN: excess, p, Holm (21) |
|---|---|---|---|---|---|---|---|
| S01 | EW-S | -1.46 | 0.621 / 0.630 | 1.000 / 1.000 | 0.925 / 0.941 | +5.30, 0.039, 0.390 | -1.95, 0.674, 1.000 |
| S02 | EW-S | +7.28 | 0.080 / 0.080 | 0.878 / 0.878 | 0.831 / 0.816 | +5.13, 0.032, 0.352 | +5.81, 0.123, 1.000 |
| S03 | EW-Q | -3.57 | 0.772 / 0.786 | 1.000 / 1.000 | 0.925 / 0.941 | +3.98, 0.063, 0.504 | -0.92, 0.573, 1.000 |
| S04 | EW-Q | +0.10 | 0.493 / 0.495 | 1.000 / 1.000 | 0.925 / 0.941 | +3.39, 0.042, 0.390 | -2.67, 0.784, 1.000 |
| S05 | EW-Q | -3.84 | 0.786 / 0.814 | 1.000 / 1.000 | 0.925 / 0.941 | +1.81, 0.249, 0.944 | -2.72, 0.708, 1.000 |
| S06 | EW-Q | +4.37 | 0.227 / 0.223 | 1.000 / 1.000 | 0.831 / 0.816 | +3.62, 0.090, 0.631 | -0.05, 0.513, 1.000 |
| S07 | EW-Q | +1.15 | 0.344 / 0.341 | 1.000 / 1.000 | 0.925 / 0.937 | +1.81, 0.220, 0.944 | -3.05, 0.806, 1.000 |
| S08 | EW-Q | +4.44 | 0.223 / 0.215 | 1.000 / 1.000 | 0.831 / 0.816 | +2.41, 0.238, 0.944 | -0.57, 0.548, 1.000 |
| S09 | S09-EW | -0.86 | 0.608 / 0.637 | 1.000 / 1.000 | 0.925 / 0.941 | +1.46, 0.263, 0.944 | -0.22, 0.527, 1.000 |
| S10 | EW-Q | -7.87 | 0.925 / 0.946 | 1.000 / 1.000 | 0.925 / 0.946 | +2.49, 0.189, 0.944 | -6.73, 0.914, 1.000 |
| S11 | EW-E4 | -4.39 | 0.850 / 0.856 | 1.000 / 1.000 | 0.925 / 0.941 | +2.58, 0.129, 0.771 | -4.31, 0.855, 1.000 |

Conditions of the protocol's "supported" status on U_PIT:

| Strategy | Holm < 0.05 | Random percentile | Positive subperiods | U_UNSEEN excess pp | "supported" met |
|---|---|---|---|---|---|
| S01 | no | 0.43 | 1 of 3 | -2.17 | no |
| S02 | no | 0.99 | 2 of 3 | +6.47 | no |
| S03 | no | 0.26 | 1 of 3 | -1.02 | no |
| S04 | no | 0.73 | 1 of 3 | -2.98 | no |
| S05 | no | 0.20 | 0 of 3 | -3.04 | no |
| S06 | no | 0.97 | 3 of 3 | -0.05 | no |
| S07 | no | 0.78 | 2 of 3 | -3.40 | no |
| S08 | no | 0.97 | 3 of 3 | -0.63 | no |
| S09 | no | 0.50 | 1 of 3 | -0.24 | no |
| S10 | no | 0.02 | 0 of 3 | -7.51 | no |
| S11 | no | 0.00 | 0 of 3 | -4.80 | no |

## 3. Deflated Sharpe ratio

Cells: annualised Sharpe: DSR with 144 / 200 trials. 144 is the documented grid; 200 is the protocol's
estimate with ensembles and phases. Both are lower bounds on what was tried. The expected best Sharpe of
skill-less trials (144) is 0.17 (legacy, total), 0.54 (legacy, active), 0.38 (U_PIT, total) and
0.53 (U_PIT, active). The total-return threshold is low on the 34 names because all
configurations share the same market and names, so their Sharpe ratios differ little.

| Strategy | legacy total | legacy active vs EW | U_PIT total | U_PIT active vs EW |
|---|---|---|---|---|
| S01 | 1.05: 1.00 / 1.00 | 0.56: 0.52 / 0.49 | 0.53: 0.71 / 0.69 | 0.03: 0.04 / 0.03 |
| S02 | 1.04: 1.00 / 1.00 | 0.53: 0.49 / 0.45 | 0.81: 0.94 / 0.93 | 0.49: 0.45 / 0.42 |
| S03 | 0.97: 1.00 / 1.00 | 0.43: 0.35 / 0.32 | 0.45: 0.61 / 0.59 | -0.09: 0.01 / 0.01 |
| S04 | 1.02: 1.00 / 1.00 | 0.47: 0.40 / 0.37 | 0.63: 0.82 / 0.80 | 0.10: 0.07 / 0.06 |
| S05 | 0.89: 1.00 / 0.99 | 0.22: 0.12 / 0.11 | 0.44: 0.59 / 0.56 | -0.08: 0.01 / 0.01 |
| S06 | 0.97: 1.00 / 1.00 | 0.38: 0.28 / 0.25 | 0.70: 0.87 / 0.86 | 0.32: 0.23 / 0.21 |
| S07 | 0.93: 1.00 / 1.00 | 0.23: 0.13 / 0.12 | 0.73: 0.90 / 0.89 | 0.16: 0.09 / 0.08 |
| S08 | 0.81: 0.99 / 0.99 | 0.29: 0.18 / 0.16 | 0.71: 0.88 / 0.87 | 0.34: 0.25 / 0.23 |
| S09 | 0.85: 0.99 / 0.99 | 0.23: 0.13 / 0.11 | 0.62: 0.81 / 0.79 | 0.00: 0.03 / 0.03 |
| S10 | 0.90: 1.00 / 1.00 | 0.27: 0.17 / 0.15 | 0.28: 0.37 / 0.35 | -0.26: 0.00 / 0.00 |
| S11 | 0.94: 1.00 / 1.00 | 0.35: 0.25 / 0.22 | 0.43: 0.57 / 0.55 | -0.18: 0.01 / 0.00 |

## 4. FF5 plus momentum, monthly, 2013-2025 (156 months)

Annualised alpha in percent (12 x monthly), Newey-West t with 6 lags. Strategy returns minus RF; "minus EW"
regresses the difference from the matched equal weight. `regressions.json` also has all months to 2026-10.

| Series | legacy U34 alpha (t) | legacy minus EW alpha (t) | U_PIT alpha (t) | U_PIT minus EW alpha (t) | U_UNSEEN alpha (t) |
|---|---|---|---|---|---|
| S01 | +5.00 (1.48) | +4.07 (1.38) | -4.39 (-0.95) | -3.35 (-0.74) | -1.85 (-0.38) |
| S02 | +4.78 (1.42) | +3.85 (1.32) | +1.32 (0.34) | +2.36 (0.61) | +1.15 (0.29) |
| S03 | +4.42 (1.53) | +3.61 (1.50) | -5.93 (-1.20) | -4.95 (-1.03) | -0.95 (-0.21) |
| S04 | +2.82 (1.17) | +2.02 (1.07) | -3.91 (-1.35) | -2.93 (-1.06) | -5.80 (-1.87) |
| S05 | +1.59 (0.52) | +0.79 (0.29) | -7.21 (-2.26) | -6.24 (-1.98) | -5.43 (-1.34) |
| S06 | +4.35 (1.44) | +3.55 (1.40) | -1.02 (-0.24) | -0.05 (-0.01) | -3.73 (-0.79) |
| S07 | +2.13 (0.75) | +1.33 (0.52) | +0.06 (0.02) | +1.03 (0.38) | -5.84 (-1.76) |
| S08 | +3.17 (1.05) | +2.37 (1.02) | +8.59 (1.51) | +9.56 (1.73) | -0.47 (-0.10) |
| S09 | +2.02 (0.92) | +2.14 (0.84) | -1.61 (-0.54) | -0.54 (-0.17) | -1.88 (-0.82) |
| S10 | +0.16 (0.06) | -0.64 (-0.28) | -12.90 (-3.67) | -11.93 (-3.47) | -11.16 (-3.40) |
| S11 | +1.67 (0.61) | +0.85 (0.39) | -7.15 (-1.81) | -6.10 (-1.55) | -4.90 (-1.31) |
| EW-Q | +0.80 (0.47) | - | -0.98 (-1.13) | - | -1.99 (-2.11) |
| SPY | -0.33 (-1.17) | - | -0.32 (-1.14) | - | -0.32 (-1.14) |
| QQQ | +2.72 (1.94) | - | +2.72 (1.94) | - | +2.72 (1.94) |

Loadings of the corrected U_PIT strategies:

| U_PIT | Mkt-RF | SMB | HML | RMW | CMA | Mom | R2 |
|---|---|---|---|---|---|---|---|
| S01 | +1.19 | +0.37 | -0.54 | +0.14 | +0.36 | +0.22 | 0.61 |
| S02 | +1.37 | -0.13 | +0.00 | -0.43 | -0.36 | +0.55 | 0.64 |
| S03 | +1.17 | +0.29 | -0.44 | +0.04 | +0.19 | +0.22 | 0.55 |
| S04 | +1.20 | +0.27 | -0.21 | +0.13 | -0.07 | +0.34 | 0.74 |
| S05 | +1.19 | +0.36 | -0.12 | +0.07 | -0.35 | +0.48 | 0.58 |
| S06 | +1.41 | +0.24 | -0.09 | -0.26 | -0.33 | +0.60 | 0.65 |
| S07 | +0.93 | +0.22 | -0.22 | +0.60 | +0.08 | -0.04 | 0.68 |
| S08 | +1.15 | +0.18 | -0.11 | -0.72 | +0.84 | -0.67 | 0.49 |
| S09 | +0.99 | +0.21 | +0.03 | +0.38 | +0.09 | -0.23 | 0.71 |
| S10 | +1.29 | +0.26 | -0.00 | +0.01 | -0.29 | +0.64 | 0.57 |
| S11 | +1.16 | +0.39 | -0.46 | +0.12 | +0.17 | +0.16 | 0.67 |

## 5. Walk-forward

### Selection: choose each January from the grid, 2016 to 2026

| Grid | Selection rule | Chained OOS CAGR 2016-2025 | 2016-END | Sharpe | Max drawdown | In-sample winner, same span | Median config | EW / SPY | Share of fixed configs it beats or equals | Mean next-year percentile of the pick | Mean rank correlation, past vs next year |
|---|---|---|---|---|---|---|---|---|---|---|---|
| legacy/U34 | best trailing CAGR | 9.67% | 8.74% | 0.58 | -29.7% | 21.21% | 15.52% | 14.66% / 14.88% | 0.00 | 0.31 | -0.11 |
| legacy/U34 | best trailing Sharpe | 10.15% | 9.14% | 0.60 | -35.9% | 21.21% | 15.52% | 14.66% / 14.88% | 0.00 | 0.30 | -0.12 |
| corrected/U_PIT | best trailing CAGR | 16.22% | 18.38% | 0.69 | -45.3% | 21.34% | 13.44% | 12.63% / 14.89% | 0.80 | 0.58 | +0.13 |
| corrected/U_PIT | best trailing Sharpe | 15.55% | 19.11% | 0.70 | -42.2% | 21.34% | 13.44% | 12.63% / 14.89% | 0.74 | 0.59 | +0.18 |

| Year | legacy pick (CAGR rule) | return (percentile) | U_PIT pick (CAGR rule) | return (percentile) |
|---|---|---|---|---|
| 2016 | `EqualFactors/PO6/N5/3M` | -2.4% (0.17) | `CFOGrowth/PO5/N5/3M` | +16.3% (0.98) |
| 2017 | `CFOGrowth/PO1/N5/1M` | +9.2% (0.01) | `CFOGrowth/PO4/N5/1M` | +39.5% (0.69) |
| 2018 | `CFOBlend/PO6/N5/1M` | +3.2% (0.79) | `CFOBlend/PO3/N5/1M` | -27.8% (0.15) |
| 2019 | `CFOBlend/PO6/N5/1M` | +34.6% (0.31) | `Profitability/PO3/N5/3M` | +38.3% (0.91) |
| 2020 | `EqualFactors/PO4/N5/12M` | +23.8% (0.74) | `Profitability/PO3/N5/3M` | +25.7% (0.30) |
| 2021 | `EqualFactors/PO4/N5/12M` | +17.4% (0.03) | `Profitability/PO6/N5/12M` | +26.1% (0.23) |
| 2022 | `CFOGrowth/PO5/N5/6M` | -23.8% (0.13) | `CFOGrowth/PO5/N5/12M` | -27.2% (0.44) |
| 2023 | `CFOGrowth/PO5/N5/3M` | +13.0% (0.33) | `CFOBlend/PO5/N5/1M` | +8.6% (0.49) |
| 2024 | `CFOGrowth/PO1/N5/1M` | +4.7% (0.02) | `CFOGrowth/PO3/N10/3M` | +48.5% (0.71) |
| 2025 | `Profitability/PO1/N5/3M` | +31.4% (0.52) | `CFOBlend/PO5/N5/6M` | +48.2% (0.88) |
| 2026 (partial) | `CFOBlend/PO5/N5/6M` | -1.3% (0.22) | `CFOBlend/PO2/N5/12M` | +43.1% (0.97) |

### Frozen rules, yearly folds 2016-2025 and 2026 to END

Each year restarts the capital. Excess over the matched equal weight in percentage points of that year.

| Strategy | legacy years above EW / SPY (of 10) | mean / median excess vs EW pp | 2026 partial | U_PIT years above EW / SPY (of 10) | mean / median excess vs EW pp | 2026 partial |
|---|---|---|---|---|---|---|
| S01 | 7 / 6 | +8.65 / +8.13 | -6.3 | 4 / 4 | -0.67 / -10.63 | -41.5 |
| S02 | 6 / 6 | +8.57 / +3.03 | -2.6 | 6 / 6 | +11.15 / +3.36 | +46.7 |
| S03 | 7 / 7 | +5.46 / +4.98 | -0.0 | 3 / 4 | -5.46 / -9.32 | -39.7 |
| S04 | 7 / 7 | +4.65 / +6.16 | +1.8 | 4 / 4 | +0.68 / -2.58 | -24.7 |
| S05 | 5 / 5 | +3.41 / +0.54 | +13.0 | 4 / 2 | -2.64 / -4.04 | -10.0 |
| S06 | 5 / 6 | +3.80 / -0.66 | +2.3 | 5 / 4 | +7.84 / +0.55 | -11.4 |
| S07 | 8 / 7 | +3.08 / +3.80 | +8.3 | 6 / 6 | +2.89 / +3.92 | -36.5 |
| S08 | 5 / 5 | +3.47 / +2.22 | +2.2 | 6 / 6 | +8.28 / +11.48 | -12.5 |
| S09 | 5 / 3 | +2.21 / +1.35 | -1.9 | 5 / 4 | -1.07 / +0.32 | -7.2 |
| S10 | 7 / 7 | +3.22 / +5.24 | +1.6 | 3 / 3 | -7.00 / -9.90 | -10.6 |
| S11 | 7 / 6 | +6.54 / +5.73 | -3.4 | 4 / 3 | -1.90 / -6.67 | -42.3 |

## 6. Ranking tests

Quarterly cohorts 2013-2025, forward total return from the first session of the quarter, no costs. The score
is the selector of the strategies (CashQuality with v6 eligibility, QARP4 for S09). t = mean/sd x sqrt(n),
without multiplicity correction.

| Context | Score | 3M IC, 52 cohorts (ICIR, t) | 12M IC, 13 January cohorts (ICIR, t) | 12M quintile returns %, best to worst | Universe % | Top quintile minus universe pp (t) | Top 5 minus universe pp (t) |
|---|---|---|---|---|---|---|---|
| legacy/U34 | CFOGrowth | +0.028 (0.13, 0.97) | +0.088 (0.32, 1.16) | 16.3 / 19.6 / 14.6 / 14.6 / 12.9 | 15.8 | +0.54 (0.18) | +3.54 (1.26) |
| legacy/U34 | CFOBlend | +0.027 (0.13, 0.95) | +0.067 (0.24, 0.88) | 18.3 / 13.1 / 12.9 / 18.4 / 15.7 | 15.8 | +2.53 (0.83) | +2.78 (1.10) |
| legacy/U34 | Profitability | +0.001 (0.00, 0.02) | -0.012 (-0.06, -0.23) | 15.5 / 11.5 / 15.9 / 14.9 / 21.2 | 15.8 | -0.23 (-0.12) | -0.09 (-0.05) |
| legacy/U34 | EqualFactors | +0.028 (0.11, 0.79) | +0.013 (0.04, 0.16) | 16.2 / 9.8 / 16.6 / 16.1 / 20.7 | 15.8 | +0.41 (0.11) | +1.58 (0.50) |
| legacy/U34 | Consensus | +0.031 (0.12, 0.85) | +0.047 (0.16, 0.59) | 19.8 / 14.1 / 9.4 / 17.2 / 19.3 | 15.8 | +4.03 (1.72) | +2.38 (1.01) |
| legacy/U34 | CashQuality | +0.004 (0.02, 0.13) | +0.012 (0.07, 0.25) | 20.7 / 14.9 / 7.7 / 15.8 / 18.9 | 15.8 | +4.97 (1.51) | +7.14 (2.60) |
| legacy/U150 | QARP4 | +0.023 (0.12, 0.86) | -0.017 (-0.08, -0.30) | 12.7 / 18.2 / 9.8 / 16.8 / 16.5 | 14.7 | -2.02 (-1.04) | -5.19 (-2.00) |
| corrected/U_PIT | CFOGrowth | -0.004 (-0.03, -0.23) | +0.030 (0.25, 0.90) | 15.9 / 13.2 / 14.6 / 12.1 / 13.1 | 13.8 | +2.16 (1.14) | +9.36 (1.49) |
| corrected/U_PIT | CFOBlend | -0.002 (-0.02, -0.13) | +0.048 (0.33, 1.18) | 18.1 / 12.0 / 13.7 / 12.6 / 12.4 | 13.8 | +4.33 (2.33) | +10.33 (1.53) |
| corrected/U_PIT | Profitability | +0.012 (0.11, 0.79) | +0.022 (0.17, 0.60) | 14.8 / 13.9 / 12.8 / 12.5 / 15.0 | 13.8 | +1.00 (0.55) | -0.39 (-0.12) |
| corrected/U_PIT | EqualFactors | +0.006 (0.04, 0.27) | +0.068 (0.39, 1.41) | 17.0 / 14.4 / 14.0 / 12.7 / 10.7 | 13.8 | +3.25 (1.48) | -0.30 (-0.06) |
| corrected/U_PIT | Consensus | +0.005 (0.04, 0.26) | +0.053 (0.32, 1.16) | 16.5 / 15.4 / 12.0 / 12.9 / 12.2 | 13.8 | +2.71 (1.40) | +5.21 (1.07) |
| corrected/U_PIT | CashQuality | -0.003 (-0.03, -0.22) | -0.003 (-0.05, -0.18) | 15.7 / 11.5 / 14.2 / 13.0 / 14.5 | 13.8 | +1.95 (1.21) | +3.48 (0.65) |
| corrected/U_PIT | QARP4 | +0.014 (0.12, 0.84) | +0.037 (0.43, 1.54) | 14.3 / 13.7 / 12.8 / 12.5 / 12.7 | 13.2 | +1.15 (1.03) | -1.04 (-0.36) |
| corrected/U_UNSEEN | CFOGrowth | -0.007 (-0.06, -0.41) | +0.034 (0.28, 1.00) | 13.3 / 12.3 / 15.0 / 10.9 / 10.7 | 12.5 | +0.85 (0.40) | +6.35 (1.25) |
| corrected/U_UNSEEN | CFOBlend | -0.000 (-0.00, -0.02) | +0.058 (0.37, 1.35) | 16.3 / 9.9 / 14.2 / 12.4 / 9.5 | 12.5 | +3.79 (1.79) | +9.07 (1.92) |
| corrected/U_UNSEEN | Profitability | +0.011 (0.10, 0.71) | +0.025 (0.17, 0.62) | 12.8 / 14.2 / 10.7 / 10.8 / 13.9 | 12.5 | +0.28 (0.15) | -1.93 (-0.45) |
| corrected/U_UNSEEN | EqualFactors | +0.006 (0.04, 0.30) | +0.071 (0.41, 1.47) | 15.0 / 13.8 / 13.3 / 10.7 / 9.6 | 12.5 | +2.50 (1.02) | -0.63 (-0.14) |
| corrected/U_UNSEEN | Consensus | +0.003 (0.02, 0.16) | +0.057 (0.35, 1.28) | 14.1 / 14.3 / 11.3 / 13.1 / 9.5 | 12.5 | +1.61 (0.70) | +5.35 (1.21) |
| corrected/U_UNSEEN | CashQuality | -0.006 (-0.06, -0.42) | -0.009 (-0.15, -0.54) | 13.1 / 11.0 / 13.8 / 11.5 / 12.9 | 12.5 | +0.59 (0.33) | +2.27 (0.69) |
| corrected/U_UNSEEN | QARP4 | +0.009 (0.07, 0.51) | +0.042 (0.50, 1.81) | 13.6 / 11.6 / 11.9 / 11.7 / 10.2 | 11.8 | +1.85 (1.56) | -0.11 (-0.03) |

Names are never dropped silently. At 12 months on U_PIT, 15,631 name-cohorts have an end price, 303 use a
settlement value, 17 the last price of a series that stops, and 4 have no entry price and are not scored
(`ranking.json`, `name_status`).

## 7. PO2-PO4 checkpoints

The legacy protocol run was repeated with the new allocations. The 1071 rows already compared are
unchanged. Of the 97 rows that were `not_computed` for want of an allocation, 95 are within
tolerance and 2 are reported without a tolerance (largest CAGR gap 0.005 pp). The rows are in
`parity_po.json`. This reproduces the dossier's grid figures on reconstructed data; it does not support them.

## Limits

- Reconstructed data, current-knowledge identity overrides and the corrected-rule approximations of the
  earlier phases carry over.
- SPA, Reality Check and bootstraps assume stationary returns. Normal approximations are used for the
  deflated Sharpe and regression p-values; Newey-West has no small-sample correction.
- 13 annual cohorts and 156 months give little power: "not significant" is not evidence of no effect.
- The walk-forward switching cost is approximated by the traded weight at the January close.
- The corrected results were known before these tests were written down.
