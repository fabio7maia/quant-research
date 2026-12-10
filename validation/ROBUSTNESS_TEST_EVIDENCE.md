# PR5 executed checks (2026-12-10)

Code commit: `e965d1e01aa32d72b493c30d39685eb5b3daaba7`. Python 3.11 / DuckDB 1.4.3.

## Regression tests

`python -m unittest discover -s tests -v`: **23 tests passed** (exit 0; 2.206s test execution).

Includes all 18 prior tests, five new statistical/portfolio helper tests, and an extension to the synthetic core integration fixture that exercises the S01 and S04 robustness suites. Synthetic inputs do not establish strategy performance.

## Real benchmark-only bootstrap smoke test

Reconstructed Yahoo SPY/QQQ price-only snapshot, 9,010 daily observations (4,505 per symbol), 2009-01-02 through 2026-11-30; partial validation passed with warnings, zero errors. Legacy engine buy-and-hold from first session in 2013 through 2025-12-31, 3,270 sessions, $10,000 initial and 0.1% initial execution cost.

| Metric | SPY | QQQ |
|---|---:|---:|
| Final NAV | 58,420.5579516 | 101,880.2286892 |
| CAGR (%) | 14.54985596 | 19.55896334 |
| Maximum drawdown (%) | -33.71725721 | -35.11872925 |

Paired circular moving-block bootstrap of QQQ relative to SPY, 5,000 replications per block length, master seed 20261210. Observed annualized geometric relative return: 4.37893827% (252-session annualization, not subtraction of CAGR). Percentile interval:

| Block (sessions) | 2.5% quantile | Median | 97.5% quantile | Fraction positive |
|---|---:|---:|---:|---:|
| 21 | 0.23999155% | 4.38509773% | 8.56578699% | 0.9820 |
| 63 | 0.20170761% | 4.37052188% | 8.56186002% | 0.9798 |

These are descriptive statistics conditional on the observed, already selected historical period. They are not a future return interval or an investment probability, not a significance test and not adjusted for multiple testing.

## Reproduce the smoke test

Download and normalize SPY and QQQ with the existing ingestion scripts (see datasets/SMOKE_TESTS.md; use 2009-01-01 to exclusive 2026-12-01), validate with partial profile. Load positive adjusted closes by symbol from the normalized daily_prices_yahoo table, build a benchmark-only data object with common sessions and no halts, run both existing benchmark strategies on the 2013–2025 window, then call `paired_bootstrap(qqq,spy,5000,k,stable_seed(20261210,"QQQ","SPY",k))` for k=21 and k=63. No original data are retained in Git; a fresh snapshot may vary.

Raw manifest SHA-256: `256db636358e33490e5d16305ec5ce26830fb7ee69f838f6a2914c0491a813cd`.
Normalized manifest SHA-256: `319adc63595b8ac1d47f49b31736f88221e29d857f2ceba4e99069bf8f61d2e3`.

No real full-core stock candidate robustness was executed. The SEC blocker from PR4 remains; a persistent, validated core snapshot is necessary. No broker orders or raw market data were published.
