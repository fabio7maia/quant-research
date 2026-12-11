# Dataset reconstruction and quality gates

## Scope

This increment creates a local, immutable-by-convention data pipeline for the last common 34-stock cohort and SPY/QQQ. It does not claim original market snapshots were recovered. It is not a backtest engine or historical security master. Review DATA_LICENSES.md and your provider agreements before any download, storage or sharing.

## Rebuild

Run from the repository root:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements-data.txt
export SEC_USER_AGENT="Your research organization your-contact@example.org"
python -m ingestion.rebuild --snapshot common34-rebuild-001 --end-exclusive 2026-12-10 --accept-source-terms
```

The downloader downloads SEC, Yahoo, historical membership/price data, Fama–French and historical index files. The command stops on acquisition, normalization or validation errors. It requires external connectivity and source permission. No credentials or raw data are written to Git. The source manifest records SHA-256, retrieval time and URLs; normalized manifest links to its hash and adds output hashes, counts and DuckDB version. Each stage refuses to overwrite an existing successful snapshot.

Individual stages can be rerun on an existing fully collected raw snapshot:

```sh
python -m ingestion.normalize --raw data/raw/common34-rebuild-001 --out data/normalized/common34-rebuild-001
python -m ingestion.validate --snapshot data/normalized/common34-rebuild-001 --report data/validation/common34-rebuild-001.json
python -m unittest discover -s tests -v
```

Use a new report filename after correcting a failed check. Never overwrite source snapshots. A partial input can be normalized with --profile partial, which is not an eligible core reconstruction. Partial downloads or unmanifested files are rejected. External snapshot IDs are not original historical inputs.

## Normalized outputs

| Table | Semantics |
|---|---|
| daily_prices_yahoo | Symbol, NY session date, provider close (split-adjusted), adjusted close, OHLCV, currency. Keep missing values. |
| corporate_actions_yahoo | Provider events if supplied; empty table does not mean no dividends/splits occurred. |
| fundamental_facts_sec | CIK, taxonomy/tag/unit, dates, accession, form, fiscal period, frame, value. No future filings filtered yet; backtest must enforce availability. |
| identity_sec_current | Current submissions SIC and ticker labels; explicitly not historical. |
| daily_prices_sp500 | Upstream schema preserved separately; never merged implicitly with Yahoo. |
| universe_membership_sp500 | Upstream start and exclusive end; null end means open interval. |
| no_trade_days_sp500 / exit_gaps_sp500 | Upstream fields preserved; review before execution. |
| historical_indices | Historical index close only; no synthetic OHLC or volume. |
| sic_industry_ranges | FF5/FF12 inclusive SIC ranges. Unmapped codes require explicit Other fallback for parity. |
| academic_monthly_returns | First monthly value-weighted block or monthly factors; decimal returns, missing sentinels null. |

The initial core uses ticker-based historical membership for parity only. Corrected validation requires stable instrument identifiers, delisting cash/returns, point-in-time sector and filing timestamps. Neither raw data permission nor an exact historical dataset is implied by a passed quality report.

## Quality gates and next work

Checks cover raw/normalized hashes and sizes, missing core inputs, duplicate symbol/session keys, invalid OHLCV, missing benchmark coverage, SEC periods and conflicting facts, and membership overlap. Benchmark coverage is checked against the original 2009–Nov 2026 window. Missing data are never forward-filled. Report includes warnings and per-symbol coverage. Corporate actions are only as complete as the acquisition request/provider payload; original parity uses adjusted close. Historical index and academic monthly tables have separate adapters; they are not silently joined to Yahoo or to the core stock cohort. Alpaca intraday remains an authorized local retrieval task; its adapter is not yet implemented.

A public GitHub release of any data requires individual rights approval; this PR only contains code, documentation and synthetic fixtures. For future releases preserve the local manifest, normalized manifest, validation report and code commit SHA together, subject to rights review.
