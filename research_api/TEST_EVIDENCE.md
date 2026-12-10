# PR7 verification (2026-12-10)

Code commit: `3b1ca4ae5db5e4da7d371eb4336442f840506a1b`. Python virtual environment with DuckDB 1.4.3.
Executed `python -m unittest discover -s tests -v`: **35 tests passed** (29 existing + 6 new; 3.310s).
New tests cover bounded request validation, idempotency, cancellation and atomic job claim, all four worker command modes using a mock subprocess, sealed-artifact tampering, changed dataset rejection, comparable-run checks, and real loopback HTTP authentication and job lifecycle with mocked engine output.

## Actual subprocess integration

A separate smoke test used reconstructed historical SPY and QQQ prices, 9,010 rows from 2009-01-02 through 2026-11-30. Partial normalization and validation passed with warnings, zero errors. An operator-local registry pinned the three manifest/report SHA-256 values; this was a local test configuration, not a rights certification.

Actual sequence:
- Start loopback HTTP server in a Python virtual environment.
- GET /v1/datasets returned 200 and the benchmark dataset ready.
- POST /v1/jobs (kind=benchmark, dataset=api-bench-v1, default 2013–2025) returned 202, job queued.
- Execute `python -m research_api.worker --registry data/api/registry.json --once` in a separate process. Exit 0; actual benchmark CLI subprocess ran (not mocked).
- GET job returned state succeeded; GET result returned 200, evidence benchmark_only, 3,270 sessions.

| Metric | SPY | QQQ |
|---|---:|---:|
| Final NAV (USD) | 58420.542543 | 101880.222215 |
| CAGR (%) | 14.549853635 | 19.558962759 |
| Maximum drawdown (%) | -33.717275321 | -35.118725361 |
| Sharpe | 0.888843585 | 0.963268436 |

Both CAGR and drawdown agree with original reported benchmarks to two decimals. Full machine-readable evidence: `results/api-benchmark-2026-12-10.json`.

Reproduce: use ingestion/download.py with source yahoo, symbols SPY QQQ, start 2009-01-01 and end-exclusive 2026-12-01; normalize and validate partial. Register the snapshot as benchmark with actual hashes and approved internal use, start server, submit kind benchmark, run the worker and query status/result as described in INTEGRATION.md. Data remained temporary and no licensed raw market files were committed. The other three engine types were exercised at the API boundary via mocks; existing synthetic engine tests passed. No actual historical stock-candidate, robustness or independent validation results were produced. No remote deployment, Fin Lab code changes, MCP registration or broker orders. The SEC blocker remains.
