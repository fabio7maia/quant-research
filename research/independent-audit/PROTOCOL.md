# Independent audit: frozen protocol v1

Frozen on 2026-12-11, in Phase 1, before any stock result was produced or inspected. No backtest was
run and no data was fetched to write it.

Machine-readable form (this is the authority if the two differ):

- File: `results/independent-audit/frozen/protocol-v1.json`
- sha256: `f3641afa9e57d528168005672a6956f080909aafc3de73fdcfbe1913e00701fe`

Reported checkpoints, transcribed from the dossier with the line of each value:

- File: `results/independent-audit/frozen/checkpoints-v1.csv`
- sha256: `6419969912df4b8ece54ce3ae93b384cae2cc7e8903ce61c9f09aad4fd2a01e0`

`tests/test_protocol.py` checks these hashes. A change to the protocol creates `protocol-v2.json`,
adds a Log line in the plan with the reason, and keeps the runs of both versions.

## 1. END date

END is the last NYSE session that is present for SPY in both Yahoo chart and sp500-data
`prices.parquet` and closed at least 6 hours before acquisition started. Expected 2026-12-10 if
acquisition runs on 2026-12-11. The date is recorded in the Phase 2 source manifests. Yahoo is asked
for data up to END plus one day at 00:00 UTC, so no partial bar is included.

## 2. Windows

| Window | Dates | Use | Label |
|---|---|---|---|
| R | 2013-01-01 to 2025-12-31 | replication | already studied |
| Y26R | 2026-01-01 to END | 2026, capital reset | partly new after 2026-11-30 |
| Y26N | 2026-01-01 to 2026-11-30 | comparison with reported 2026 figures | already studied |
| Y26C | 2026 part of the continuous run | same holdings and rules continue | partly new after 2026-11-30 |
| C | 2013-01-01 to END | continuous | partly new after 2026-11-30 |
| 2013-2016, 2017-2020, 2021-2025 | restarted at USD 10,000 | subperiods | already studied |
| LATEST | signal at the END close | research-only rankings and compositions, no order | new |
| Pre-2013 probe | 2011-07-01 to 2012-12-31 | feasibility only | probe |

No window is a holdout. In `checkpoints-v1.csv`, window `2013-2025` is R.

## 3. Strategies (original rules, unchanged)

| ID | Selector | Allocation | Positions | Months | Eligibility |
|---|---|---|---|---|---|
| S01 | CFOGrowth | PO5 | 5 | Jan, Jul | v7 |
| S02 | CFOBlend | PO5 | 5 | Jan, Jul | v7 |
| S03 | CFOGrowth | PO5 | 5 | quarterly | v7 |
| S04 | E3: sleeves S01, S06, S07, S10, 25% each, drift, no netting | | | | v7 |
| S05 | E2 consensus | PO1 | 5 | quarterly | v7 |
| S06 | CFOBlend | PO1 | 5 | quarterly | v7 |
| S07 | Profitability hybrid FF5 | PO1 | 5 | quarterly | v7 |
| S08 | CashQuality | PO1 | 5 | quarterly | v6 |
| S09 | QARP4: 40% ROIC, 30% earnings yield, 30% growth | equal weight | 10 | quarterly | QARP rules |
| S10 | EqualFactors | PO6 | 5 | quarterly | v7 |
| S11 | E4: six S01 sleeves, one per phase, all enter in January | PO5 | 5 | semiannual | v7 |

- v7 requires the six factors and 63-session volatility; v6 has no volatility rule.
- S09 uses ordinal percentiles with ticker tie-break and the 150-name hash universe. It is
  implemented in Phase 6.
- Controls: SPY and QQQ buy and hold with the initial fee; EqualWeight holds all eligible names on
  the same calendar as the compared strategy (quarterly by default).
- Signal at the close before the first session of the month; execution at the close of that first
  session; USD 10,000; fee 0.10% per traded notional; long only; gross exposure up to 100%; no cash
  yield; no final liquidation.
- Formulas, tags, durations, percentile and tie rules and PO1 to PO6 are those of the dossier
  (sections 12 and 13, IV v6 to v8, and the QARP pages).

