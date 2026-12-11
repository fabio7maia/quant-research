# Attribution ladder: legacy to corrected (Phase 7, protocol v3)

**The data is reconstructed, no window is a holdout, and none of this validates a strategy.** The ladder
explains why the corrected rules give different numbers from the legacy replication.

## Run identity

| Item | Value |
|---|---|
| Run | `attribution-v3` (commit `9fddd5d311d835fee34a348560fd91a02776311f`, reproducible: yes) |
| `run.json` sha256 | `911dd35f604c002d8e821929d6dd9586b17b8a28252f62af8fa3e87983510cd6` (local, `data/runs/attribution-v3/`) |
| Aggregate | `results/independent-audit/attribution/ladder-v3.json`, sha256 `1d3042384281c26c174d73a7a33443b91a3140d3155a7a73b5bb89ed860cde27` |
| Protocol v3 sha256 | `d7f550bac6415ad9c2fb4122f973e12c2bdec0f19e22fafb634206b66acb01b1` |
| Checks made by the run | A0 equals the committed legacy runs in 45 strategy-windows; the final signals equal `PITData` with the v3 panel on 336 signal-profile dates; the final NAV equals `backtesting.corrected` in 39 strategy-windows (S09 excluded from the last two) |

Reproduce from a clean tree (it refuses to overwrite the run directory and the aggregate):
`python -m validation.attribution --out data/runs/attribution-rerun --report data/runs/attribution-rerun.json`.

## The steps

| Step | Change | Category |
|---|---|---|
| A0 | legacy replication (S01-S08, S10, S11 on U34; S09 on its 79 names) | starting point |
| A1 | sp500-data adj_close instead of Yahoo | data/coverage (spin-off dates: corporate actions) |
| A2 | facts filed strictly before the signal date | availability timing |
| A3 | acceptance-date availability | availability timing |
| A4 | only information of the signal date; untradable orders stay in cash | rebalancing/eligibility |
| A5 | point-in-time SIC | sector/formula inputs |
| A6 | exact fee solve | costs |
| A7 | exits known the session before, settlements | corporate actions/delisting |
| A8 | U150, all 150 names, security master identity | company selection |
| A9 | U_PIT, every S&P 500 member at each date (not for S09) | company selection |
| A10 | v3 identity overrides and successor registrants | data/coverage |
| A11 | operating cash flow fallback tag | sector/formula inputs |

"Legacy" is A0 and "corrected" is A11. A change is split three ways: cumulative in the order above (the
shares below; they add up to the total), one step at a time from A0 (what is left over is the interaction)
and cumulative in reverse order. Choices the protocol leaves open were fixed in the code before the first
run: until A1 the 34 cohort names keep Yahoo prices even inside U150 or U_PIT (the others have none);
names outside the cohort use their current SIC until A5; the spin-off part of A1 is A0 with the Yahoo
returns of the 12 spin-off dates replaced.

## 2013-2025

CAGR % / max drawdown % / Sharpe. The change and its categories are CAGR points, with the share of the
change in brackets (omitted when the change is under 1 point).

