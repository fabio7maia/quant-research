# Independent validation protocol v1

The original common34 parity and robustness engines remain unchanged. This
increment adds a separate research execution model and an explicit historical
data contract. It does **not** turn the current common34 snapshot into an
independent sample. No provider has yet supplied a complete conforming
historical snapshot. The SEC blocker and candidate parity remain unresolved.

## Curated local input

Place a separately licensed, independently curated snapshot under
`data/independent/<snapshot-id>/`. Use permanent security IDs (not current
tickers or CIKs as share-class IDs); SPY and QQQ are reserved benchmark labels.
Every historical constituent, including delisted securities, must be
represented, even when some facts or price history are missing. Do not select
the universe based on which companies have complete data.

The manifest must have schema_version "independent-v1", price_basis
"total_return_units_usd", kind "curated_historical" or "synthetic", snapshot_id,
source_audit object containing nonempty identity, membership, sectors,
fundamentals, prices, terminal_events and prior_exposure provenance notes,
and artifacts array with path, bytes, sha256 for all seven Parquet files.
The curator must review source terms, coverage, historical identities and
all prior research exposure; passing the mechanical checks is not proof.

| File | Columns (DATE fields are calendar dates) |
|---|---|
| sessions.parquet | session_date DATE; authoritative US exchange calendar, including warmup |
| securities.parquet | security_id VARCHAR, prior_research BOOLEAN; no unknown exposure allowed |
| membership_events.parquet | security_id, effective_date DATE, known_date DATE, active BOOLEAN; include initial states, all adds/removals |
| sector_events.parquet | security_id, effective_date DATE, known_date DATE, ff5 VARCHAR, ff12 VARCHAR |
| fundamental_facts.parquet | security_id, tag VARCHAR, form VARCHAR, period_start DATE nullable, period_end DATE, available_date DATE, value DOUBLE; USD facts using existing tag mappings, accession/source provenance retained by curator |
| prices.parquet | security_id, session_date DATE, total_return_close DOUBLE; strictly positive, same total-return-unit basis throughout, includes SPY/QQQ |
| trading_events.parquet | security_id, session_date DATE, kind VARCHAR ("HALT" or "SETTLEMENT"), settlement_value DOUBLE nullable |

Historical membership and classification changes need both effective and
publicly known dates; no current SIC fallback. Same-effective-date revisions
must be resolved by a reviewed source adapter before import (ambiguous records
are rejected). For fundamentals use actual first public availability, not
fiscal-period end or a later download date. Date-only inputs use a conservative
strictly-before-signal cutoff. Terminal settlement is the **cash value per
same total-return unit** on the settlement session, including any documented
delisting proceeds; zero only when evidenced. A halt is explicit and its
settlement value must be null. No price after settlement. Missing held quotes
without a halt or settlement abort the run. Missing source data must never
be turned into a fictional loss or sale. Source adapter, timestamp-level
filing data and true raw-share/corporate-action execution remain future work.

## Freeze then execute

```sh
python -m validation.independent freeze --dataset data/independent/curated-v1 \
  --out data/plans/independent-v1.json
python -m validation.independent run --dataset data/independent/curated-v1 \
  --plan data/plans/independent-v1.json --out data/runs/independent-v1
```

The freeze command reads the security ledger and checks snapshot hashes, not
prices or returns. It uses a fixed hash bucket (40% of reviewed unexposed IDs)
and seed 20261210; remaining IDs are development. No balancing on returns
or data availability. Prior-exposure flags must include the named cohorts,
all names inspected in earlier factor experiments, and any other known
exposure. Broad historical market experiments may make a truly unseen
universe impossible; disclose this, do not mislabel it. The generated plan is
recomputed before execution. Preserve the plan hash before first performance
inspection. Fresh chronological data after the research cutoff is needed for
a genuinely prospective holdout.

Default rolling folds: three preceding calendar years on development IDs,
then one nonoverlapping calendar year on holdout IDs, 2016–2025. Capital is
reset each window. No fitting, adaptive weights or winner selection; training
windows are diagnostics, not optimization. Five fixed candidates (S01–S05),
SPY, QQQ and eligible-universe equal weight. At each signal require >=80%
complete factor/sector/signal-price coverage of active cohort and >=5
eligible names; fail closed rather than shrink the denominator. Eligibility
does not inspect execution-day prices. A halted or terminal target is not
replaced; its allocation stays in cash. Historical membership exits are
sold at the next available close after known by the previous session.
Halted holdings stay locked until trading resumes or documented settlement.
Fees exactly equal 0.1% of traded economic notional; solve post-fee weights
by monotone bisection. Terminal cash settlements have no assumed trading fee.
Cash receives no yield; no leverage, taxes, FX, market-impact or final
liquidation. Total-return units are not raw shares or executable broker
quotes; corporate actions/terminal values depend on source quality.

## Inference and reporting

One primary family: S01–S05 vs SPY. For each fixed candidate, concatenate
paired daily log relative returns across nonoverlapping test folds (including
entry fees), resample 21-session circular blocks independently within each
fold, center the aggregate at the observed mean under the null, 5,000
replicates with deterministic seeds. One-sided approximate p-values for
positive mean log excess are adjusted by Holm over the five hypotheses.
QQQ and equal weight remain descriptive controls. This does not account
for the original search over many strategies, nonstationarity or selection
of historical dates. Do not infer future alpha or a production readiness
decision from p-values. Report all candidates and coverage/failures.
All raw artifacts, plans and individual NAV paths stay local. The completed
marker is produced only after every fold succeeds. No live or paper orders.
