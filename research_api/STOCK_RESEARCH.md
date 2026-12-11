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


## 6. Configurable strategy-level comparison

All eleven original strategies are shown in the native matrix. The new
normalized matrix and summary use global rank percentiles (0–100), not the
native score magnitudes or returns. S04's descriptive value is the equal mean
of its four component percentiles; S11 uses its underlying CFO growth rank.
These are explicitly not actual strategy portfolio scores. S05's native votes
remain in the native matrix; use its full-universe rank for the normalized view.

Default family-balanced profile gives seven native signal families equal weight,
splits CFO growth across S01/S03/S11, splits CFO blend across S02/S06 and sets
S04 to zero because its components are already represented. Consensus and
EqualFactors still overlap other signals. Equal-strategies and editable
individual weights are available; these are preference weights, not fitted
or validated predictive weights. A missing positive-weight strategy makes
the total unavailable. Zero-weight methods may be missing without blocking it.
Each contribution is normalized weight times percentile; the sum is the
final descriptive score. Only explicitly requested companies are compared.

Existing v1 caches are supported. Tie-aware percentiles are reconstructed
from the full cached universe where complete; otherwise ordinal fallback is
explicit. Newly built caches include average tie rank. A report regenerated
from the same cache includes all strategy values and the default summary.

API accepts optional strategy_weights object with exactly S01–S11 numeric,
finite nonnegative weights, at least one positive, <= 1000000 each. CLI compare
accepts --strategy-weights with the same JSON object. The HTML/dashboard
controls update immediately in-browser; export a new JSON with the CLI/API
if persistent custom weights are needed. No new backtests or orders.


The original four five-factor weight profiles and stability are displayed
separately from the eleven-strategy summary. RWC01/02 share the equal profile;
RWC03/04 share balanced. RWC04's historical additional stability condition
does not create another company score. The browser exposes the edited weight
configuration as copyable JSON for CLI/API reuse. It does not silently persist
or activate a trading rule.


## 7. Strategy descriptions and evidence-aware review

Every strategy has an objective, calculation, limitations and analytical role
in the JSON contract and expandable descriptions next to its weight input.
Historical evidence is loaded from the original audit summary, checked against
the cache audit hash when present; absent or mismatched evidence is explicitly
unavailable. The evidence table sorts by the original research-potential rubric,
not return or prediction confidence. Excess is versus the equal-weight
comparator in U_PIT, not SPY.

An optional fundamental_review preset assigns S07 25%, S08 25%, S09 20%,
S02 20%, S01 10% and all remaining strategies zero. This is a subjective
analytical preference, not optimized or validated. The default family-balanced
profile remains unchanged. Portfolio-only features and exact duplicate signals
remain visible but do not receive additional weight in this optional profile.
Existing v1 caches work without regeneration.