| Strategy | Legacy | Corrected | Change | Data | Timing | Elig. | Sector/formula | Costs | Corp. actions | Selection |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 20.49 / -31.73 / 1.05 | 11.10 / -51.92 / 0.53 | -9.39 | +0.22 (-2%) | -0.41 (4%) | 0 | +1.09 (-12%) | 0 | +0.12 (-1%) | -10.40 (111%) |
| S02 | 20.30 / -30.21 / 1.04 | 21.54 / -44.18 / 0.83 | +1.24 | +1.92 (154%) | +0.28 (22%) | 0 | +3.18 (256%) | 0 | +0.12 (10%) | -4.26 (-342%) |
| S03 | 19.05 / -27.51 / 0.97 | 8.92 / -56.23 / 0.45 | -10.14 | -0.12 (1%) | +0.14 (-1%) | 0 | -1.53 (15%) | 0 | +0.12 (-1%) | -8.74 (86%) |
| S04 | 18.38 / -29.97 / 1.02 | 13.05 / -40.65 / 0.63 | -5.33 | +0.29 (-5%) | -0.14 (3%) | 0 | +0.09 (-2%) | 0 | -0.16 (3%) | -5.41 (101%) |
| S05 | 16.58 / -27.15 / 0.89 | 8.45 / -53.26 / 0.43 | -8.13 | +0.15 (-2%) | -0.25 (3%) | 0 | -3.17 (39%) | 0 | +0.08 (-1%) | -4.93 (61%) |
| S06 | 18.64 / -28.86 / 0.97 | 17.84 / -48.34 / 0.70 | -0.81 | +0.35 | +0.52 | 0 | +0.16 | 0 | +0.09 | -1.92 |
| S07 | 16.57 / -32.59 / 0.93 | 14.24 / -34.82 / 0.73 | -2.33 | +0.70 (-30%) | +0.07 (-3%) | 0 | +2.26 (-97%) | 0 | -0.02 (1%) | -5.35 (229%) |
| S08 | 17.25 / -43.79 / 0.81 | 17.95 / -51.58 / 0.71 | +0.69 | +5.15 | +0.60 | 0 | -2.79 | 0 | +0.17 | -2.43 |
| S10 | 17.35 / -35.15 / 0.90 | 4.07 / -50.51 / 0.28 | -13.28 | -0.26 (2%) | -0.82 (6%) | 0 | -5.81 (44%) | 0 | -0.99 (7%) | -5.40 (41%) |
| S11 | 17.31 / -30.96 / 0.94 | 7.71 / -50.25 / 0.42 | -9.59 | +0.05 (-1%) | -0.15 (2%) | 0 | -1.04 (11%) | 0 | +0.12 (-1%) | -8.56 (89%) |
| EqualWeight | 14.50 / -35.88 / 0.88 | 12.91 / -36.90 / 0.79 | -1.60 | -0.05 (3%) | +0.06 (-4%) | -0.01 (1%) | -0.16 (10%) | 0 | +0.02 (-1%) | -1.45 (91%) |
| SPY | 14.55 / -33.72 / 0.89 | 14.56 / -33.70 / 0.89 | +0.01 | +0.01 | 0 | 0 | 0 | 0 | 0 | 0 |
| QQQ | 19.56 / -35.12 / 0.96 | 19.56 / -35.12 / 0.96 | +0.00 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| S09 | 15.20 / -35.11 / 0.85 | 15.57 / -32.35 / 0.86 | +0.38 | +0.11 | 0 | -0.03 | +0.63 | 0 | -0.03 | -0.30 |
| S09-EqualWeight | 13.54 / -39.58 / 0.84 | 12.62 / -38.68 / 0.81 | -0.91 | -0.07 | -0.01 | -0.01 | +0.35 | 0 | +0.01 | -1.18 |

**The shares are not a stable decomposition.** With five-name portfolios the effects are not additive: the
interaction is as large as the change itself for several strategies, and a category can have the opposite
sign in another order. The range over the three orders (CAGR points):

| Strategy | Data | Timing | Elig. | Sector/formula | Costs | Corp. actions | Selection |
|---|---|---|---|---|---|---|---|
| S01 | +0.0 to +0.2 | -0.6 to +0.0 | 0 | -1.3 to +1.1 | 0 | +0.0 to +0.1 | -10.9 to -8.2 |
| S02 | +0.0 to +1.9 | -0.7 to +0.3 | 0 | -0.2 to +3.2 | 0 | +0.0 to +0.1 | -10.2 to +2.0 |
| S03 | -0.1 to +0.1 | +0.0 to +0.1 | 0 | -1.9 to -1.5 | 0 | +0.1 to +0.4 | -8.7 to -8.1 |
| S04 | +0.0 to +0.3 | -0.5 to -0.1 | 0 | -2.1 to +0.1 | 0 | -0.2 to +1.4 | -10.2 to -4.6 |
| S05 | +0.0 to +0.1 | -0.3 to +0.4 | 0 | -3.2 to +0.1 | 0 | +0.0 to +0.1 | -8.7 to -4.9 |
| S06 | +0.0 to +0.3 | -0.2 to +0.5 | 0 | -1.7 to +0.2 | 0 | +0.1 to +1.6 | -10.6 to -0.6 |
| S07 | -0.0 to +0.7 | +0.0 to +0.1 | 0 | -2.7 to +2.3 | 0 | -0.0 to +3.0 | -8.8 to -2.6 |
| S08 | +0.0 to +5.1 | +0.0 to +0.6 | 0 | -2.8 to +1.2 | 0 | +0.2 to +3.7 | -9.2 to -2.4 |
| S10 | -0.3 to +0.0 | -2.2 to +0.0 | 0 | -5.8 to -3.3 | 0 | -1.0 to +0.0 | -14.6 to -5.4 |
| S11 | +0.0 to +0.0 | -0.2 to -0.1 | -0.0 to +0.0 | -1.2 to -1.0 | 0 | +0.1 to +0.1 | -8.6 to -7.7 |
| EqualWeight | -0.1 to +0.0 | +0.0 to +0.1 | -0.0 to -0.0 | -0.2 to -0.1 | 0 | +0.0 to +1.1 | -4.6 to -1.4 |
| SPY | +0.0 to +0.0 | 0 | 0 | 0 | 0 | 0 | 0 |
| QQQ | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| S09 | -0.5 to +0.1 | 0 | -0.0 to -0.0 | +0.0 to +0.6 | 0 | -0.0 to +1.1 | -0.9 to -0.2 |
| S09-EqualWeight | -0.2 to +0.0 | -0.0 to +0.0 | -0.0 to -0.0 | +0.0 to +0.4 | 0 | +0.0 to +1.2 | -2.0 to -1.2 |

