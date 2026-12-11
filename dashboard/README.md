# Research dashboard

Responsive, dependency-free browser interface with system light/dark theme
and explicit manual theme toggle. Local authenticated proxy keeps the
research API token server-side. Requires Python 3.10+ and the research API.

## Run locally

Install requirements-data.txt and configure an operator-approved registry
as described in research_api/INTEGRATION.md. Start the API and worker in
separate processes. Set two distinct strong random secrets via your secret
manager: QUANT_API_TOKEN (same as API) and QUANT_DASHBOARD_PASSWORD (different).
Then run:

```sh
python -m dashboard.server --api-port 8765 --port 8766
```

Open http://127.0.0.1:8766 (not localhost), sign in using username research
and the dashboard password. Only local loopback; the browser never receives
the backend API token. Basic authentication is suitable here only on local
loopback; no public hosting, multi-tenant identity, or TLS termination is
provided. Use a supervised private deployment and proper authorization in
Fin Lab for remote use. No broker credentials, raw data exports or trading.

## Workspace

- Strategy Explorer: reported historical checkpoints, clearly unreplicated.
- Dataset Explorer: registry readiness, manifest fingerprints, quality
  status, counts and price coverage when available. Ready means authorized
  manifest pins match, not necessarily independently validated data.
- Experiment Builder: four modes, eligible datasets, bounded inputs,
  same idempotency key on retry, no orders.
- History: paginated, refresh every eight seconds, queued cancellation.
- Results: evidence labels, input pins, performance metrics, actual NAV and
  drawdown curves, historical factor ranks, robustness scenario tables,
  bootstrap intervals and independent-fold summaries.
- Comparison: two to ten selected compatible runs; the API enforces
  matching data, code, periods and fees.

New derived endpoints: GET /v1/datasets/{id},
GET /v1/jobs/{id}/curve?strategy=S01,
GET /v1/jobs/{id}/robustness?strategy=S01. Worker seals new NAV and robustness
artifacts; benchmark curve is sealed inside the summary. Old jobs lacking
detail seals still support summary access but must be rerun for charts or
robustness details. Curves expose daily NAV/drawdown, not holdings or raw
prices; the robustness endpoint excludes individual random trial data and
symbol contributions. Historical data rights must permit internal use and
sharing derived results. No synthetic results are presented as real; no
demo performance is fabricated. The API remains separate from Fin Lab/MCP;
this dashboard is a standalone local research client, not the Fin Lab UI.


## Stock Research

After building the authorized local cache, start the API with
`--enable-stock-research` and use the new Stock Research navigation link.
Compare selected companies, inspect S01–S11 native signals, factor radar,
weight presets, historical changes and risk. See
[Stock Research setup](../research_api/STOCK_RESEARCH.md). No trading or
autonomous selection. The original workspace remains available.
