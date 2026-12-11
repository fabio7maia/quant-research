# Quant Research

Public research repository for reproducible quantitative finance experiments. This is exploratory research, not a validated investment strategy or trading service.

## Start here

- [Research archive](research/README.md): full dossier, independent review prompt and prior experiments.
- [Data source catalog](DATA_SOURCES.md) and [data-rights policy](DATA_LICENSES.md).
- [Rebuild and validate datasets](datasets/RECONSTRUCTION.md): local snapshot pipeline, Parquet schemas and quality gates.
- [Strategy candidates](strategies/candidates.json) and [reported checkpoints](results/reported-checkpoints.csv): historical research targets, not independently replicated results.
- [Independent validation protocol](validation/README.md).

## Independent audit

An [independent audit](research/independent-audit/README.md) rebuilt the data, reran the original rules and
tested them on every S&P 500 member at each date. Original figures reproduce for ten of eleven strategies;
under the corrected rules six are refuted and five inconclusive, and none is supported
([verdicts and scores](results/independent-audit/summary.json)). Nothing is validated.

## Dataset pipeline

Python 3.10+ and DuckDB. From the repository root:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-data.txt
python -m unittest discover -s tests -v
export SEC_USER_AGENT="Your research organization your-contact@example.org"
python -m ingestion.rebuild --snapshot common34-rebuild-001 --end-exclusive 2026-12-10 --accept-source-terms
```

Only run acquisition after reviewing provider terms. All raw and normalized data remain in ignored local data/ directories. No original full historical snapshot is preserved in Git; reconstructing a snapshot is not the same as reproducing the reported backtests. See [smoke-test evidence](datasets/SMOKE_TESTS.md). No broker orders or credentials are part of this pipeline.

## Next milestone

Read the [final audit report](research/independent-audit/REPORT.md); then follow the frozen rules on future data only
([prospective record](results/independent-audit/frozen/prospective-v1.json)). No deployment, integration or
paper trading is planned. Open follow-up: run the Python tests in CI.

## Quantitative engine (parity)

See [parity engine](backtesting/PARITY.md) for running the frozen candidate strategies and inspecting signals, fills and NAV. The benchmark-only smoke results are recorded in [results](results/parity-benchmark-2026-12-10.json); the full common34 candidate run still requires a passing core dataset.

## Resumable core replication

Follow the [core reconstruction runbook](validation/CORE_REPLICATION.md) to freeze market data separately, seed an authorized SEC acquisition, and compare the completed parity run with all frozen checkpoints. [Market reconstruction evidence](results/market-reconstruction-2026-12-10.json) records the real price/membership smoke run, not a full core snapshot.

## Robustness experiments

See [robustness suite](validation/ROBUSTNESS.md) for frozen cost, size, frequency, calendar, random-control, contributor-removal and paired block-bootstrap tests. Requires a passing core snapshot. These are exploratory tests, not independent validation.

## Independent-validation protocol

See [curated historical input and rolling validation](validation/INDEPENDENT.md). The corrected execution model, frozen disjoint cohort and Holm-adjusted inference are separate from parity. A new conforming historical dataset is required; the common34 snapshot cannot be relabeled as independent evidence.

## Private research API

See [API and Fin Lab integration contract](research_api/INTEGRATION.md). The loopback service and persistent worker expose research-only jobs and sealed results. Fin Lab MCP registration and remote deployment are separate work. No broker execution.

## Research dashboard

See [local research workspace](dashboard/README.md) for a responsive, authenticated dashboard using the private research API. The dashboard does not expose the API token or provide broker operations. Fin Lab integration and empirical stock validation remain pending.


## Stock Research (decision support)

The autonomous RWC selection/execution research is closed. The separate
[local Stock Research MVP](research_api/STOCK_RESEARCH.md) reuses the existing
PIT factor engine for user-selected company comparisons, strategy matrices,
radar, weight exploration and historical factor changes. Research only; no
orders or predicted returns. Fin Lab integration remains a separate slice.