Cumulative steps (CAGR points) and the one-at-a-time interaction:

| Strategy | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 | A9 | A10 | A11 | Interaction |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | +0.12 | -0.16 | -0.25 | +0.00 | +0.00 | +0.00 | +0.00 | +1.87 | -12.28 | +0.22 | +1.09 | +3.08 |
| S02 | +0.12 | +0.00 | +0.28 | +0.00 | +0.00 | +0.00 | +0.00 | -5.42 | +1.17 | +1.92 | +3.18 | +11.21 |
| S03 | +0.12 | -0.11 | +0.25 | +0.00 | +0.00 | +0.00 | +0.00 | +1.96 | -10.69 | -0.12 | -1.53 | -0.22 |
| S04 | -0.16 | -0.25 | +0.12 | +0.00 | +0.00 | +0.00 | +0.00 | -2.30 | -3.10 | +0.28 | +0.09 | +7.59 |
| S05 | +0.09 | +0.00 | -0.25 | +0.00 | +0.00 | +0.00 | +0.00 | -1.31 | -3.62 | +0.14 | -3.17 | -0.34 |
| S06 | +0.09 | +0.00 | +0.52 | +0.00 | +0.00 | +0.00 | +0.00 | -7.36 | +5.43 | +0.34 | +0.16 | +10.90 |
| S07 | -0.01 | +0.00 | +0.07 | +0.00 | +0.00 | +0.00 | +0.00 | -3.71 | -1.64 | +0.69 | +2.26 | +9.07 |
| S08 | +0.12 | +0.00 | +0.60 | +0.00 | +0.00 | +0.00 | +0.05 | -3.61 | +1.17 | +5.15 | -2.79 | +7.87 |
| S10 | -0.98 | -1.02 | +0.20 | +0.00 | +0.00 | +0.00 | +0.00 | -3.55 | -1.85 | -0.27 | -5.81 | +7.78 |
| S11 | +0.12 | -0.07 | -0.08 | +0.00 | +0.00 | +0.00 | -0.00 | +3.10 | -11.66 | +0.04 | -1.04 | -0.70 |
| EqualWeight | +0.02 | -0.01 | +0.07 | -0.01 | +0.00 | +0.00 | -0.00 | -1.76 | +0.32 | -0.06 | -0.16 | +3.07 |
| SPY | +0.01 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 |
| QQQ | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 |
| S09 | +0.00 | +0.00 | +0.00 | -0.03 | +0.00 | +0.00 | -0.03 | -0.30 | n/a | +0.11 | +0.63 | +1.37 |
| S09-EqualWeight | +0.00 | -0.01 | +0.00 | -0.01 | +0.00 | +0.00 | +0.01 | -1.18 | n/a | -0.07 | +0.35 | +1.00 |

Drawdown points / Sharpe change by category (cumulative order):