## 4. Universes

- **U34:** the frozen cohort with frozen SIC codes (legacy).
- **U150:** first 150 of the 2013-01-02 members, minus the 61 original names, ordered by
  `sha256("quality-independent-2013:" + label)`. Legacy S09 also applies the original filters:
  mapped to a current CIK and `OperatingIncomeLoss` filed by 2013-01-01.
- **U_PIT:** every S&P 500 member at each signal date since 2013-01-02.
- **U_UNSEEN:** U_PIT minus the prior-exposure ledger (the 61 names and all 150 hash-sample labels).
  It means "never used in a fundamental test", not "data never seen": prices of all members were
  seen in the 2001-2025 momentum study.
- **U_SEEN:** the rest of U_PIT.

## 5. Corrected engine rules

- A fact is available at signal date s if its acceptance date (America/New_York) is before s.
  Without an acceptance time, the next business day after `filed` must be before s; counted per run.
- Eligibility uses only information at s: membership, price and 252-session window, no halt, required
  factors.
- A name halted or unpriced on the execution day is not bought; the slot stays in cash. Held halted
  names are locked.
- A membership exit known at the previous session is sold at the next tradable close. `exit_gaps` and
  series ends are settlements. No price is imputed.
- Sector is FF5/FF12 from the SIC of the latest filing accepted before s; otherwise the current SIC,
  flagged.
- Exact cash-balanced fee solve. Prices are sp500-data `adj_close` for stocks and ETFs.
- Same factor formulas, nine-quarter CFO chain and v7 completeness rule.
- One security per issuer per date; for several share classes the longest membership is kept and the
  others are flagged `duplicate_issuer_class`.

## 6. Attribution ladder (Phase 7)

Applied cumulatively in this order, one at a time from A0, and cumulatively in reverse order.

| Step | Change | Category |
|---|---|---|
| A0 | legacy on U34 (Yahoo, filed <= s, execution-day eligibility, frozen SIC, legacy fee and exits) | data and coverage (A0 minus reported) |
| A1 | sp500-data `adj_close` instead of Yahoo | data and coverage; spin-off days also corporate actions |
| A2 | filed < s | availability timing |
| A3 | acceptance-time rule | availability timing |
| A4 | signal-date-only eligibility | rebalancing and eligibility |
| A5 | point-in-time SIC | sector and formula inputs (with V8, V9, V10) |
| A6 | exact fees | costs |
| A7 | known exits and settlements | corporate actions and delisting |
| A8 | complete U150 (dead names included) | company selection |
| A9 | U_PIT | company selection |

Each step reports the change in CAGR, NAV, drawdown and Sharpe, the mean Jaccard overlap of holdings
per rebalance and the share of the total change. Interactions are the total minus the sum of the
one-at-a-time changes.

## 7. Interpretation variants (diagnostic only, never adopted to match a number)

| ID | Variant |
|---|---|
| V1 | ordinal instead of average ties |
| V2 | volatility from 63 returns (64 prices) or from 63 prices |
| V3 | annual duration plus 0 or 1 day |
| V4 | per-tag latest then priority, or global latest across tags |
| V5 | execution-day membership filter off |
| V6 | forced exit on last member day or first non-member day |
| V7 | CAGR anchored the day before the first execution |
| V8 | M12 on the stock's own sessions or the SPY/QQQ calendar |
| V9 | v6 or v7 eligibility for S07 and S08 |
| V10 | eight-quarter CFO chain |

## 8. Metrics

CAGR = (V_end/V_0)^(365.25/days) - 1, days from the first execution date. Total return. Maximum
drawdown from the running peak starting at V_0. Sharpe = mean/stdev of daily returns (first
execution return included) times sqrt(252), risk-free 0. Sortino with downside deviation
sqrt(mean(min(r,0)^2)). Calmar = CAGR/|MDD|. Turnover in the v8 definition and one-way
(half the sum of absolute weight changes per year). Also: fees, final capital, average names, maximum
weight, HHI, FF5 group weights, top-5 contributor share of gross profit, beta, tracking error and
information ratio against SPY, longest drawdown.

## 9. Statistics

