# Run the final RWC experiment locally

From the repository root, on research/weighted-consensus, use the existing virtual
environment and local data from Phase 2. No network download or SEC email is needed.
The runner creates a separate legacy-formula panel from corrected PIT v4 if missing.
Allow at least 5 GiB free; use two workers on the local machine initially.

    git switch research/weighted-consensus
    git pull --ff-only origin research/weighted-consensus
    .venv/bin/python -m unittest discover -s tests -p test_weighted_consensus.py -v
    .venv/bin/python -m validation.weighted_consensus --workers 2 --out data/runs/rwc-v1

Required local inputs: data/pit/sp500pit-v4, data/derived/security-master-v3,
data/normalized/sec-universe-v2-fd1, data/normalized/sp500-v1,
data/runs/legacy-s09/cohort.json. Do not delete the earlier panel or snapshots.
No overwrite of an existing output directory. If interrupted, inspect the error and
use a new output directory; a completely built panel is reused. If panel build was
interrupted, inspect the incomplete directory before moving it aside.

Outputs:
- run-manifest.json: code and data hashes frozen before RWC returns.
- current_rankings.json: full local ranking and historical quote date.
- coverage.json: monthly eligibility counts.
- backtests.partial.json: checkpoint of completed portfolio windows.
- portfolio_summary.json: primary decision, fees, exclusion, random controls, inference.
- cohorts.json: descriptive forward returns and risk buckets.
- summary.json: completion marker with aggregate metrics and decision.
- primary/: daily NAV, holdings and trades, kept local.

Return summary.json and cohorts.json for review; do not commit raw provider data.
If the run fails, return the actual traceback. No GO from this initial run alone.
Phase 2 STOP remains unchanged. This first implementation deliberately does not
claim full overlapping-horizon inference, the twelve data sensitivity variants
or ETF look-through exposure. See frozen protocol for conditions.