| Strategy | Data | Timing | Elig. | Sector/formula | Costs | Corp. actions | Selection |
|---|---|---|---|---|---|---|---|
| S01 | +0.0 / +0.01 | -0.0 / -0.02 | +0.0 / +0.00 | -0.0 / +0.04 | +0.0 / +0.00 | -0.0 / +0.00 | -20.2 / -0.55 |
| S02 | +0.5 / +0.06 | +0.0 / +0.01 | +0.0 / +0.00 | -0.3 / +0.08 | -0.0 / +0.00 | +0.0 / +0.00 | -14.2 / -0.37 |
| S03 | +0.0 / -0.00 | +0.0 / +0.00 | +0.0 / +0.00 | +0.0 / -0.06 | +0.0 / +0.00 | +0.0 / +0.00 | -28.7 / -0.46 |
| S04 | -0.9 / +0.01 | +0.2 / -0.01 | +0.0 / +0.00 | +1.7 / +0.01 | +0.0 / +0.00 | -0.0 / -0.01 | -11.6 / -0.39 |
| S05 | +0.0 / +0.00 | -0.0 / -0.01 | +0.0 / +0.00 | -0.5 / -0.11 | +0.0 / +0.00 | -0.0 / +0.00 | -25.7 / -0.35 |
| S06 | +0.0 / +0.01 | +0.0 / +0.02 | +0.0 / +0.00 | -4.6 / -0.00 | +0.0 / +0.00 | -0.0 / +0.00 | -14.9 / -0.30 |
| S07 | +0.0 / +0.03 | +0.0 / +0.01 | +0.0 / +0.00 | -1.1 / +0.09 | -0.0 / +0.00 | -0.0 / -0.00 | -1.2 / -0.31 |
| S08 | +3.6 / +0.12 | +0.0 / +0.02 | +0.0 / +0.00 | -8.1 / -0.10 | -0.0 / +0.00 | +0.0 / +0.01 | -3.3 / -0.15 |
| S10 | -1.1 / -0.01 | +0.1 / -0.04 | +0.0 / +0.00 | -0.4 / -0.19 | -0.0 / +0.00 | -0.1 / -0.05 | -13.9 / -0.33 |
| S11 | -0.1 / +0.00 | -0.5 / -0.01 | +0.0 / +0.00 | +0.2 / -0.04 | +0.0 / +0.00 | -0.0 / +0.00 | -19.0 / -0.47 |
| EqualWeight | -0.3 / -0.00 | +0.0 / +0.00 | +0.0 / -0.00 | -0.5 / -0.01 | +0.0 / +0.00 | -0.0 / +0.00 | -0.2 / -0.08 |
| SPY | +0.0 / +0.00 | +0.0 / +0.00 | +0.0 / +0.00 | +0.0 / +0.00 | +0.0 / +0.00 | +0.0 / +0.00 | +0.0 / +0.00 |
| QQQ | -0.0 / +0.00 | +0.0 / +0.00 | +0.0 / +0.00 | +0.0 / +0.00 | -0.0 / +0.00 | +0.0 / +0.00 | +0.0 / +0.00 |
| S09 | +0.0 / +0.01 | +0.0 / +0.00 | +0.0 / -0.00 | -0.0 / +0.02 | +0.0 / +0.00 | +0.0 / -0.00 | +2.8 / -0.01 |
| S09-EqualWeight | -0.2 / -0.00 | +0.0 / -0.00 | +0.0 / -0.00 | +0.1 / +0.03 | +0.0 / +0.00 | -0.0 / +0.00 | +1.0 / -0.06 |

Mean Jaccard overlap of holdings per rebalance with the previous step, and of the corrected run with A0:

| Strategy | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 | A9 | A10 | A11 | Final vs A0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | 1.00 | 0.99 | 0.97 | 1.00 | 1.00 | 1.00 | 1.00 | 0.30 | 0.04 | 0.95 | 0.79 | 0.02 |
| S02 | 1.00 | 1.00 | 0.99 | 1.00 | 1.00 | 1.00 | 1.00 | 0.33 | 0.08 | 0.95 | 0.76 | 0.03 |
| S03 | 1.00 | 0.99 | 0.99 | 1.00 | 1.00 | 1.00 | 1.00 | 0.28 | 0.04 | 0.95 | 0.77 | 0.02 |
| S04 | 0.99 | 0.98 | 0.96 | 1.00 | 1.00 | 1.00 | 1.00 | 0.31 | 0.10 | 0.95 | 0.74 | 0.05 |
| S05 | 1.00 | 1.00 | 0.98 | 1.00 | 1.00 | 1.00 | 1.00 | 0.26 | 0.06 | 0.94 | 0.71 | 0.02 |
| S06 | 1.00 | 1.00 | 0.99 | 1.00 | 1.00 | 1.00 | 1.00 | 0.31 | 0.09 | 0.97 | 0.75 | 0.03 |
| S07 | 1.00 | 1.00 | 0.97 | 1.00 | 1.00 | 1.00 | 1.00 | 0.42 | 0.19 | 0.97 | 0.68 | 0.11 |
| S08 | 1.00 | 1.00 | 0.99 | 1.00 | 1.00 | 1.00 | 1.00 | 0.37 | 0.13 | 0.94 | 0.68 | 0.06 |
| S10 | 0.97 | 0.94 | 0.91 | 1.00 | 1.00 | 1.00 | 1.00 | 0.20 | 0.05 | 0.90 | 0.75 | 0.02 |
| S11 | 1.00 | 0.97 | 0.99 | 1.00 | 1.00 | 1.00 | 1.00 | 0.29 | 0.05 | 0.95 | 0.78 | 0.02 |
| EqualWeight | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.39 | 0.23 | 0.95 | 0.82 | 0.07 |
| SPY | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| QQQ | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| S09 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.84 | n/a | 0.96 | 0.86 | 0.72 |
| S09-EqualWeight | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.88 | n/a | 0.97 | 0.88 | 0.76 |

