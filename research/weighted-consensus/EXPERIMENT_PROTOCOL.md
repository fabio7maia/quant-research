# RWC — final bounded retrospective experiment

Frozen design before historical RWC returns are inspected. Prior research has already
seen 2013–2026. This is exploratory retrospective evidence, not a new holdout or an
order. Phase 2's STOP remains intact. No tuning after the run. No deployment.

## Signals and portfolio

Use audit-v1 legacy formulas, on corrected sp500pit-v4. Preserve separate v7, v6
and QARP universes (the intersection alone is eligible); QARP4 is 40/30/30
ROIC/earnings yield/growth percentiles. Use the existing QARP historical raw
close/split loader, not adjusted total-return prices for valuation. Unknown
sectors cannot be selected; preserve original ranks including historical SIC
fallback where the old formula uses it and report that limitation. FF12 is the
sector grouping, not GICS. The weights and the 551-grid are specified in
strategies/weighted_consensus.py. Scores are not probabilities. Only four
portfolio variants: equal >=.80, equal >=.85, balanced >=.85, balanced >=.85
and stability85 >=.95 (primary). Rank candidates by balanced score and security
ID. Each selected name gets 5% of total NAV, at most 20 names and four per FF12
group; residual in SPY. These are rebalance target caps, not continuous caps.
First session of each calendar quarter; signal on prior session close, execution
at the next session's adjusted close. Exact fees .10%, .25%, .50% on notional.
Untradable known halts/terminal orders go to SPY; unexplained missing price
fails closed. Locked holdings cannot be traded; all tradable capital goes to
SPY at that rebalance. Forced exits transfer proceeds to SPY. Benchmarks SPY,
QQQ, and 75/25, 50/50, 25/75 rebalanced annually. No leverage.

## Decision and limits

Primary window 2013–2025, primary RWC04. All other periods/variants secondary.
Target >=1 pp annual CAGR excess over SPY, Sharpe no lower than SPY, drawdown no
more than 5 pp worse, lower 95% paired circular-block bootstrap CI >0 on 63-day
blocks, Holm-adjusted one-sided p <=.05 across four RWC variants, positive excess
after .50% fee, positive excess excluding five biggest direct-stock gross
contributors, positive excess in at least two of three predeclared subperiods.
Any GO is conditional on matched random controls and review of data sensitivities,
benchmark alternatives, actual exposures, and dependence on contributors; no
GO from an incomplete run. HOLD only if the primary has >=0.5 pp excess and
acceptable risk and positive excess in at least two subperiods; otherwise STOP.
No strategy optimization or additional research if STOP. A HOLD is observation
only. No paid sources.

The first implementation produces the four backtests, passive benchmarks, fee and
contributor sensitivities, block inference, current full rankings and preliminary
cohort analysis. Local raw data, curves, positions and full ranks remain under
data/. Results are not a certification; full 12 data-sensitivity reruns, matched
random tests, overlapping-horizon uncertainty/regression and ETF historical
look-through are separately required before GO. No fabricated ETF weights.
