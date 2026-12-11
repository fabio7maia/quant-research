# Independent audit: findings

Phase 1 of [the audit plan](../../docs/plans/independent-quantitative-audit.md). No backtest was run,
no stock return was inspected and no data was fetched to write this file. Every number quoted from
the dossier is a reported, unreplicated checkpoint.

Severity: **P0** invalidates or materially inflates the headline conclusion; **P1** material bias or
blocks a required deliverable; **P2** correctness or completeness issue of limited or unknown size;
**P3** hygiene or documentation.

Status: **confirmed** (code or document read, or local file checked), **partly confirmed** (the code
fact holds, part of the claim rests on something not re-checked here), **suspected** (to verify).

"Impact hypothesis" is what we expect the problem to do. It is not measured. The phase column says
where it is fixed, measured or reported.

Line numbers are those of the tree at commit `0e60f54`. "Dossier" is
`research/Fin_Lab_Dossier_Replicacao_Independente.md`.

## Summary

The "Status" column below says how well the finding was confirmed in Phase 1. Whether it is fixed today
is in [Resolution after Phase 11](#resolution-after-phase-11).

| ID | Sev | Status | Short title | Phase |
|---|---|---|---|---|
| F01 | P0 | confirmed | 34-name cohort carries survivorship and availability bias | 5, 7, 11 |
| F02 | P0 | confirmed | Headline strategies are the best of many tries, with no correction | 9, 10 |
| F03 | P1 | confirmed | Facts filed on the signal date are used | 3, 5, 7 |
| F04 | P1 | confirmed | Selection looks at the execution day | 7 |
| F05 | P1 | confirmed | Current SIC codes used for the whole history | 4, 7 |
| F06 | P1 | confirmed | No security master; identity comes from today's tickers | 4 |
| F07 | P1 | confirmed | No stock strategy has been run on real data by this code | 2, 3 |
| F08 | P1 | confirmed | End date and start year are hard-coded | 2, 3, 8 |
| F09 | P1 | partly confirmed | S09 (QARP4) is not implemented | 6 |
| F10 | P1 | partly confirmed | Normalisation writes every SEC fact to a temporary file | 2 |
| F11 | P2 | partly confirmed | Feature code will not scale to the full universe | 5 |
| F12 | P2 | confirmed | S08 checkpoint uses older eligibility rules than the code | 3 |
| F13 | P2 | confirmed | PO2, PO3 and PO4 are missing | 10 |
| F14 | P2 | confirmed | Robustness suite is narrower than needed | 9 |
| F15 | P2 | confirmed | Independent protocol aborts on low coverage and tests only S01-S05 | 5, 10 |
| F16 | P2 | confirmed | No CI; `pnpm test` runs no test at all | 11 |
| F17 | P2 | suspected | Spin-offs may be mishandled in adjusted prices | 4, 7 |
| F18 | P2 | partly confirmed | A lower-priority tag filed later replaces a higher-priority one | 3, 5 |
| F19 | P2 | confirmed | Legacy fee sizing is approximate | 7 |
| F20 | P2 | confirmed | Adjusted close is used as the trade price | 11 |
| F21 | P2 | confirmed | Legacy exits ignore documented exit gaps | 5 |
| F22 | P1 | confirmed | No period is a clean holdout | 1, 8 |
| F23 | P3 | confirmed | Annual and quarterly durations are counted differently | 3 |
| F24 | P3 | confirmed | `candidates.json` has `leverage: 0` and misses S08 and S09 | 1 |
| F25 | P3 | partly confirmed | Source data changes over time; snapshots cannot be recreated | 2, 3 |
| F26 | info | confirmed | SPY and QQQ benchmark runs match the reported NAV | 3 |
| F27 | P2 | confirmed | The CFO tag list misses the continuing-operations tag | 5, 8, 11 |

## Findings

### F01 (P0, confirmed): the 34-name cohort is biased by construction

- Evidence: identity comes from the current SEC ticker file (`factors/engine.py:149-151`); an
  unmapped ticker is an error (`ingestion/normalize.py:182-185`). Dossier line 465: the 34 are the
  names, among the first 50 that SEC could identify in hash order, that had operating data filed
  before 2013-01-01. Dossier line 378 states the same filter for the 150-name sample.
- Local check, repeated in Phase 1 on the planner's copy of `membership_intervals.parquet`
  (sha256 `bcf51260bc24cba1be9fe436ee86f10867587bdb69ce251f3060d63db64354aa`, not committed):
  500 members on 2013-01-02; after removing the 61 original names and ordering by the dossier hash,
  all 34 cohort names appear in order between positions 0 and 69 (zero-based). All 10 labels with a
  `-YYYYMM` suffix (dead issuers) in positions 0-59 are absent, among them NYX-201311, SNDK-201605
  and CA-201811. CI (position 2), SCHW (35), RF (47), STT (49), BLK (56) and ALL (58) are absent.
- Correction to the plan: it is not true that financial companies are absent from the cohort. GL,
  AON, BEN and WY are in it. Only the banks, brokers and insurers listed above were checked.
- Every cohort name still had a Yahoo price series to 2026-11-30
  (`results/market-reconstruction-2026-12-10.json:17`), although several have left the index.
- The check shows the pattern, not the reason for each absence. Phase 5 records the reason per name.
- Impact hypothesis: raises reported returns for the strategies and for the equal-weight control.
  The effect on the excess over equal weight is unknown.

### F02 (P0, confirmed): selection from many configurations, no correction

- Evidence: 144 configurations (dossier line 729). S01 and S02 have the two highest CAGR of the
  5-position frequency table (dossier lines 743-746). Calendar phases (lines 787-793): Jan/Jul gives
  20.49% for S01 against a mean of 17.06% over six phases. All four semiannual winners lost money in
  2026 January to November (lines 759-762, 795).
- Code: `validation/robustness.py` has no multiple-testing correction. The only correction is Holm
  over five candidates against SPY (`validation/independent.py:65-72`, `:137-139`).
- Correction to the plan: it cited `validation/independent.py:304-311`; the file has 175 lines and
  the right lines are those above.
- Impact hypothesis: the headline CAGR of S01 and S02 is biased upwards, possibly by several points.

### F03 (P1, confirmed): same-day filings are used

- Evidence: `factors/engine.py:39` (`if filed>date: break`), where `date` is the signal date
  (`factors/engine.py:83`, `:190`). SEC `filed` is a date, so a filing published after the close is
  treated as known at that close. The corrected path already uses a strict cut
  (`validation/pit_data.py:170`).
- Impact hypothesis: small; it only matters for filings on the signal day itself. Kept in legacy.

### F04 (P1, confirmed): selection looks at the execution day

- Evidence: `factors/engine.py:190-192` requires a price and no halt on the execution day;
  `backtesting/engine.py:32` filters the target weights by execution-day membership.
- Impact hypothesis: small on a cohort with no missing quotes; can matter on the full universe.

### F05 (P1, confirmed): current SIC codes for all of history

- Evidence: `factors/engine.py:24-25` (frozen list), used for FF5 and FF12 groups at `:176-178`.
  This drives the PO5 sector cap and the sector-relative ranks.
- Impact hypothesis: changes holdings of S01, S02, S03 and S07 for reclassified firms; sign unknown.

### F06 (P1, confirmed): no security master

- Evidence: `factors/engine.py:149-151`; `ingestion/core.py:35-43` and `:155-158` (the SEC jobs are
  built from the current `company_tickers.json`, and a missing ticker raises);
  `ingestion/normalize.py:182-185`. Delisted and renamed issuers cannot be mapped.
- Correction to the plan: it cited `ingestion/core.py:125-133`, which is the seed-copy code.
- Impact hypothesis: blocks any survivorship-free test until Phase 4.

### F07 (P1, confirmed): no stock strategy has been run on real data here

- Evidence: `results/parity-benchmark-2026-12-10.json:37` ("No stock candidates were run", SEC HTTP
  403); `results/market-reconstruction-2026-12-10.json:30` ("No strategy backtest was run").
- The dossier reports runs from earlier sessions whose data and scripts were not kept (dossier
  line 35). Every S01-S11 number is an unverified checkpoint.

### F08 (P1, confirmed): hard-coded date range

- Evidence: `ingestion/core.py:28` (`period2` fixed at 2026-12-01); `ingestion/download.py:30`
  (same default); `ingestion/validate.py:41` (requires coverage to 2026-11-30);
  `validation/robustness.py:29` (2026 window ends 2026-11-30); `backtesting/run.py:22` (rejects a
  start before 2013).
- Correction to the plan: it cited `ingestion/core.py:118` and `backtesting/run.py:117`; the right
  lines are `core.py:28` and `run.py:22`.

### F09 (P1, partly confirmed): S09 is not implemented

- Evidence: `strategies/ranking.py:6-19` has no S09; `backtesting/PARITY.md:13` says so. Market cap,
  debt, earnings yield and growth are not computed (`factors/engine.py:15-23` has no such tags).
- Not verified: the hash sample uses membership labels, and some labels are now renamed or suffixed.
  The 150 names drawn today may differ from the original ones. The original list was not kept.

### F10 (P1, partly confirmed): normalisation stages every SEC fact

- Evidence: `ingestion/normalize.py:98-113` yields all taxonomies, tags and units;
  `:148-165` writes them all to an uncompressed NDJSON file before `COPY`; `:204` is the SEC input.
- Not verified: the size for about 780 companies. "Several GB" is an estimate that breaks the disk
  budget if true.

### F11 (P2, partly confirmed): feature code will not scale

- Evidence: `factors/engine.py:36-44` (`asof` rescans every record up to the date), `:54-68`
  (`quarters` loops over all observations inside a loop), `:190` (one `feature` call per ticker and
  month).
- Not verified: the run time on about 500 names. No timing was measured.

### F12 (P2, confirmed): eligibility profile differs for S08

- Evidence: `factors/engine.py:120` requires the six factors and volatility for every strategy.
  The S08 checkpoint comes from v6 (dossier line 674), whose eligibility (line 658) has no
  volatility rule; v7 adds it (line 726).
- Note: S07 and the other models present in both v6 and v7 report the same CAGR in both (for S07,
  16.57 at lines 675 and 735). This suggests the volatility rule rarely or never changes who is
  eligible. The plan's remark about a separate v6 figure for S07 has no effect.
- Impact hypothesis: negligible. To be measured in Phase 3.

### F13 (P2, confirmed): PO2, PO3 and PO4 are missing

- Evidence: `strategies/ranking.py:34-51` implements PO1, PO5 and PO6 and rejects anything else
  (`:50`). The 144-configuration search cannot be rerun for selection-bias tests.
- Correction to the plan: it cited `strategies/ranking.py:230-247`; the file has 51 lines.

### F14 (P2, confirmed): robustness suite is narrow

- Evidence: `validation/robustness.py:206` (100 random trials by default), `:103-116` (percentile of
  CAGR only), `:160-173` (size, calendar and random sweeps skip the S04 and S11 ensembles),
  `:135-150` (contributor exclusion keeps the original percentiles; documented, one variant only).

### F15 (P2, confirmed): independent protocol is too narrow

- Evidence: `validation/pit_data.py:175-176` aborts when fewer than 80% of active names are
  eligible; `validation/independent.py:21` covers S01-S05, `:23` tests against SPY only, `:43`
  allows no year after 2025.
- Correction to the plan: it cited `validation/independent.py:260-266` and `:282`.
- Impact hypothesis: with banks and others lacking `OperatingIncomeLoss`, a full S&P 500 universe
  would abort. The share of such names has not been measured.

### F16 (P2, confirmed): tests are not guarded

- Evidence: there is no `.github/workflows/`. The root `test` script is `turbo run test` (`package.json:15`), and the
  only workspace package (`packages/config`) has no `test` script, so `pnpm test` runs zero tasks.
  The 39 Python tests run only by hand.
- Correction to the plan: it said `pnpm test` runs the TypeScript packages; it runs nothing.
- A CI workflow is out of scope and is proposed as follow-up.

### F17 (P2, suspected): spin-offs and special distributions

- Evidence: dossier line 992 asks to audit GE, MMM, BBWI and WY. Adjusted closes from Yahoo may
  treat spin-offs differently from sp500-data. No price was compared. Verify in Phase 4.
- Phase 4 comparison ([DATA_COVERAGE.md](DATA_COVERAGE.md) section 2): the two sources differ by more
  than 0.5 pp only on spin-off dates. Which one is right is not settled, so the status stays
  "suspected".

### F18 (P2, partly confirmed): tag priority is lost across filings

- Evidence: `factors/engine.py:41-43` keys facts by `(start, end)` across tags and prefers the later
  filing date; tag priority only breaks ties on the same date. So a later filing that reports the
  period only under `ProfitLoss` (includes non-controlling interests) replaces `NetIncomeLoss`.
- This matches the dossier wording (line 386), so it is not a legacy bug.
- Not verified: how often it happens.

### F19 (P2, confirmed): approximate fee sizing

- Evidence: `backtesting/engine.py:36-48`. By design, as in the dossier (line 461). The exact solver
  is `backtesting/corrected.py:10-27`.
- Correction to the plan: it cited `backtesting/corrected.py:171-188`; the file has 101 lines.

### F20 (P2, confirmed): adjusted close as trade price

- Evidence: `backtesting/engine.py:1-5`, `:45-48`. Holdings are total-return units: no raw fills,
  dividend cash or taxes. Documented approximation, kept in both engines.

### F21 (P2, confirmed): legacy exits ignore `exit_gaps.csv`

- Evidence: `backtesting/engine.py:20-26` sells on membership exit only when a quote exists;
  `factors/engine.py:160-164` never loads exit gaps.
- The dossier reports no missing quote while holding (line 663), so no cohort effect is expected.
  It matters for the full universe and is handled in the corrected engine.

### F22 (P1, confirmed): no clean holdout

- Evidence: dossier lines 916 and 994 (2013-2025 and January to November 2026 were examined many
  times); line 937 and line 19 show 2026 results used to highlight S05. All results on these periods
  are labelled "already studied".

### F23 (P3, confirmed): inconsistent duration convention

- Evidence: `factors/engine.py:49` uses `end - start` days; `:58` uses `end - start + 1`. Kept for
  parity and tested as interpretation variant V3.

### F24 (P3, confirmed): `candidates.json` is wrong

- Evidence: `strategies/candidates.json` has `"leverage": 0`, while the dossier means gross exposure
  up to 100% of NAV, that is 1.0 (lines 1085, 1123); S08 and S09 are missing. The file is shown by
  the research API and dashboard (`research_api/server.py:42-44`) but drives no calculation
  (`backtesting/PARITY.md:13`). Fixed in Phase 1.

### F25 (P3, partly confirmed): data vintage

- Confirmed in the local membership file: CAG's interval ends 2026-06-30, and 503 intervals are open.
- Not re-checked here (planner read the provider README): sp500-data refreshes nightly and changed
  its `adj_close` convention on 2026-10-16.
- Impact hypothesis: rebuilt snapshots cannot equal the lost originals. Only checksums make a rerun
  reproducible, and some divergence may stay unexplained.

### F26 (info, confirmed): benchmarks reproduce

- Evidence: `results/parity-benchmark-2026-12-10.json:20-32`, 2013-2025: SPY 58,420.55 against a reported
  58,420.54; QQQ 101,880.23 against 101,880.20. CAGR, drawdown and Sharpe conventions and the Yahoo
  calendar work for benchmarks.
- Correction to the plan: "to the cent" is slightly strong; the differences are about USD 0.01 and
  0.03.
- This says nothing about the stock strategies.

## Update after Phase 3

The text above is kept as written in Phase 1. Evidence from the legacy replication on `core34-v2`
(details in [LEGACY_REPLICATION.md](LEGACY_REPLICATION.md)):

- **F07 closed for the legacy track:** S01-S08, S10, S11 and the controls have been run on real,
  reconstructed data and reproduce the reported figures. S09 is still to be run (Phase 6).
- **F12:** no effect. v6 and v7 eligibility give identical results for S07 and S08 (variant V9).
- **F18:** a lower-priority tag filed later overrides a different earlier value in 59 of 4,196 net
  income periods, 46 of 3,806 revenue periods and 336 of 2,489 cash periods. The per-tag rule would
  move S10 by -0.56 pp of CAGR, S04 by -0.12 pp and S05 by +0.11 pp; the reported figures match the
  rule in the code.
- **F23:** no effect on this cohort (variant V3).
- **F26:** confirmed again on the new snapshot.
- **New, data quality (P3):** two SEC facts are dated after their own filing date. They are
  quarantined and reported; no legacy result depends on them.

## Added in Phase 5

### F27 (P2, confirmed): operating cash flow is read from one tag only

`factors/engine.py` (`TAGS["cfo"]`) reads `NetCashProvidedByUsedInOperatingActivities`, as the
dossier lists it. Many filers reported
`NetCashProvidedByUsedInOperatingActivitiesContinuingOperations` for several years (about 2010 to
2018). On the S&P 500 universe this removes names from CashQuality and CFOGrowth, so from
eligibility: on the July 2016 signal 268 of 501 members lack one of the two factors and 180 of them
filed the other tag in the previous 200 days (counts in [DATA_COVERAGE.md](DATA_COVERAGE.md) section
4.3). It does not change the legacy results on the 34 names. The corrected engine keeps the frozen
formulas. Protocol v3 (frozen before any universe result) adds the tag as a per-period fallback in
the corrected engine only: v7 eligibility on R goes from 51.1% to 61.1% of member-dates
([DATA_COVERAGE.md](DATA_COVERAGE.md) section 5).

## Update after Phase 6

- **F09 closed for the legacy track:** S09 and its controls are implemented (`strategies/qarp.py`,
  `validation/qarp_replication.py`) and run on the 150-name sample. S09 is **not reproduced** under the
  frozen rule: CAGR 15.20% against 16.21% (-1.014 pp, bound 1 pp), drawdown -35.11% as reported. See
  [LEGACY_REPLICATION.md](LEGACY_REPLICATION.md).

## Resolution after Phase 11

"Fixed" refers to this repository's corrected engine or tooling. A flaw of the original research design
stays a flaw of the original results.

| ID | State | Where or why |
|---|---|---|
| F01 | fixed in corrected, measured | U_PIT universe; company selection is the largest cause (ATTRIBUTION.md) |
| F02 | measured, cannot be fixed afterwards | Reality Check, SPA, Holm and deflated Sharpe (INFERENCE.md) |
| F03, F04, F05, F19, F21 | fixed in corrected, kept in legacy | `backtesting/corrected.py`, `validation/pit_data.py` |
| F06 | fixed, with gaps | security master and successor links; some labels stay unidentified (DATA_COVERAGE.md) |
| F07 | closed | all strategies run on reconstructed data; S09 not reproduced |
| F08 | fixed for the audit paths | the older `validation/robustness.py` keeps a 2026 window ending 2026-11-30 and `backtesting.run` still rejects a start before 2013 |
| F09 | closed | `strategies/qarp.py` |
| F10, F11 | fixed | tag allowlist and per-company normalisation; factor panel |
| F12 | resolved, no effect | protocol v2 keeps v6 for S08 |
| F13 | fixed | PO2, PO3 and PO4 implemented; 95 checkpoint rows within tolerance, 2 reported only |
| F14 | fixed | `validation/robustness_audit.py` |
| F15 | fixed | no abort on low coverage; S01-S11 tested against matched equal weight in `validation/inference_run.py`; `validation/independent.py` itself still covers S01-S05 against SPY |
| F16 | open | no CI; follow-up proposed |
| F17 | open, suspected | sources differ only on spin-off dates; which one is right is not established |
| F18 | quantified, rule unchanged | matches the dossier wording |
| F20 | not fixed | documented approximation in both engines |
| F22 | cannot be fixed | only future data is a holdout (`frozen/prospective-v1.json`) |
| F23 | unchanged, no effect | variant V3 |
| F24 | fixed | `strategies/candidates.json` |
| F25 | mitigated | checksums per snapshot; the originals cannot be recreated |
| F26 | confirmed | information only |
| F27 | fixed in corrected, with a limitation | cash flow fallback of protocol v3; 900 of 4,202 fallback periods also report discontinued cash flow |
