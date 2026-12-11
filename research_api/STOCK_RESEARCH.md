# Stock Research — local decision-support MVP

The autonomous RWC selection and autonomous execution directions are abandoned.
Historical research and STOP decisions are preserved. No brokerage integration,
recommendation, orders, portfolio allocation or new optimization in this module.

## 1. Build the local cache once

Review DATA_LICENSES.md and confirm authorization for local derived-data use.
Use the same existing PIT v4, cached audit panel and SEC snapshot. No download
or panel rebuild is attempted. All data stay in ignored data/ paths.

    .venv/bin/python -m unittest discover -s tests -p test_stock_research.py -v
    .venv/bin/python -u -m research_api.stock_research build --workers 2 --authorized-local-use

Cache build regenerates all monthly ranks and QARP once and includes the latest
available close. Subsequent comparisons read gzip snapshots, not the factor
engine. Manifest records data/code hashes and date-specific snapshot hashes.
Cache is immutable by convention: use a new --cache path for a different source.

## 2. Compare explicitly selected companies

    .venv/bin/python -m research_api.stock_research compare NVDA AAPL AMD AVGO --out data/stock-research/report-01

Open report.html locally. report.json is the reusable structured contract.
Use --history 60 (default) or 1–168 snapshots and up to ten tickers. A new
--out directory is required. Current snapshot members only; unavailable and
ambiguous identifiers are reported, not silently mapped. Do not commit cache
or reports. The latest data date is always visible; this is not a live feed.

## 3. What the initial slice provides

- Selected-company overview with native ranks, raw factor values, and coverage.
- All S01–S11 method definitions. S04 is four component sleeves, S11 is
  phased S01; neither gets a manufactured company-level score. S05 uses its
  original vote+rank score, not a 0–100 probability. S08 uses v6 and S09 QARP4.
- RWC five-axis radar and weight explorer with original four presets; missing
  values never substituted with zero, all ranks use original global universes.
- Monthly score and underlying factor history (not full financial statements),
  changes since preceding snapshot, risk and price performance to latest close.
- Historical independent-audit verdicts alongside each methodology.
- Standalone local HTML, no network/third-party JS. No integration into the
  existing HTTP service, dashboard navigation or Fin Lab MCP yet.

The next slice is the authenticated research API and Fin Lab BO/MCP integration,
subject to dataset entitlement and user authorization; then richer statement
history, valuation context, source freshness and coverage expansion. The
existing local Python report(cache,tickers,history_months) is the initial
integration contract, not an exposed HTTP endpoint. Never accept arbitrary
client paths or distribute the cache. Data rights and independent validation
are not certified by the cache. No active trading features.