- Master seed 20261210, derived with `stable_seed(...)`.
- Paired circular block bootstrap of daily log excess returns, blocks 21 and 63, 5,000 trials.
- 1,000 random portfolios per strategy and universe, matched on eligible set, positions, calendar,
  allocation rule, fee and sleeve layout.
- Primary hypothesis per strategy: corrected U_PIT net excess over EqualWeight (same calendar) on R is
  above zero. Family S01-S11; Holm (primary) and Benjamini-Hochberg (secondary); centred
  block-bootstrap p-values.
- Hansen SPA and White Reality Check (stationary bootstrap, mean block 21, 5,000 replications) on the
  144 configurations against SPY and EqualWeight. Deflated Sharpe with 144 and 200 trials.
- Monthly FF5 plus momentum regressions, Newey-West lag 6.
- Walk-forward: yearly folds with frozen rules 2016-2025 plus partial 2026; selection walk-forward
  that picks, each January from 2016, the best trailing 36-month CAGR (and Sharpe) of the grid.
- Ranking: quarterly Spearman IC (average ties), ICIR, quintiles, top minus universe, annual
  non-overlapping cohorts for inference.

## 10. Verdict rules

Tolerances: CAGR 0.05 pp, drawdown 0.10 pp, Sharpe 0.01, NAV 0.5%.

**Legacy status** (window R):

- reproduced: all tolerances met;
- partially reproduced: CAGR within 1.0 pp, drawdown within 3 pp, and the same sign of excess against
  SPY and QQQ as reported;
- not reproduced: otherwise;
- inconclusive for data: any cohort name lacks facts or prices on more than 5% of signal dates
  relative to the dossier eligibility checkpoints.

**Corrected status** (U_PIT, window R):

- inconclusive for data: coverage (verified CIK, price window and a prior 10-K) below 75% of
  member-dates;
- refuted in corrected version: the 95% bootstrap upper bound of net excess over EqualWeight is below
  50% of the reported excess over the dossier equal-weight control (for S01, 5.99 pp), or the point
  estimate is at or below zero with random-portfolio percentile under 0.75;
- supported: Holm p < 0.05, random percentile at least 0.95, positive in at least 2 of 3 subperiods
  and positive on U_UNSEEN;
- inconclusive: otherwise.

Economic relevance: at least 2 pp per year of net excess over EqualWeight at 0.25% cost. The final
verdict is the corrected status if it is "refuted" or "inconclusive for data"; otherwise the legacy
status qualified by the corrected status. Both are always shown.

## 11. Scores (0-100, explained; not probabilities)

- **Methodological quality:** 100 minus 25 per unresolved P0, 10 per P1, 3 per P2 (floor 0), on the
  original design.
- **Robustness:** 40 x share of cost, positions, frequency and phase scenarios with positive net
  excess over EqualWeight; 30 x random-portfolio percentile; 15 x share of positive subperiods; 15 if
  excess stays positive without the top-5 contributors.
- **Reproducibility:** 0.7 x (100 reproduced, 70 partially, 30 not, 10 inconclusive) plus 0.3 x data
  coverage in percent.
- **Risk** (higher is safer): 100 - 40 x min(1, |MDD|/60%) - 30 x min(1, mean maximum weight/40%) -
  30 x min(1, |worst rolling 12-month excess over SPY|/30%).
- **Research potential:** 0.4 x (supported 100, inconclusive 50, refuted 10) + 0.3 x economic
  rationale (0-100, justified in text) + 0.3 x robustness.

## 12. Open points (not decided in v1)

These were noticed while writing v1. They are not decided here. Each must be settled in writing
before the phase that first needs it looks at the result it affects.

1. The "refuted" rule uses a 95% bootstrap bound but two block lengths (21 and 63) are listed; it
   does not say which one decides (needed in Phase 8).
2. S08 uses v6 eligibility in legacy; section 5 states a v7 completeness rule for the corrected
   engine without saying whether S08 keeps v6 there (needed in Phase 8).
3. "Relative to the dossier eligibility checkpoints" in the legacy "inconclusive for data" rule has
   no exact formula, and the rule's priority over the other three statuses is not stated (needed in
   Phase 3).
