# Executed dataset pipeline smoke tests

Date: 2026-12-10. Python 3.11, DuckDB 1.4.3. Tested code commit: f175258ea8a1c0dc09093ba69221ebde4f269b7f (updated academic adapters); SPY/QQQ smoke ran on its predecessor d611f3db21bd104067ac9d0b3f6eb36d5827f5a7. These were isolated runtime tests, not published data snapshots. Raw and normalized bytes are not included or retained in Git.

## Automated tests

`python -m unittest discover -s tests -v`: **7 passed** (exit 0).

- Academic and historical index adapters
- Missing core inputs rejected
- Duplicate bar detected
- Normalized artifact tampering rejected
- Partial download rejected
- Synthetic Yahoo/SEC round trip
- Raw tampering rejected

## Real-source partial tests

| Snapshot | Source | Rows normalized | Coverage | Validation |
|---|---|---:|---|---|
| smoke-spy-qqq | Yahoo SPY/QQQ | 40 price rows | 2025-01-02 to 2025-01-31; 20 sessions per series | passed_with_warnings, 0 errors |
| smoke-academic | DJA.csv | 36,863 | 1885-05-02 to 2019-12-24 | passed_with_warnings, 0 errors |
| smoke-academic | SP500.csv | 23,104 | 1927-12-30 to 2019-12-23 | same report |
| smoke-academic | Fama–French monthly portfolios and factors | 28,092 | earliest 1926-07, latest 2026-10; varies by dataset | same report |
| smoke-academic | FF5 and FF12 SIC ranges | 107 | 58 FF5, 49 FF12; unmapped codes use explicit fallback | same report |

Both real-source tests used the partial profile. The validation warnings explicitly state that partial profiles are not complete core reconstructions and that data quality does not certify redistribution rights or strategy replication. No corporate actions were returned in the benchmark smoke request; this does not certify complete action history.

## Reproduction

```sh
python -m ingestion.download --snapshot smoke-spy-qqq --source yahoo --symbols SPY QQQ --start 2025-01-01 --end-exclusive 2025-02-01 --accept-source-terms
python -m ingestion.download --snapshot smoke-academic --end-exclusive 2025-02-01 --source indices --source french --accept-source-terms
# For each snapshot:
python -m ingestion.normalize --raw data/raw/smoke-academic --out data/normalized/smoke-academic --profile partial
python -m ingestion.validate --snapshot data/normalized/smoke-academic --report data/validation/smoke-academic.json
```

Check provider terms first; later retrieval may differ. The complete common34 SEC/Yahoo/membership rebuild, full upstream price normalization, Alpaca adapter, and backtest reproduction were **not** executed or validated here.