## 2026 (1 January to 9 December, capital reset)

Total return % / max drawdown % / Sharpe; changes are total-return points. Less than one year and about two
semiannual rebalances: do not read it as evidence.

| Strategy | Legacy | Corrected | Change | Data | Timing | Elig. | Sector/formula | Costs | Corp. actions | Selection |
|---|---|---|---|---|---|---|---|---|---|---|
| S01 | -5.09 / -19.43 / -0.11 | -26.52 / -32.56 / -0.97 | -21.43 | -0.01 (0%) | 0 | 0 | 0 | 0 | 0 | -21.42 (100%) |
| S02 | -1.37 / -19.43 / 0.06 | 61.71 / -35.34 / 1.10 | +63.08 | -0.01 (-0%) | 0 | 0 | 0 | 0 | 0 | +63.08 (100%) |
| S03 | -0.02 / -19.43 / 0.12 | -25.77 / -46.38 / -0.45 | -25.74 | -0.01 (0%) | 0 | 0 | 0 | 0 | 0 | -25.74 (100%) |
| S04 | 1.78 / -15.06 / 0.19 | -10.81 / -47.07 / -0.06 | -12.59 | +2.77 (-22%) | 0 | 0 | 0 | 0 | 0 | -15.36 (122%) |
| S05 | 12.97 / -15.46 / 0.69 | 3.90 / -56.57 / 0.37 | -9.07 | +11.03 (-122%) | 0 | 0 | 0 | 0 | 0 | -20.10 (222%) |
| S06 | 2.34 / -19.43 / 0.22 | 2.56 / -58.20 / 0.39 | +0.21 | +11.07 | 0 | 0 | 0 | 0 | 0 | -10.86 |
| S07 | 8.26 / -13.79 / 0.54 | -22.58 / -34.68 / -0.81 | -30.84 | 0 | 0 | 0 | 0 | 0 | 0 | -30.84 (100%) |
| S08 | 2.20 / -18.72 / 0.22 | 1.43 / -18.95 / 0.20 | -0.78 | 0 | 0 | 0 | +2.51 | 0 | 0 | -3.29 |
| S10 | 1.62 / -15.31 / 0.19 | 3.30 / -56.64 / 0.35 | +1.68 | 0 | 0 | 0 | 0 | 0 | 0 | +1.68 (100%) |
| S11 | -2.86 / -18.87 / -0.02 | -28.58 / -36.94 / -0.85 | -25.72 | -0.01 (0%) | 0 | 0 | 0 | 0 | 0 | -25.71 (100%) |
| EqualWeight | 0.00 / -11.06 / 0.07 | 13.91 / -8.69 / 1.11 | +13.91 | -0.17 (-1%) | 0 | 0 | +0.05 (0%) | 0 | +0.21 (2%) | +13.82 (99%) |
| SPY | 6.81 / -11.46 / 0.53 | 6.81 / -11.46 / 0.53 | +0.00 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| QQQ | 6.87 / -19.90 / 0.41 | 6.87 / -19.90 / 0.41 | -0.00 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| S09 | 10.20 / -11.66 / 0.71 | 12.74 / -11.66 / 0.81 | +2.54 | 0 | 0 | 0 | +2.54 (100%) | 0 | 0 | 0 |
| S09-EqualWeight | 12.11 / -8.83 / 1.08 | 11.81 / -8.92 / 1.04 | -0.30 | -0.72 | 0 | 0 | +0.49 | 0 | +0.13 | -0.19 |

