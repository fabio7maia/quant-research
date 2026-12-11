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
- Standalone local HTML, no network/third-party JS; private opt-in JSON endpoint.

The next slice is the Fin Lab BO/MCP integration,
subject to dataset entitlement and user authorization; then richer statement
history, valuation context, source freshness and coverage expansion. The
existing local Python report(cache,tickers,history_months) is the initial
integration contract. The private endpoint below uses the same function. Never accept arbitrary
client paths or distribute the cache. Data rights and independent validation
are not certified by the cache. No active trading features.


## 4. Private API (opt-in)

The existing bearer-authenticated loopback server can expose the derived
reports only after the operator reviews data-sharing rights and adds
`--enable-stock-research` to its normal command. Disabled by default.
The endpoint uses only data/stock-research/v1, not any client-selected path.

    POST /v1/stock-research/compare
    Authorization: Bearer <operator token>
    Content-Type: application/json

    {"tickers":["NVDA","AAPL","AMD"],"history_months":60}

Returns the same schema as report.json. Max 10 tickers, 168 snapshots,
one concurrent comparison; 503 when busy or cache absent. No job creation,
downloads, trading or selection endpoints. No new public service.
Suggested Fin Lab tool: research_compare_companies(tickers, history_months).
Fin Lab must apply its own user authorization and data entitlement checks.


## 5. Existing local dashboard

With the opt-in API running, start the existing dashboard as documented in
dashboard/README.md. Open its Stock Research link, select tickers and history,
then Analyse. The dashboard uses the existing authenticated same-origin proxy;
no bearer token is passed to the browser. The report renderer is shared with
the offline HTML export. Content security policy remains unchanged.
