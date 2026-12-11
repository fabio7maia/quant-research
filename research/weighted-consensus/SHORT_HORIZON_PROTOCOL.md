# RWC short-horizon diagnostic — phase 1 (post-hoc)

The previous STOP remains valid. This is a finite exploratory extension, frozen
before seeing short-horizon results. It is not a new portfolio backtest and cannot
authorize an autonomous trading strategy. Reuse exactly the original PIT v4,
audit-v1 panel, data hashes, code and monthly signals; refuse changed inputs.
No new data, weights, thresholds, factors, score-change hypothesis or optimization.

## Design

- Signals: last trading close of each month; entry is next session's close.
  Horizons: 5, 10, 21, 42 and 63 trading sessions AFTER entry, not calendar days.
- Main period: 2013–2025; subperiods 2013–16, 2017–20, 2021–25; 2026 separately.
  Both entry and endpoint must be inside each window. Censored entry dates reported.
- Cohorts: original balanced-score bands (<60, 60–70, 70–80, 80–85, 85–90,
  >=90); original stability bands; each of four frozen eligibility rules.
  Report count, coverage, return mean/median, SPY excess, loss/outperformance
  frequencies and equal-date excess. Only complete scores, known FF12 sector.
- Separately run the unchanged target selection function (5% of NAV per stock,
  max four per sector and 20 names; residual SPY). Report active-sleeve gross
  excess, whole-target gross excess, zero excess for passive-only dates, and
  an equal-weight same-sector observed-universe reference. If a selected price
  is missing, omit that date's target return rather than substitute or reweight.
  No stale endpoints; modeled settlements held cash, consistent with prior cohorts.
- Cost proxy: four legs (stock buy/sell and displaced SPY sale/purchase),
  net stock excess = (1+stock return)*(1-fee)^4 - (1+SPY return).
  Fee per leg 0.10%, 0.25%, 0.50%. Conservative approximation; not actual turnover.
- Inference on whole-target date-level net excess at 0.10%, including passive
  zeros and retaining missing calendar slots; circular blocks of 6 and 12 months,
  4,000 draws, fixed seed, two-sided percentile CI and one-sided centered-null
  p-values. Holm across all 20 strategy/horizon comparisons (6-month block).
  No independent-stock inference. Sector control is not a random portfolio test.

## Exploratory decision (fixed before execution)

All gates: >=30 measured active dates, >=95% active-date coverage, positive net
target excess at 0.10% and 0.50%, positive sector-matched active excess, positive
net excess in >=2/3 subperiods, both 6- and 12-month block lower 95% bounds >0,
Holm p<=0.05. Missing inference fails. A passing 21-session variant can justify
a separate monthly portfolio test; a passing 5/10-session variant can justify
investigating actual weekly signals (monthly snapshots alone do not validate them).
42/63-session results are context, not a reason alone to continue. Otherwise
STOP_SHORT_HORIZON. No GO even if every gate passes: same historically studied
period, post-hoc hypothesis, incomplete data sensitivities, no independent holdout.

Run (from repo root, after successful original RWC run):

    .venv/bin/python -m unittest discover -s tests -p test_rwc_short_horizon.py -v
    .venv/bin/python -u -m validation.rwc_short_horizon --workers 2

Outputs: data/runs/rwc-short-v1/{run-manifest.json,target-dates.json,summary.json}.
Keep local, return summary.json. No overwrite; use --out with a new path after
failure. The cached factor panel is reused, monthly ranks/QARP regenerated.
This phase does not implement a weekly panel, monthly rebalancing, random
portfolios, or alternative exit rules. Those are outside the authorized scope.