| Strategy | Data | Timing | Elig. | Sector/formula | Costs | Corp. actions | Selection |
|---|---|---|---|---|---|---|---|
| S01 | -0.0 to +0.0 | 0 | 0 | 0 | 0 | 0 | -38.9 to -21.4 |
| S02 | -0.0 to +0.0 | 0 | 0 | 0 | 0 | 0 | +48.8 to +63.1 |
| S03 | -0.0 to +0.0 | 0 | 0 | +0.0 to +7.0 | 0 | 0 | -32.8 to -25.7 |
| S04 | -0.0 to +2.8 | 0 | 0 | +0.0 to +2.1 | 0 | 0 | -15.4 to -12.6 |
| S05 | -0.0 to +11.0 | 0 | 0 | -5.3 to +0.0 | 0 | 0 | -29.4 to -3.7 |
| S06 | -0.0 to +11.1 | 0 | 0 | +0.0 to +5.0 | 0 | 0 | -10.9 to -4.8 |
| S07 | 0 | 0 | 0 | +0.0 to +3.0 | 0 | 0 | -33.8 to -30.7 |
| S08 | 0 | 0 | 0 | -0.2 to +2.5 | 0 | 0 | -3.3 to +19.1 |
| S10 | 0 | 0 | 0 | +0.0 to +0.3 | 0 | 0 | +1.4 to +24.4 |
| S11 | -0.0 to +0.0 | 0 | 0 | +0.0 to +2.1 | 0 | 0 | -28.6 to -25.7 |
| EqualWeight | -0.2 to +0.0 | 0 | 0 | +0.0 to +3.0 | 0 | +0.1 to +0.2 | +10.8 to +24.3 |
| SPY | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| QQQ | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| S09 | +0.0 to +4.6 | 0 | 0 | +0.0 to +2.5 | 0 | 0 | -2.1 to +0.0 |
| S09-EqualWeight | -0.7 to +0.1 | 0 | 0 | +0.0 to +0.5 | 0 | +0.1 to +0.1 | -0.5 to -0.2 |

| Strategy | A1 | A2 | A3 | A4 | A5 | A6 | A7 | A8 | A9 | A10 | A11 | Interaction |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S01 | -0.01 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | -17.48 | -3.95 | +0.00 | +0.00 | +17.49 |
| S02 | -0.01 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | -14.22 | +77.30 | +0.00 | +0.00 | +14.23 |
| S03 | -0.01 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | -2.36 | -23.38 | +0.00 | +0.00 | -4.63 |
| S04 | -0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +2.76 | -18.13 | +2.77 | +0.00 | -2.05 |
| S05 | -0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | -9.35 | -10.75 | +11.03 | +0.00 | +25.70 |
| S06 | -0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +5.68 | -16.55 | +11.08 | +0.00 | +0.40 |
| S07 | -0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.15 | -30.99 | +0.00 | +0.00 | -3.12 |
| S08 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +22.36 | -25.65 | +0.00 | +2.51 | -19.62 |
| S10 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +22.70 | -21.02 | +0.00 | +0.00 | -22.99 |
| S11 | -0.01 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | -3.26 | -22.45 | +0.00 | +0.00 | +0.82 |
| EqualWeight | +0.01 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.21 | +10.22 | +3.60 | -0.18 | +0.05 | -13.58 |
| SPY | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 |
| QQQ | -0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | -0.00 |
| S09 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | n/a | +0.00 | +2.54 | +2.54 |
| S09-EqualWeight | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.13 | -0.19 | n/a | -0.72 | +0.49 | -0.24 |

The January to November window comparable with the dossier (Y26N) is in the aggregate.

## What causes the differences

1. **Company selection (A8, A9)** is the largest cause for almost every strategy. The mean Jaccard overlap
   of corrected and legacy holdings is 0.02-0.11. Over 2013-2025 it takes between 1.9 and 10.4 CAGR points
   from S01-S08, S10 and S11 in the cumulative order and, except for S08, accounts for most of the extra
   drawdown. It is the survivor cohort of finding F01: the legacy
   rules picked five names out of about 22 that all survived.
2. **Cash flow fallback (A11)** matters where the score uses cash flow: from -5.81 (S10) to +3.18 (S02)
   points.
3. **Identity v3 (A10)** is small except for S08 (+5.15) and S02 (+1.92), and in 2026 for S05 and S06
   (about +11). It has no effect on the 34-name cohort itself.
4. **Availability timing (A2, A3)** is under 1 point in the cumulative order (S10 -0.82; -2.18 one at a time).
5. **Spin-off dates (part of A1)** are small except for S10 (-0.99 points, finding F17). The rest of A1 is
   under 0.01 points.
6. **Signal-date eligibility (A4), point-in-time SIC (A5), exact fees (A6) and known exits (A7)** change
   nothing material on U34. A5 is exactly zero because no cohort name changes FF5 or FF12 group on any signal
   date (checked: 5,145 name-dates). Fees are not zero: fee sizing is only approximate in the legacy rules,
   and the exact solve differs by less than 0.001 points.

One-at-a-time A8 and A9 keep the legacy exit rule, which cannot sell a name that no longer has a price, so
those runs hold delisted names to the end (see `missing_position_days` in the aggregate). The cumulative
order applies A7 first and does not have this artefact.

