# Robustness experiment engine

The audit's Phase 9 (all strategies, legacy and corrected engines, dataset v3) is a separate command,
`python -m validation.robustness_audit`; see `research/independent-audit/ROBUSTNESS.md`. This document
describes the smaller legacy command used by the research API.

This is a fixed exploratory experiment suite on the same legacy common34 parity model. It is not a corrected execution engine or an independent holdout. The CLI requires a complete, validated core snapshot. It never uses reported checkpoints as simulated results.

```sh
python -m validation.robustness --dataset common34-v1 --strategy S01 \
  --random-trials 1000 --bootstrap-trials 5000 --seed 20261210 \
  --out data/runs/s01-robustness-v1
```

Use --strategy all for all ten stock candidates. Default 100 random paths per single-sleeve candidate and 2,000 bootstrap replications; increase explicitly for research. Runtime grows linearly with trials. Outputs are local only. An existing output directory is refused; completed.json is written only after the entire suite succeeds.

| Experiment | Frozen rule |
|---|---|
| Cost | 0%, 0.10%, 0.25%, 0.50% per traded notional |
| Positions | 5, 10, 15, with same scoring and allocation |
| Frequency | 1, 3, 6, 12 months; same initial entry |
| Calendar | six semiannual phases, all start at first signal in January |
| Random control | deterministic uniform rank order per signal, same eligibility, N, allocation, cost and rebalance; retain PO5 cap or PO6 buffer |
| Contributor removal | exclude top 1, 3, 5 gross dollar P&L contributors across the entire period, retaining original factor percentiles; consensus recalculated |
| Paired bootstrap | circular moving blocks of 21/63 daily log-relative returns; paired against SPY, QQQ and equal weight |
| Subperiod | fresh capital 2013–16, 2017–20, 2021–25, Jan–Nov 2026 if covered |

Ensembles S04/S11 retain their topology; only costs, contributor removal, subperiods and paired bootstrap are executed for them. Random comparison is against the same selection opportunity set and constraints, not an exact match to realized exposures or turnover. The candidate percentile is descriptive, not a significance test. Calendar phases intentionally preserve initial entry and do not test delayed investment.

The bootstrap resamples already realized paired returns; reports annualized geometric relative return, percentile interval, fraction of resamples with positive relative return. It is not a bootstrap of the fundamental selection process, does not account for strategy search/multiple comparisons and should not be read as a forecast or p-value. Report both block lengths rather than cherry-picking. The contributor test uses realized future performance and cannot be traded prospectively. Contributions exclude fees, calculated from book changes and signed actual fill notional; legacy fees may differ from actual fill-based fees. No new stock data or strategies are added.

Each run saves config, source hashes, seed, per-strategy full scenario metrics, individual random trial metrics and final completion marker. Results from synthetic tests are not performance evidence. No orders or investment advice.
