# Core reconstruction and parity runbook

This is the frozen v7/v8 common34 experiment, not a new strategy search. Do not
bypass SEC access controls. Use a permitted environment and a genuine SEC
requester contact. Results of the run on `core34-v2` are in
[LEGACY_REPLICATION.md](../research/independent-audit/LEGACY_REPLICATION.md).

1. Install requirements and run tests.
2. Collect market-only data as a separate immutable snapshot (36 price series,
   three historical membership/exit files, FF5/FF12 SIC archives). This does
   not download the full upstream multi-million-row price archive, which the
   common34 parity engine does not read.
3. Seed a core acquisition from the market snapshot. SEC facts and submissions
   are acquired separately; completed files survive a transient failure.
4. Normalize, validate, run frozen candidates and compare with checkpoints.

`--end-exclusive` is required and is the day after END, the last session of the snapshot.

```sh
pip install -r requirements-data.txt
python -m unittest discover -s tests -v
python -m ingestion.core --snapshot market34-v2 --profile market --end-exclusive 2026-12-10 --accept-source-terms
export SEC_USER_AGENT="Your research organization actual-contact@example.org"
python -m ingestion.core --snapshot core34-v2 --profile core --seed-market market34-v2 --end-exclusive 2026-12-10 --accept-source-terms
python -m ingestion.normalize --raw data/raw/core34-v2 --out data/normalized/core34-v2
python -m ingestion.validate --snapshot data/normalized/core34-v2 --report data/validation/core34-v2.json
python -m ingestion.source_manifest --snapshot core34-v2 --out results/independent-audit/sources/core34-v2.json
python -m backtesting.run --dataset core34-v2 --periods protocol --out data/runs/legacy-core34-v2
python -m validation.parity --run data/runs/legacy-core34-v2/run.json --out results/independent-audit/legacy/core34-v2.json
```

Review provider rights before running. Replace the illustrative contact.
If acquisition fails, retry the same command in the authorized environment
with the same snapshot/profile/seed. Staging data stays under data/staging;
a completed raw snapshot is never modified. The staging lock prevents
concurrent writers. A stale lock may be removed manually only after confirming
no process remains. Any unmanifested complete file left by an interrupted
atomic transition requires manual review/removal before resuming; never
silently adopt it. No retry on HTTP 401/403. No restricted data in Git.

The comparison uses frozen tolerances 0.05 pp CAGR, 0.10 pp max drawdown,
0.01 Sharpe and 0.5% relative NAV. Missing strategies and divergences are
reported, not silently excluded. No tuning to match historical checkpoints.
A pass indicates numerical agreement with a reported checkpoint, not proof
of correct data, freedom from bias, or independent validation. The separate
corrected engine and unseen universe remain follow-up work.