S02 in 2026 depends on one name: MRNA, held from July, rose 177% on 2026-08-19 in the single price source.
This was not checked against a second source.

## Sensitivities of protocol v3

`primary_tag_only` (A10) uses the v3 identity with the primary cash flow tag only; `unlinked_v2` (A9) is the
protocol v2 dataset. 2013-2025 is CAGR % / max drawdown % / Sharpe.

| Strategy | Corrected (A11) | primary_tag_only (A10) | unlinked_v2 (A9) | 2026 total return %: A11 / A10 / A9 |
|---|---|---|---|---|
| S01 | 11.10 / -51.92 / 0.53 | 10.01 / -51.92 / 0.49 | 9.79 / -51.92 / 0.49 | -26.52 / -26.52 / -26.52 |
| S02 | 21.54 / -44.18 / 0.83 | 18.36 / -43.92 / 0.74 | 16.44 / -44.45 / 0.68 | 61.71 / 61.71 / 61.71 |
| S03 | 8.92 / -56.23 / 0.45 | 10.45 / -56.23 / 0.51 | 10.57 / -56.23 / 0.52 | -25.77 / -25.77 / -25.77 |
| S04 | 13.05 / -40.65 / 0.63 | 12.96 / -42.35 / 0.62 | 12.68 / -41.39 / 0.61 | -10.81 / -10.81 / -13.58 |
| S05 | 8.45 / -53.26 / 0.43 | 11.63 / -52.80 / 0.54 | 11.48 / -52.80 / 0.53 | 3.90 / 3.90 / -7.13 |
| S06 | 17.84 / -48.34 / 0.70 | 17.67 / -43.77 / 0.70 | 17.33 / -43.77 / 0.69 | 2.56 / 2.56 / -8.52 |
| S07 | 14.24 / -34.82 / 0.73 | 11.98 / -33.75 / 0.65 | 11.29 / -33.75 / 0.62 | -22.58 / -22.58 / -22.58 |
| S08 | 17.95 / -51.58 / 0.71 | 20.74 / -43.44 / 0.80 | 15.59 / -47.07 / 0.68 | 1.43 / -1.08 / -1.08 |
| S10 | 4.07 / -50.51 / 0.28 | 9.88 / -50.11 / 0.47 | 10.14 / -49.02 / 0.48 | 3.30 / 3.30 / 3.30 |
| S11 | 7.71 / -50.25 / 0.42 | 8.76 / -50.48 / 0.47 | 8.71 / -50.38 / 0.46 | -28.58 / -28.58 / -28.58 |
| EqualWeight | 12.91 / -36.90 / 0.79 | 13.07 / -36.41 / 0.80 | 13.12 / -36.08 / 0.80 | 13.91 / 13.87 / 14.05 |
| S09 | 15.57 / -32.35 / 0.86 | 14.94 / -32.35 / 0.84 | 14.83 / -32.35 / 0.83 | 12.74 / 10.20 / 10.20 |
| S09-EqualWeight | 12.62 / -38.68 / 0.81 | 12.27 / -38.74 / 0.78 | 12.34 / -38.54 / 0.78 | 11.81 / 11.32 / 12.05 |

**Known limitation of the fallback (A11).** The fallback tag is operating cash flow of continuing
operations. Of 4,202 periods filled only by that tag, 900 also report discontinued operating cash flow, so
for those the value is not the whole-company figure (counted over mapped CIKs before the freeze, without
looking at results). The orchestrator decided to keep the frozen rule, because continuing-operations cash
flow is a legitimate input for a growth measure. `primary_tag_only` above shows what depends on it.

## Differences from the reported numbers (A0 minus dossier)

- **S01-S08, S10, S11, EqualWeight, SPY, QQQ:** within tolerance. The residual is at most 0.005 CAGR points
  on 2013-2025 and 0.005 total-return points in January to November 2026. The whole change to "corrected" is
  therefore the ladder, not data vintage.
- **S09:** CAGR -1.014 points, drawdown -0.004 points, Sharpe -0.052. The 2026 return matches.

### S09 gap

A diagnostic, **not adopted**, reads the cohort filter as "annual operating income from a 10-K filed by
2013-01-01". Dossier line 465 describes the filter of the preceding 34-name experiment that way; line 380,
which the replication follows, asks for any `OperatingIncomeLoss`, so this is not a parity bug fix and the
legacy verdict stays **not reproduced**.

