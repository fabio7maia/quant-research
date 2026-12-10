# Deterministic parity engine

The first executable engine deliberately reproduces the v7/v8 methodology, including known limitations. It is not a corrected or independently validated model.

After a full core reconstruction and a passing validation report:

```sh
python -m backtesting.run --dataset common34-rebuild-001 --strategy all --out data/runs/parity-001
python -m backtesting.run --dataset common34-rebuild-001 --strategy S01 --start 2026-01-01 --end 2026-11-30 --out data/runs/s01-2026
python -m unittest discover -s tests -v
```

Supported: S01–S08 (except S09), S10, S11, SPY, QQQ and eligible-universe equal weight. S04 is a four-sleeve ensemble; S11 is the six-calendar ensemble (all enter initially). S09/QARP4 uses a different universe and is not included. Candidate definitions are frozen in strategies/ranking.py; strategies/candidates.json is a documented reference, not dynamically interpreted.

Each run checks the raw and normalized manifests and artifact hashes, requires a passing core report, and writes factor signals, target weights, actual share deltas, daily NAV/cash/positions, fees and comparison metrics. The legacy fee is calculated on pre-fee target notionals; exported fills show actual scaled quantities, so notional*fee does not necessarily equal charged fee. This is intentionally preserved for parity. No raw execution price, taxes, FX, cash return or final liquidation. The same-day filing-date cutoff and requirement for an execution-day quote are known look-ahead risks. A fresh data snapshot cannot prove equality with original lost inputs.

Do not optimize parameters to match prior results. Corrections, wider universe validation, delisting returns and proper timestamp-aware availability are separate experiments. Only research; no broker connection.
