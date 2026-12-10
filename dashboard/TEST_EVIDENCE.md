# PR8 verification — 2026-12-10

Code commit: b955ae373376efad81da67c8fb644dae8f4205ee. Python virtual environment with DuckDB 1.4.3.
Executed 39 regression tests (35 previous + 4 additional), all passed.
Node syntax check of app.js passed.

Real browser smoke: headless Google Chrome via Playwright, desktop 1440x1000 and mobile 390x844. Authenticated dashboard accessed via local HTTP. Dataset quality detail loaded. Experiment was submitted through the actual browser form (HTTP 202); a separate real worker process ran the benchmark command and job succeeded. Browser opened the result and rendered two SVG charts (NAV and drawdown). Zero page errors on the completed test. Mobile document width 390px at viewport 390px; theme toggle set dark. Screenshots were captured in the isolated test environment; no manual visual review or screenshot publication is claimed. First test harness used a string-based wait predicate that conflicted with the strict CSP; replacing it with locator assertions passed without weakening security.

Dataset dashboard-bench-v1: 9,010 price rows, 2009-01-02 through 2026-11-30, partial validation passed with warnings, zero errors. 3,270 sessions for the 2013–2025 experiment. Both daily curves returned 3,270 points and matched max drawdown in the metrics. The data were temporary; no restricted raw inputs were committed. Actual stock candidate validation remains blocked by missing fundamentals and independent historical source. Other modes were covered using synthetic or mocked tests, not real empirical experiments. No external deployment or Fin Lab/MCP integration.

| Metric | SPY | QQQ |
|---|---:|---:|
| Final NAV | 58420.554099 | 101880.235163 |
| CAGR (%) | 14.54985538 | 19.55896393 |
| Max drawdown (%) | -33.71727036 | -35.11872263 |
| Sharpe | 0.88884394 | 0.96326859 |

See results/dashboard-benchmark-2026-12-10.json for fingerprints and evidence.