| Evidence | 79 names (replication) | 76 names (diagnostic) | Reported |
|---|---|---|---|
| Names removed | none | KIM, LYB, PSA | not listed |
| Names with operating income history | 79 | 76 | 76 |
| ROIC eligible, min-max | 54-68 | 53-68 | 53-68 |
| QARP eligible, min-max (mean) | 40-50 (45.84) | 39-49 (44.93) | 39-50 (45.4) |
| 2026 returns of EqualWeight and QARP3 | 12.41, 20.91 (diverge) | 11.20, 23.76 (match) | 11.20, 23.76 |
| S09 CAGR 2013-2025 | 15.20 | 15.62 | 16.21 |
| S09 gap in CAGR points | -1.014 | -0.592 | |
| EqualWeight gap in CAGR points | -0.393 | -0.187 | |
| QARP and structural rows diverging | 64 of 94 | 53 of 94 | |

All eight January to November 2026 returns match to 0.003 points with the 76 names, so they are very likely
the original cohort. Attribution of the S09 gap, as far as the data allows:

- **0.42 points: cohort filter** (KIM, LYB and PSA). Strongly supported, still an inference.
- **0.59 points: unexplained.** It is historical (mostly 2013-2020). The 76-name cohort has 0.47 fewer
  eligible names per signal than reported, which points to company facts or share counts that differ from the
  original download; the original inputs were not kept, so this cannot be tested. Prices of the benchmarks
  are within tolerance, and the execution-day filter (V5) moves S09 by only -0.03 points.
- Controls, CAGR gap with 79 and then 76 names: EqualWeight -0.39 to -0.19, ROIC -0.62 to -0.24, QARP2
  -0.82 to -0.22, QARP3 -0.51 to -0.47, QARP1 -0.44 to -0.70. QARP1 moves away from the report, so its gap
  is not explained by the cohort; what remains of every gap is unexplained.

## S09 ladder notes

S09 starts on its 79 names and reaches all 150 labels at A8 (no U_PIT step, per the plan). A1 adds nothing:
the legacy rule already uses sp500-data rows and the cohort has no gap in them. For names outside the
cohort, whether a close is split-adjusted is read from the price jump on each split date, because the basis
differs by source. A5 does not apply (QARP has no sector rule).

## Limits

- Order dependence, as above. Use the ranges, not a single share.
- The corrected 2013-2025 and 2026 figures of U_PIT are now known. Phases 8-10 run them under the frozen
  protocol; nothing may be tuned to them.
- Variants V8-V10 are diagnostics that are never applied, so they are not part of the totals; their legacy
  effects are in `results/independent-audit/legacy/core34-v2-diagnostics.json`.
- The ambiguous, unmapped and unlinked names of `DATA_COVERAGE.md` section 5 are still outside U_PIT.

## Rerun on dataset v3 (the missing predecessor documents)

The ladder was run again after the user downloaded the missing predecessor documents
(`DATA_COVERAGE.md` section 6). Rules and ladder steps are the same; only the linked-identity inputs of
A10 and A11 changed (`sp500pit-v3`, `pit34-v3`). The tables above are the first run and are kept.

| Item | Value |
|---|---|
| Run | `attribution-v3-d3` (commit `d9ff0e4`, reproducible: yes) |
| `run.json` sha256 | `76c8564deb6d4a741460c20bee49661ebda3ea69bb9699cb7a4575c5e9248d6f` |
| Aggregate | `results/independent-audit/attribution/ladder-v3-d3.json`, sha256 `38a82f414d0f0a1270a7101597fd26376d9e63ed045ebe9efa2e047fa49fb4d4` |
| Checks | the same three, all passed (45, 336 and 39) |

What changed in the corrected (A11) result on 2013-2025; strategies not listed are identical:

| Strategy | CAGR % before to after | Max drawdown % | Sharpe |
|---|---|---|---|
| S01 | 11.10 to 11.07 | -51.92 to -51.92 | 0.532 to 0.531 |
| S02 | 21.54 to 20.91 | -44.18 to -44.18 | 0.825 to 0.806 |
| S03 | 8.92 to 8.92 | -56.23 to -56.23 | 0.455 to 0.454 |
| S04 | 13.05 to 13.06 | -40.65 to -40.64 | 0.631 to 0.630 |
| S05 | 8.45 to 8.62 | -53.26 to -53.26 | 0.431 to 0.437 |
| S06 | 17.84 to 17.87 | -48.34 to -48.34 | 0.695 to 0.696 |
| S11 | 7.71 to 7.79 | -50.25 to -50.22 | 0.423 to 0.426 |
| EqualWeight | 12.91 to 12.94 | -36.90 to -36.88 | 0.790 to 0.792 |

No 2026 figure changes. No conclusion of the ladder changes: company selection stays the largest cause.
