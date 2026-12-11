# Plan — Independent quantitative audit

- **Date:** 2026-12-11
- **Status:** Done
- **Resume prompt:** ask
- **Next step:** None. Follow-ups (CI for Python tests, prospective observation) need a new decision by the user.
- **Spec:** the user mission (independent audit, data reconstruction, legacy replication, corrected evaluation, robustness, fixes, final report), summarised in "Mission" below. The mission is scientific validity, not features.

## Mission (condensed)

Audit repo, docs, strategies, code and tests (P0–P3). Rebuild data (SEC via authorised access, prices to
the last complete session, point-in-time availability incl. restatements), document sources, coverage,
versions and checksums; never invent or redistribute data. Replicate S01–S11 (S09 on its own 150-name
universe) plus SPY, QQQ and equal-weight controls with a Legacy Engine; evaluate separately with a
Corrected Engine: 2013–2025, 2026 YTD (reset), 2026 continuous, 2013→last session, latest-session
rankings, and a broader distinct universe. Robustness with real runs (costs, N, frequency/calendar,
regimes, contributor exclusion, >=1000 random portfolios, bootstrap, walk-forward, multiple testing).
Final Markdown report under `research/independent-audit/` with verdicts and 0–100 scores. Done means
real backtests on real data with verifiable artifacts; blocks documented; negative results are valid.

## Settled decisions (from the grilling; do not reopen)

- Legacy Engine (faithful to the original rules, approximations included) and Corrected Engine stay
  separate; original rules are never changed retroactively. A legacy code change is allowed only when
  the code contradicts an unambiguous dossier rule, and it is logged as a parity bug fix.
- Divergences are explained before anything changes: attribute them with a one-change-at-a-time
  ladder (Phase 7) across data/coverage, factor formulas, availability timing, company selection,
  rebalancing/eligibility, costs, corporate actions/delisting.
- SEC access: User-Agent only from env `SEC_USER_AGENT`, supplied at runtime by the orchestrator.
  Never write any e-mail address into repo files, commits, manifests, logs or exception messages.
- Local, non-redistributed research use approved for Yahoo chart, Johnbrick123/sp500-data and
  Fama–French. Git holds only code, manifests, checksums, coverage metadata and aggregate metrics;
  trades, daily NAV, raw and derived market/fundamental data stay in gitignored `data/`. No bypassing
  access controls (no cookie/crumb scraping; stop on 401/403).
- Disk: keep >= 5 GiB free at all times (about 12 GB free at plan time); no duplicated datasets;
  Parquet + DuckDB.
- Independent universe: all S&P 500 members since 2013-01-02, including departed/delisted; coverage
  reported name by name; nothing silently dropped; verdict "inconclusive for data" when coverage is
  insufficient.
- Delivery (updated by the user during planning): work is committed directly on `develop` (PR #9
  merged; `research/audit-plan` deleted). Each phase is one or more commits, one task per commit
  (Conventional Commits). A branch + PR is optional and used only where review genuinely helps; this
  plan recommends it for Phase 7 (corrected-engine toggles touch both engines). Push only when the
  orchestrator asks. No auto-merge, no orders, no credentials.
- Research engine stays Python (deviation from the TypeScript default stack: the existing engine,
  DuckDB and the statistical work are Python; recorded here as required by AGENTS.md).
- No deployment, no Fin Lab integration, no paper trading.

## Approach

Two tracks, strictly separated:

1. **Legacy track (Pista A):** reproduce the original v6/v7/v8 (and QARP) methodology on freshly
   reconstructed data, approximations included (same-day filing date, execution-day eligibility,
   frozen current SIC, approximate fee sizing, adjusted close as price, survivor cohort). Compare with
   the frozen dossier checkpoints; investigate every divergence; never tune.
2. **Corrected track (Pista B):** same factor formulas and strategy rules, but point-in-time inputs:
   acceptance-timestamp availability, signal-date-only eligibility, historical SIC, exact fee solve,
   explicit exits/settlements, survivorship-free S&P 500 universe with a security master. Evaluated on
   universes and periods labelled as already studied vs never used.

Freeze order (non-negotiable): protocol + checkpoints (Phase 1) → source manifests committed with the
data snapshot (Phases 2, 4, 5) → first stock results (Phase 3 onward). Any later protocol change gets
a new version file (`protocol-v2.json`), a Log line with the reason, and runs under both versions are
kept.

### Conventions for every phase

- Python env (gitignored): `uv venv .venv --python 3.11 && uv pip install --python .venv/bin/python -r requirements-data.txt`.
  Run modules from the repo root with `.venv/bin/python -m ...`. Record `python --version` and
  `duckdb.__version__` in every run manifest. Add a dependency only if a phase proves it necessary
  (logged); stdlib + DuckDB + `multiprocessing` is the default.
- Local data layout (gitignored): `data/raw/<snapshot>/`, `data/normalized/<snapshot>/`,
  `data/validation/<snapshot>.json`, `data/derived/<name>/`, `data/pit/<name>/`, `data/runs/<run-id>/`.
  Raw snapshots are immutable; a correction means a new snapshot ID.
- Committed outputs: Markdown in `research/independent-audit/`; machine-readable JSON/CSV in
  `results/independent-audit/` (already excluded from Biome) with subfolders `frozen/`, `sources/`,
  `coverage/`, `legacy/`, `attribution/`, `corrected/`, `robustness/`, `inference/`.
- Every run writes `data/runs/<run-id>/run.json`: run_id, engine (`legacy`|`corrected`),
  engine_version, git commit (refuse to run on a dirty tree unless `--allow-dirty`, which marks the
  run `non_reproducible`), protocol sha256, dataset IDs and manifest sha256s, python/duckdb versions,
  window, fee, seeds, strategy specs, artifact list with sha256 (signals, decisions, fills/trades,
  daily NAV, metrics), coverage, deviations. Committed aggregates must quote the run_id and the
  run.json sha256 so any number in Git is traceable to local artifacts.
- Validation in every phase (AGENTS.md §5): `pnpm check`, `pnpm typecheck`, `pnpm test`, `pnpm build`
  and `.venv/bin/python -m unittest discover -s tests -v`. Note: `pnpm test` does not run Python tests
  (finding F16); report both. No server is added, so no `/health` check applies.
- Each phase: one or more commits on `develop` (one task, one commit); the commit that finishes a
  phase updates this plan (phase status, commit hash, Log line, Next step).

## Preliminary audit findings

Severity: **P0** invalidates or materially inflates the headline conclusion; **P1** material bias or
blocks a required deliverable; **P2** correctness/completeness issue of limited or unknown size;
**P3** hygiene/documentation. Status: confirmed (code read or data checked) / suspected (to verify).
Phase column = where it is fixed, quantified or reported.

| ID | Sev | Status | Evidence | Finding | Phase |
|---|---|---|---|---|---|
| F01 | P0 | confirmed | dossier §IV conventions and §Factor Predictive (line 465); `ingestion/normalize.py:182-185`; `factors/engine.py:149-151`; planner check on current `membership_intervals.parquet` | The 34-name cohort is the 2013 hash order filtered by the *current* SEC ticker map (dead issuers unmappable) and by OperatingIncomeLoss filed before 2013. Check: the 34 names are an ordered subsequence of hash positions 0–69 of current 2013-01-02 labels; all 10 suffixed (dead) labels in positions 0–59 (e.g. NYX-201311, SNDK-201605, CA-201811) are absent; financials (CI, SCHW, STT, BLK, ALL, RF) are also absent. Every cohort member survived to 2026: survivorship and availability bias by construction. | 5, 7, 11 |
| F02 | P0 | confirmed | dossier V.1, v7 calendar table (lines 783-793), 144-config grid (line 729) | S01/S02 are the best of 144 configurations and of 6 calendar phases (Jan/Jul 20.49% vs phase mean 17.06%; 2026 negative for all four semiannual winners). No multiple-testing correction exists in the code (`validation/robustness.py`; `validation/independent.py:304-311` covers 5 candidates vs SPY only). | 9, 10 |
| F03 | P1 | confirmed | `factors/engine.py:39` (`if filed>date: break`) | Facts filed on the signal date are used; SEC `filed` is a date, so after-close filings leak up to one day. Preserved in legacy; corrected uses acceptance time. | 3, 5, 7 |
| F04 | P1 | confirmed | `factors/engine.py:190-192`; `backtesting/engine.py:32` | Eligibility requires a price and no halt on the *execution* day and filters weights by execution-day membership: future information enters selection. | 7 |
| F05 | P1 | confirmed | `factors/engine.py:24-25` | Frozen current SIC labels drive the FF5 cap (PO5) and sector-relative ranks; not point-in-time. | 4, 7 |
| F06 | P1 | confirmed | `factors/engine.py:149`; `ingestion/core.py:125-133`; `ingestion/normalize.py:182-185` | Identity = current `company_tickers.json`; delisted/renamed issuers cannot be mapped and an unmapped ticker raises. No security master. | 4 |
| F07 | P1 | confirmed | `results/parity-benchmark-2026-12-10.json`, `results/market-reconstruction-2026-12-10.json` | No stock strategy (S01–S11) has ever been executed on real data; SEC acquisition stopped on HTTP 403. Every S01–S11 number is an unverified checkpoint. | 2, 3 |
| F08 | P1 | confirmed | `ingestion/download.py:30`; `ingestion/core.py:118`; `validation/robustness.py:29`; `backtesting/run.py:117` | Data end hard-coded (2026-12-01 exclusive / 2026-11-30); windows before 2013 rejected. Cannot reach the last session or probe pre-2013. | 2, 3, 8 |
| F09 | P1 | confirmed | `strategies/ranking.py:7-15`; `backtesting/PARITY.md:13` | S09 QARP4 (and its 150-name universe, market cap, debt, EY, growth) is not implemented. Its hash sample depends on membership labels that were renamed/suffixed after the original runs, so the exact 150 may differ. | 6 |
| F10 | P1 | confirmed | `ingestion/normalize.py:148-165`, `:204` | Normalisation stages *all* companyfacts facts of all taxonomies as uncompressed NDJSON before COPY: multi-GB temp files for ~780 CIKs; breaks the disk budget. | 2 |
| F11 | P2 | confirmed | `factors/engine.py:36-44`, `:54-68`, `:190` | `asof` rescans all records per date, `quarters` is O(n²), and `feature` is recomputed per ticker-month: infeasible for ~500 names x 168 months x robustness reruns without a cached panel. | 5 |
| F12 | P2 | confirmed | `factors/engine.py:120`; dossier v6 (line 658) vs v7 (line 726) | S08's checkpoint comes from v6 (six factors, no vol requirement); code applies v7 (vol required) to every strategy. Same for the v6 figure of S07 (v8 figure exists too). | 3 |
| F13 | P2 | confirmed | `strategies/ranking.py:230-247` | PO2/PO3/PO4 are absent, so the documented 144-configuration search cannot be rerun for selection-bias tests (SPA, deflated Sharpe, selection walk-forward). | 10 |
| F14 | P2 | confirmed | `validation/robustness.py:206`, `:113-116`, `:135-150`, `:160-173` | Random controls default to 100 trials; only CAGR percentile; ensembles excluded from random/size sweeps; contributor exclusion keeps original percentiles (documented, but only one variant). | 9 |
| F15 | P2 | confirmed | `validation/pit_data.py:175-176`; `validation/independent.py:260-266`, `:282` | PIT signals abort when eligible/active < 0.8 (financials lack OperatingIncomeLoss, so a full S&P universe always aborts) instead of recording per-date coverage; independent folds cover S01–S05 only, Holm vs SPY only, no 2026. | 5, 10 |
| F16 | P2 | confirmed | no `.github/workflows/`; root `package.json` `test` = `turbo run test` (TS packages only) | The 39 Python tests run only manually; no CI guard on the research code. Proposed as out-of-scope follow-up (CI workflow), reported. | 11 |
| F17 | P2 | suspected | dossier V.4.2 (line 992); Yahoo adjusted close | Spin-offs/special distributions (GE 2023/2024, MMM 2024, BBWI 2021, WY) may be mishandled in Yahoo adjusted closes; sp500-data applies `spinoffs.csv`. Verify by event-date return comparison. | 4, 7 |
| F18 | P2 | suspected | `factors/engine.py:41-43` | `asof` keys by (start,end) across tags; a later filing reporting the period under a lower-priority tag overrides (e.g. ProfitLoss incl. NCI over NetIncomeLoss). Consistent with the dossier wording; size unknown. Quantify; no legacy change. | 3, 5 |
| F19 | P2 | confirmed | `backtesting/engine.py:36-48` | Legacy fee sizing is approximate (by design); exact solver exists (`backtesting/corrected.py:171-188`). Quantify in the ladder. | 7 |
| F20 | P2 | confirmed | `backtesting/engine.py:1-5`, `:45-48` | Adjusted close used as execution price (total-return units; no raw fills, dividend cash or taxes). Kept as a documented approximation in both engines. | 11 |
| F21 | P2 | confirmed | `backtesting/engine.py:20-26` | Legacy exits ignore `exit_gaps.csv` (no cohort member is affected; matters for SIVB/SBNY-type exits in the PIT universe, handled in the corrected engine). | 5 |
| F22 | P1 | confirmed | dossier V.1 note, V.4.4 | 2013–2025 and Jan–Nov 2026 were inspected repeatedly; 2026 influenced candidate choice. No period is a holdout; must be labelled "already studied". | 1, 8 |
| F23 | P3 | confirmed | `factors/engine.py:49` vs `:58` | Annual duration uses (end−start) days, quarterly uses +1: inconsistent convention (parity-preserved; listed as interpretation variant). | 3 |
| F24 | P3 | confirmed | `strategies/candidates.json` | `leverage: 0` contradicts the dossier (gross <= 100%, i.e. 1.0); S08/S09 missing. | 1 |
| F25 | P3 | confirmed | sp500-data README; current intervals (CAG ends 2026-06-30) | Data vintage: sp500-data refreshes nightly and changed its adj_close convention on 2026-10-16; memberships were replayed/renamed. Reconstructed snapshots cannot equal the lost originals; only snapshot checksums make reruns reproducible. | 2, 3 |
| F26 | info | confirmed | `results/parity-benchmark-2026-12-10.json` | Positive: SPY/QQQ reproduce the reported 2013–2025 NAV to the cent (58,420.55 vs 58,420.54; 101,880.23 vs 101,880.20): CAGR/MDD/Sharpe conventions and the Yahoo calendar are validated for benchmarks. | 3 |

## Data capability audit (what the data can and cannot support)

| Need | Source (legitimate) | Can support | Cannot / risk | Plan |
|---|---|---|---|---|
| Survivorship-free S&P 500 membership 2013→last session | sp500-data `membership_intervals.parquet` ([start,end), 503 open intervals, latest change 2026-12-04; 781 labels intersect 2013-01-02→ per planner check, 86 with `-YYYYMM` suffix) | PIT membership by label, renames normalised (`renames.csv`) | Announcement dates absent (use effective date; conservative for eligibility). Labels are not permanent IDs; suffix marks only some dead issuers. | P4 security master |
| Prices incl. delisted, total-return units | sp500-data `prices.parquet` (date, ticker, open, high, low, close, volume, adj_close, dividends, stock_splits, source; nightly; 2026-12-09 present per `nightly_guard.txt`) | Daily adj_close for every member-day; halts in `no_trade_days.csv`; non-trade exits with next trade in `exit_gaps.csv` | `close` basis differs by source (Yahoo split-adjusted vs Tiingo/WIKI/CRSP as traded) → never use `close` without per-source handling. Pre-membership history may be missing for some entrants (M12/vol warm-up). 2025–26 not CRSP-checked. | P2 acquire, P4/P5 coverage |
| Original-parity prices | Yahoo chart v8 (adjclose, events=split) for the 34 + SPY/QQQ; S09 used `prices.parquet` rows with `source='yahoo'` | Legacy parity | Yahoo adj close restates; dead tickers unavailable; stop on 401/403/429 without crumb scraping → fall back to sp500-data and log | P2 |
| Fundamentals with restatements known-at-date | SEC companyfacts per CIK (each fact carries accn, form, filed, fy, fp, frame; values from every filing incl. comparatives and /A) | As-known-at-date values by filtering on availability; restatement statistics | Only XBRL era (2009+; small filers 2011+); `filed` is a date only; IFRS/20-F filers excluded by form filter; financials lack OperatingIncomeLoss | P2 (34), P5 (all) |
| Acceptance timestamp | SEC submissions JSON (`filings.recent` + paginated `filings.files[]`: acceptanceDateTime per accession); cross-check FSDS `sub.txt` `accepted` | Next-session availability rule | Must verify fields on real output; some accessions may lack a match → fallback filed + 1 business day, counted | P4 |
| Historical SIC | SEC Financial Statement Data Sets quarterly zips (`sub.txt`: adsh, cik, name, sic, form, filed, accepted, …), URL pattern `https://www.sec.gov/files/dera/data/financial-statement-data-sets/<YYYY>q<Q>.zip` (verify) | SIC as recorded at each XBRL filing (approximately PIT) | Zips ~50–150 MB each (~70 quarters): stream one at a time, keep filtered rows only. Latest quarter may be unpublished → last known SIC carried, flagged. If unavailable: current SIC flagged, step A5 reported as partial | P4 |
| CIK for delisted/renamed issuers | current `company_tickers.json`; SEC `https://www.sec.gov/Archives/edgar/cik-lookup-data.txt` (name→CIK, verify); submissions `name`/`formerNames`/`tickers`; sp500-data repo `crsp_identity.csv`, `perma_ids.csv`, `wiki_changes.csv` (names); manual overrides with EDGAR evidence URLs | Verified label→CIK map with method and evidence | Ticker recycling (`recycled_tickers.csv`), multi-class issuers (GOOG/GOOGL, FOX/FOXA, NWS/NWSA, BRK-B, BF-B): one CIK, several labels | P4 |
| Delisting / terminal outcomes | membership end + last trade (acquisitions close at the deal price), `exit_gaps.csv` next trade (SIVB −99.6%, SBNY −99.8%) | Explicit settlement without imputing prices | No CRSP delisting returns; cash+stock deals valued at last close (approximation, documented). If a held series ends without an exit record → settlement at last close, flagged, plus −30%/−100% sensitivity | P5 |
| Corporate actions | sp500-data dividends/stock_splits columns + repo `spinoffs.csv`, `corporate_action_overrides.csv`; Yahoo events | Total-return units consistent with spin-offs (sp500-data) | Raw-price cash accounting not required; adjusted units kept (F20) | P4 checks |
| Factor regressions | French Data Library: `F-F_Research_Data_5_Factors_2x3_CSV.zip`, `F-F_Momentum_Factor_CSV.zip`; `Siccodes5.zip`, `Siccodes12.zip` | Monthly FF5 + Mom alphas, FF5/FF12 mapping | Latest month may lag; regressions end at last published month | P2, P10 |
| Unseen periods | — | Pre-2013 only as a probe (2011-07→2012-12: CFO growth needs 9 XBRL quarters) | No genuinely unseen recent period exists; only future data is a true holdout | P8 |

## Disk and runtime budget

Usable disk: ~12 GB free minus the 5 GiB floor ≈ 7 GB. Every downloader checks
`shutil.disk_usage("data").free - expected_bytes >= 5 GiB` before each file (unknown size: assume
200 MB) and aborts cleanly otherwise.

| Item | Estimate | Rule |
|---|---|---|
| sp500-data `prices.parquet` + small release/repo files | ~240 MB + ~20 MB | one copy; all snapshots reference it (hardlink via `os.link` when a later snapshot seeds from it; never re-download) |
| Yahoo JSON (36 legacy series; +~110 for S09 parity not needed: S09 uses prices.parquet) | ~20 MB | — |
| SEC companyfacts, ~780 CIKs | raw JSON ~1–30 MB each (several GB total) | store gzip (`.json.gz`, ~10x smaller, ~0.4–0.8 GB); manifest records stored sha256 and decompressed `content_sha256`/`content_bytes` |
| SEC submissions incl. paginated pages, ~780 CIKs | ~1 GB raw | gzip (~100 MB) |
| FSDS quarterly zips | ~5–8 GB transfer | sequential: download → extract `sub.txt` rows for universe CIKs → append to Parquet → record zip sha256 → delete zip. Peak < 300 MB |
| Normalised facts (tag allowlist only) | ~50–150 MB Parquet | streaming per company; no NDJSON staging of all facts |
| PIT contract + feature panels | < 300 MB | Parquet, ZSTD |
| Runs (NAV/fills/decisions) | < 1 GB | random-portfolio trials store metrics + daily log returns only as float Parquet where needed (SPA) |
| **Total** | **~2–3 GB** | stays above the 5 GiB floor |

Runtime: SEC at <= 5 requests/s (SEC fair-access limit is 10/s): ~4,000 requests ≈ 15–25 min.
Feature panel: compute each (security, signal date) once, only when the set of available facts or
the price window changed; `multiprocessing.Pool(max(1, os.cpu_count()-4))` (20 cores here) by
security; target < 15 min for the PIT universe. Backtests reuse the cached panel; one legacy
single-sleeve simulation is O(sessions x holdings) ≈ 0.05–0.3 s, so 1,000 random portfolios x 11
strategies x 2 engines x 2–3 universes ≈ 60k simulations ≈ 1–2 h on 16 workers. If measured time per
simulation exceeds 1 s, first profile and remove Python-level redundancy (precomputed per-date price
arrays, integer security indices); only then consider adding `numpy` (logged decision). SPA/bootstrap
on daily series of 144 configs x 3,500 sessions x 5,000 reps: vectorise per block with prefix sums
(as `validation/robustness.py:64-73`), minutes.

## Frozen protocol content (written in Phase 1)

`results/independent-audit/frozen/protocol-v1.json` (machine-readable) and
`research/independent-audit/PROTOCOL.md` (human-readable, quotes the JSON sha256) contain:

1. **END rule.** END = the last NYSE session that (a) is present for SPY in both Yahoo chart and
   sp500-data `prices.parquet`, and (b) closed at least 6 hours before acquisition started. Expected
   2026-12-10 if acquisition runs on 2026-12-11 (was 2026-12-09 when this plan was drafted). The
   concrete date is recorded in the Phase 2 source manifests, and Yahoo is requested with
   `period2 = END + 1 day 00:00 UTC` so no intraday partial bar is included.
2. **Windows.** R = 2013-01-01→2025-12-31 (replication); Y26R = 2026-01-01→END (capital reset);
   Y26N = 2026-01-01→2026-11-30 (comparable with reported 2026 figures); Y26C = 2026 segment of the
   continuous run (portfolios held at the 2025-12-31 close continue; same rules); C = 2013-01-01→END
   (continuous); subperiods 2013–16, 2017–20, 2021–25 restarted at USD 10,000; LATEST = signal at the
   END close (research-only rankings and hypothetical compositions; no order). Pre-2013 probe
   2011-07-01→2012-12-31 (feasibility only). Every window is labelled `already_studied` (R, Y26N,
   subperiods) or `partly_new` (2026-12-01→END) — none is a holdout.
3. **Strategies (legacy specs, unchanged):** S01 CFOGrowth PO5 N5 Jan/Jul; S02 CFOBlend PO5 N5 Jan/Jul;
   S03 CFOGrowth PO5 N5 quarterly; S04 E3 = 4 autonomous sleeves (S01, S06, S07, S10), 25% each,
   drift, no netting; S05 E2 Consensus PO1 N5 quarterly; S06 CFOBlend PO1 N5 quarterly; S07
   Profitability hybrid PO1 N5 quarterly; S08 CashQuality PO1 N5 quarterly (eligibility profile v6);
   S09 QARP4 = 40% ROIC + 30% EY + 30% Growth, top 10, quarterly, ordinal percentiles with ticker
   tie-break, 150-hash universe; S10 EqualFactors PO6 N5 quarterly; S11 E4 = 6 CFOGrowth PO5 sleeves,
   all enter in January, phases Jan/Jul…Jun/Dec. Controls: SPY, QQQ buy-and-hold with initial fee;
   EqualWeight = all eligible names, same calendar as the compared strategy (quarterly by default).
   Formulas, tags, durations, percentile/tie rules and PO1–PO6 exactly as the dossier (§12, §13, §IV
   v6–v8, QARP pages). Eligibility profile per strategy: v7 (six factors + vol63) for all except S08
   (v6) and S09 (QARP family rules).
4. **Universes.** U34 (frozen list, frozen SIC; legacy); U150 (hash rule
   `sha256("quality-independent-2013:"+label)` over 2013-01-02 members minus the 61 names, first 150;
   legacy S09 uses the original filters: current-CIK mapped, OperatingIncomeLoss filed <= 2013-01-01);
   U_PIT = every S&P 500 member at each signal date since 2013-01-02 (dynamic, entrants included);
   U_UNSEEN = U_PIT minus the prior-exposure ledger (61 original names + all 150 hash-sample labels);
   U_SEEN = complement. Note: prices of all members were seen in the 2001–2025 momentum study, so
   U_UNSEEN means "never used in a fundamental test", not "data never seen".
5. **Corrected-engine rules.** Fact available at signal date s iff acceptance date (America/New_York)
   < s; fallback when no acceptance timestamp: next business day after `filed` < s (counted per run).
   Eligibility uses only information at s (membership at s, price at s and the 252-session window, no
   halt at s, required factors); an order for a name halted/unpriced on the execution day is unfilled
   (slot stays cash; held halted names locked). Membership exit known at the previous session; sell
   at the next tradable close; `exit_gaps` and series ends handled as settlements (no imputed prices).
   Sector = FF5/FF12 from the SIC of the latest filing accepted before s; fallback current SIC
   flagged. Exact cash-balanced fee solve. Prices: sp500-data adj_close for stocks and ETFs. Factor
   formulas, nine-quarter CFO chain, v7 completeness intersection unchanged (variants are
   sensitivities, not replacements). One security per issuer CIK per date (multi-class: label with
   the longest membership kept, others flagged `duplicate_issuer_class`).
6. **Attribution ladder** (Phase 7), cumulative in this fixed order, plus one-at-a-time from A0 and a
   reverse-order cumulative pass: A0 legacy on U34 (Yahoo, filed <= s, execution-day eligibility,
   frozen SIC, legacy fee, legacy exits) → A1 sp500-data adj_close instead of Yahoo → A2 filed < s →
   A3 acceptance-time rule → A4 signal-date-only eligibility → A5 PIT SIC → A6 exact fees → A7 known
   exits + settlements → A8 universe U150 complete (security master, dead names included) → A9 U_PIT.
   Category mapping: data/coverage = A0-vs-reported residual + A1; availability timing = A2+A3;
   rebalancing/eligibility = A4; sector/formula inputs = A5 (+ formula variants V8–V10 below);
   costs = A6; corporate actions/delisting = A7 (+ A1 spin-off event days); company selection = A8+A9.
   Reported per step: ΔCAGR, ΔNAV, ΔMDD, ΔSharpe, mean Jaccard overlap of holdings per rebalance,
   share of total change; interactions = total − Σ one-at-a-time.
7. **Interpretation variants** (diagnostic only, never adopted to match a number): V1 ordinal vs
   average ties; V2 vol window (63 returns from 64 prices vs 63 prices); V3 annual duration +0/+1 day;
   V4 per-tag latest-then-priority vs global latest across tags; V5 execution-day membership filter
   off; V6 forced exit on last member day vs first non-member day; V7 CAGR anchored at day before
   first execution; V8 M12 on stock's own sessions vs SPY/QQQ calendar; V9 v6 vs v7 eligibility for
   S07/S08; V10 eight-quarter CFO chain.
8. **Metrics.** CAGR = (V_end/V_0)^(365.25/days)−1 (days from first execution date, legacy
   convention); total return; MDD from running peak starting at V_0; Sharpe = mean/sd(daily
   returns incl. first execution return)·√252, rf = 0; Sortino = mean/√(mean(min(r,0)²))·√252;
   Calmar = CAGR/|MDD|; turnover (legacy v8 definition and one-way = ½·Σ|Δw|/years); total fees;
   final capital; average names, max weight, HHI, FF5 group weights; top-5 contributor share of gross
   P&L; beta, tracking error and information ratio vs SPY; longest drawdown duration.
9. **Statistics.** Seeds: master 20261210, derived with `stable_seed(...)`. Paired circular block
   bootstrap of daily log excess returns, blocks 21 and 63, 5,000 trials. Random portfolios: 1,000
   per strategy and universe (matched eligible set per date, N, calendar, PO rule, fee, sleeve
   topology for S04/S11). Primary hypothesis per strategy H_k: corrected U_PIT net excess vs
   EqualWeight(U_PIT, same calendar) over R > 0; family S01–S11, Holm (primary) and BH (secondary),
   centered block-bootstrap p-values. Search-space tests: Hansen SPA and White Reality Check
   (stationary bootstrap, mean block 21, 5,000 reps) over the 144-config grid vs SPY and vs
   EqualWeight; deflated Sharpe with N = 144 and N = 200 (estimated total trials incl. ensembles and
   phases). FF5 + Mom monthly regressions, Newey–West lag 6. Walk-forward: frozen-rule yearly folds
   2016–2025 (+Y26R partial) and selection walk-forward over the 144 grid (choose best trailing
   36-month CAGR, and Sharpe, each January from 2016; chain out-of-sample). Ranking: Spearman IC per
   quarterly cohort (average ties), ICIR, quintile returns, top-minus-universe; annual non-overlapping
   cohorts for inference.
10. **Verdict rules.** Legacy status: *reproduced* = all dossier tolerances (CAGR 0.05 pp, MDD 0.10 pp,
    Sharpe 0.01, NAV 0.5%) on R; *partially reproduced* = |ΔCAGR| <= 1.0 pp, |ΔMDD| <= 3 pp and same
    sign of excess vs SPY and vs QQQ as reported; *not reproduced* otherwise; *inconclusive for data*
    if any cohort name lacks facts or prices on > 5% of signal dates relative to dossier eligibility
    checkpoints. Corrected status on U_PIT/R: data coverage (members with verified CIK, price window
    and >= 1 10-K before s, over member-dates) < 75% → *inconclusive for data*; *refuted in corrected
    version* if the 95% bootstrap CI upper bound of net excess vs EqualWeight is below 50% of the
    reported excess vs the dossier Universe/EqualWeight control (e.g. S01 +5.99 pp), or point estimate
    <= 0 with random-portfolio percentile < 0.75; *supported* if Holm p < 0.05, random percentile >=
    0.95, positive in >= 2 of 3 subperiods and positive point estimate on U_UNSEEN; else
    *inconclusive*. Economic relevance threshold: >= 2 pp/yr net excess vs EqualWeight at 0.25% cost.
    Final verdict per strategy = corrected status if refuted or inconclusive-for-data, otherwise the
    legacy status qualified by the corrected status; both always shown.
11. **Score rubric (0–100, explained; not probabilities).** Methodological quality = 100 − 25 per
    applicable unresolved P0 − 10 per P1 − 3 per P2 (floor 0), counted on the original design.
    Robustness = 40·(share of cost/N/frequency/phase scenarios with positive net excess vs EqualWeight)
    + 30·(random-portfolio percentile) + 15·(share of positive subperiods) + 15·(1 if excess stays
    positive after removing the top-5 contributors). Reproducibility = 0.7·{100 reproduced, 70
    partially, 30 not, 10 inconclusive} + 0.3·data coverage %. Risk (higher = safer) = 100 −
    40·min(1,|MDD|/60%) − 30·min(1, mean max weight/40%) − 30·min(1, |worst rolling-12m excess vs
    SPY|/30%). Research potential = 0.4·{supported 100, inconclusive 50, refuted 10} + 0.3·economic
    rationale (0–100, justified in text) + 0.3·Robustness.
12. **Checkpoints.** `results/independent-audit/frozen/checkpoints-v1.csv`: every dossier number used
    for comparison (strategy, metric, window, value, dossier line): V.1 table, v8 results/subperiods/
    costs/annual table, v7 frequency/cost/calendar tables, v6 table (S07, S08), QARP tables (S09 and
    controls), structural checkpoints (167 monthly signals to Nov-2026; 15–27 eligible, mean 21.75;
    FF5 Cnsmr 11/Other 8/Manuf 6/HiTec 6/Hlth 3; FF12 counts; 4,505 Yahoo sessions, DG 4,286;
    500→150→110→76→53–68 / 39–50 mean 45.4; SPY 58,469 in the QARP run).

## Phase status

| Phase | Status | Commit | Notes |
|---|---|---|---|
| 0 — Plan | Done | (orchestrator commit on `develop`) | this file |
| 1 — Protocol freeze and audit findings | Done | `af414be`, `a55c0fc`, `44531cc`, `e395b82` | no data, no results; protocol v1 frozen |
| 2 — Acquisition v2 and common34/sp500 snapshots | Done | `c6e3e26`, `0d94e58`, `10f9338`, `b7e1af5` | `sp500-v1`, `market34-v2`, `core34-v2`, END 2026-12-09 |
| 3 — Legacy replication on common34 | Done | `7a9502b`, `a498802`, `6299a98`, `89e1401` | S01-S08, S10, S11 and controls reproduced; S09 is Phase 6 |
| 4 — Security master, acceptance times, historical SIC | Done | `dcf5cfc`, `7542e6e`, `bda09e6`, `bbfa0ba`, `ef59b6d`, `10b4c5f`, `0e09500`, `590fe3e`, `538caf5` | 725/781 labels verified, 97.0% of member-sessions |
| 5 — Universe SEC facts, PIT dataset, feature panel | Done | `6d298f8`, `9e073f2`, `384a1aa`, `5ad6ca7`, `5d3431c`, `4e14764` | coverage on R 94.7% (threshold 75%), eligible 49.0% |
| 6 — S09 QARP4 legacy replication | Done | `3fc357f`, `7447add` | S09 not reproduced: CAGR 15.20% against 16.21% (-1.014 pp, bound 1 pp), drawdown as reported |
| 7 — Attribution ladder legacy → corrected | Done | `ab50520`, `9fddd5d`, this commit | company selection is the largest cause; S09 gap 0.42 pp cohort reading (not adopted), 0.59 pp unexplained |
| 8 — Corrected evaluation (periods, universes, latest session) | Done | `613b11d`, `83566d1`, this commit | dataset v3; run `corrected-v3` (1176 runs, 0 failed); statuses provisional |
| 9 — Robustness and random portfolios | Done | `eb79591`, this commit | run `robustness-v3`; 45 sets of 1,000 random portfolios, 0 failed runs |
| 10 — Search-space inference, walk-forward, factor regressions | Done | `5eaaf2c`, `bfd70d2`, `cc64a77`, `529bfab` | run `inference-v3`; Reality Check and SPA p >= 0.31; no strategy passes Holm |
| 11 — Final report, verdicts, scores | Done | `083f926`, `9d89ba9`, this commit | `REPORT.md` rendered and checked; 6 refuted, 5 inconclusive, 0 supported |

Statuses: `Pending`, `Next`, `In progress`, `Done`, `Blocked`. `Done` only when every exit
criterion is validated.

## Phases

### Phase 1 — Protocol freeze and audit findings

- Delivery: commits on `develop` (suggested: findings+protocol+checkpoints, then test + candidates.json fix).
- Files: `research/independent-audit/README.md` (index), `research/independent-audit/AUDIT_FINDINGS.md`
  (table above, expanded with evidence and impact hypotheses), `research/independent-audit/PROTOCOL.md`,
  `results/independent-audit/frozen/protocol-v1.json`, `results/independent-audit/frozen/checkpoints-v1.csv`,
  `tests/test_protocol.py`; fix F24 in `strategies/candidates.json` (leverage 1.0 meaning gross <= 100%,
  add S08 and S09 entries marked `reported_unreplicated`).
- Approach: transcribe protocol items 1–12 above into JSON (keys: `end_rule`, `windows`, `strategies`,
  `controls`, `universes`, `corrected_rules`, `ladder`, `interpretation_variants`, `metrics`,
  `statistics`, `verdict_rules`, `score_rubric`, `tolerances`, `seeds`) and Markdown. Transcribe
  checkpoints with the dossier line number for each value; do not round or reinterpret.
- Tests: JSON parses; PROTOCOL.md quotes the file sha256 and it matches; every `strategies.*` legacy
  spec equals `strategies.ranking.SPECS` (S09 flagged `implemented_in: phase-6`); every checkpoint row
  has a dossier line number and finite value; no `@` in any file under `results/independent-audit/`.
- Exit criteria:
  - [x] Protocol JSON + Markdown + checkpoints committed before any stock result exists; sha256 in Log.
  - [x] AUDIT_FINDINGS.md lists F01–F26 with file:line evidence and status.
  - [x] `tests/test_protocol.py` passes; existing 39 tests still pass.
- Validation: `pnpm check && pnpm typecheck && pnpm test && pnpm build`; `.venv/bin/python -m unittest discover -s tests -v`.

### Phase 2 — Acquisition v2 and common34/sp500 snapshots (largest unknown first)

- Delivery: commits on `develop`, one task per commit.
- Files: `ingestion/core.py`, `ingestion/download.py`, new `ingestion/sec.py` (SEC client),
  `ingestion/normalize.py`, `ingestion/validate.py`, `ingestion/README.md`,
  `validation/CORE_REPLICATION.md`, `tests/test_acquisition_v2.py`,
  `results/independent-audit/sources/<snapshot>.json`.
- Approach:
  1. `--end-exclusive` becomes a required argument (no default) in `core.py`/`download.py`; remove the
     2026-12-01 literals; `validate.py` checks benchmark coverage up to the manifest's END instead of
     2026-11-30 (F08).
  2. `ingestion/sec.py`: UA read only from `SEC_USER_AGENT` (must contain a space and `@`, else exit
     with a message that does not echo the value); global limiter <= 5 req/s for `*.sec.gov`; retry
     429/5xx with `Retry-After` <= 120 s (max 3 attempts); stop immediately on 401/403; stream to
     `.json.gz` with stored-file `sha256` plus `content_sha256`/`content_bytes`. The UA is never
     written to manifests, logs or exceptions.
  3. Disk guard (see budget) in every fetch path.
  4. `normalize.py`: read `.json.gz`; stream SEC facts per company into DuckDB (batched inserts) and
     write Parquet once, restricted to the frozen tag allowlist (all tags in `factors.engine.TAGS`, the
     QARP tags from dossier §12 incl. debt, CAPEX, liabilities, equity, and
     `dei:EntityCommonStockSharesOutstanding`), all units kept for those tags; record dropped-tag counts
     (F10). Add table `sec_accessions` (cik, accession, form, filed) derived from facts.
  5. New profile `sp500`: release assets `prices.parquet`, `membership_intervals.parquet`,
     `members.parquet`, `no_trade_days.csv`, `exit_gaps.csv`, `renames.csv`, `recycled_tickers.csv`,
     `no_data_tickers.txt`, `delisted_suffix_tickers.txt`, `dropped_placeholders.csv`,
     `verification_report.txt`, `nightly_guard.txt`; release metadata from the GitHub API (asset
     `updated_at`, size) and the repo HEAD SHA; repo files at that SHA via raw URLs: `spinoffs.csv`,
     `corporate_action_overrides.csv`, `crsp_permnos.csv`, `perma_ids.csv`, `tiingo_aliases.csv`,
     `series_end.csv`. French: `Siccodes5.zip`, `Siccodes12.zip`,
     `F-F_Research_Data_5_Factors_2x3_CSV.zip`, `F-F_Momentum_Factor_CSV.zip`. Normalise prices into
     `daily_prices_sp500` keeping `source`, `close`, `adj_close`, `dividends`, `stock_splits`.
  6. Snapshots: `market34-v2` (Yahoo 34 + SPY + QQQ, 2009-01-01 → END), `core34-v2` (seeded from
     market34-v2 + SEC tickers, companyfacts, submissions for the 34), `sp500-v1` (sp500 + French).
     Validate: core report passes; SPY last session == END in Yahoo and in sp500-data; record END.
  7. Commit one `results/independent-audit/sources/<snapshot>.json` per snapshot: file list (path,
     url, sha256, bytes, retrieved_at, content_sha256), normalized manifest sha256, validation
     status, error/warning counts, END.
- Tests: synthetic gz round trip (stored vs content hash); UA never appears in any written file
  (inject `Test agent test@example.invalid`, grep all outputs); 403 stops without retry; disk guard
  aborts below floor (monkeypatched `disk_usage`); tag allowlist drops others with counts; missing
  `--end-exclusive` is an argparse error.
- Exit criteria:
  - [x] Real SEC companyfacts + submissions for all 34 acquired with the runtime UA; Yahoo and sp500-data through END.
        (SEC acquired by the user in their own shell.)
  - [x] `core34-v2` validation `passed` or `passed_with_warnings` with 0 errors; END recorded (2026-12-09).
  - [x] Source manifests committed; no e-mail/UA anywhere in Git (test passes).
  - [x] Disk free >= 5 GiB after the phase (11 GiB).
- Validation: standard commands + the acquisition commands actually run (recorded in the commit message body and the Log).
- Block handling: if SEC returns 403 with the runtime UA, stop, record the response status and time,
  mark Phase 2 `Blocked`, and continue with Phases 4 (non-SEC parts) only; never retry with another UA.

### Phase 3 — Legacy replication on common34 (first inspection of stock results)

- Delivery: commits on `develop`, one task per commit.
- Files: `factors/engine.py` (eligibility profile parameter), `strategies/ranking.py` (S08 uses
  profile v6), `backtesting/run.py` (protocol windows, `--end` up to END, run manifest per
  conventions), `validation/parity.py` (all checkpoint rows, not only V.1), new
  `validation/legacy_diagnostics.py`, `research/independent-audit/LEGACY_REPLICATION.md`,
  `results/independent-audit/legacy/core34-v2.json`, tests.
- Approach:
  1. `components(rows, g5, g12, profile="v7")`; `"v6"` drops the vol requirement (F12). Signals are
     computed once per profile.
  2. Run all legacy strategies (S01–S08, S10, S11, SPY, QQQ, EqualWeight) on windows R, Y26N, Y26R,
     C, and the three restarted subperiods; costs 0/0.10/0.25/0.50% for S01, S02, S03, S06, S10, S04,
     S05, S11 (dossier tables exist); calendar phases for S01, S02 and CFOBlend PO1 6M.
  3. Diagnostics: structural checkpoints (signal count, eligible min/max/mean per date vs 15–27/21.75,
     FF5/FF12 counts, Yahoo session counts), first-signal holdings per strategy, annual continuous
     returns vs dossier annual table, subperiod and 2026 comparisons, per-name eligibility timelines
     (first date each factor becomes available; reasons for ineligibility), restatement/tag-mixing
     counts for F18.
  4. Run interpretation variants V1–V10 one at a time for every strategy outside tolerance; report
     effect sizes. Do not adopt any variant (except a documented legacy bug fix: code contradicts an
     unambiguous dossier rule).
  5. Classify each strategy with the legacy verdict rule.
- Tests: profile v6 vs v7 eligibility on synthetic rows; run manifest refuses a dirty tree; parity
  compare handles every checkpoint kind. Real-data regression lives in the committed aggregate (run_id
  + run.json sha256), not in unit tests, because data stays local.
- Exit criteria:
  - [x] Every legacy strategy has a parity row for R (no `not_run`) with status and deltas.
        (S09 is listed as `not_run`: it is Phase 6.)
  - [x] Structural checkpoints table with pass/fail per item (23 of 23 pass).
  - [x] Interpretation-variant table for every divergence; legacy status per strategy. (No divergence;
        V1-V10 reported for every strategy as sensitivity.)
  - [x] LEGACY_REPLICATION.md states clearly that the data is reconstructed, not the lost original.
- Validation: standard commands; `.venv/bin/python -m backtesting.run --dataset core34-v2 --strategy all --periods protocol --out data/runs/legacy-core34-v2`; `.venv/bin/python -m validation.parity --run data/runs/legacy-core34-v2/run.json --out data/runs/legacy-core34-v2/comparison.json`.

### Phase 4 — Security master, acceptance times, historical SIC

- Delivery: commits on `develop`, one task per commit.
- Files: new `ingestion/security_master.py`, `ingestion/fsds.py`, profiles `sec-index`
  (`company_tickers.json`, `cik-lookup-data.txt`) and `fsds` in `ingestion/core.py`,
  `datasets/security_master_overrides.csv` (label, cik, evidence_url, note — EDGAR URLs only),
  `results/independent-audit/coverage/security_master_v1.csv`, `.../coverage/security_master_v1_summary.json`,
  `research/independent-audit/DATA_COVERAGE.md` (first part), tests.
- Approach:
  1. Universe labels: every `membership_intervals` label intersecting [2013-01-02, END]
     (expect ~781; record the exact number) + SPY/QQQ.
  2. Mapping, in order, each recording `method` and `evidence`: (a) unsuffixed label (after
     `renames.csv`) found in current `company_tickers.json` and not in `recycled_tickers.csv`;
     (b) normalised-name match (lowercase, strip punctuation and suffixes inc/corp/co/company/ltd/plc/
     holdings/group/the/class x) of sp500-data names (`crsp_identity.csv`, `perma_ids.csv`,
     `wiki_changes.csv`) against `cik-lookup-data.txt`; (c) manual overrides. Verification for every
     candidate via submissions JSON: name or a `formerNames` entry has token Jaccard >= 0.6 with the
     security name AND the CIK filed a 10-K/10-Q with period inside the membership interval. Status:
     `verified_auto`, `verified_manual`, `ambiguous`, `unmapped` (+ reason). Multi-class rule from the
     protocol.
  3. Submissions acquisition (gz) for all candidate CIKs including paginated `filings.files[]` →
     `acceptance.parquet` (cik, accession, form, filed, acceptance_datetime_et).
  4. FSDS: verify the URL pattern and `sub.txt` columns on one real quarter first (log the header);
     then stream all quarters 2009q2→latest published, keep rows for universe CIKs →
     `fsds_sub.parquet`; delete each zip after recording its sha256. Build `sector_events`
     (cik, effective=accepted date, sic, FF5, FF12 via Siccodes, source). Cross-check acceptance
     timestamps FSDS vs submissions (agreement rate).
  5. Corporate-action check (F17): for U34 names with events in `spinoffs.csv` or Yahoo split/dividend
     anomalies (GE, MMM, BBWI, WY at least), compare Yahoo vs sp500-data daily returns on event dates;
     table of differences.
  6. Coverage name by name (committed CSV): label, base ticker, cik, issuer name, method, status,
     membership first/last, price first/last, pre-membership history sessions, SIC source,
     acceptance coverage, notes. Nothing dropped: unmapped names stay with a reason.
- Tests: name normaliser; recycled-ticker guard; multi-class dedupe; acceptance-time conversion to
  America/New_York; FSDS parser on a synthetic `sub.txt`; overrides require an EDGAR URL.
- Exit criteria:
  - [x] Every label has a status; verified share and unmapped list with reasons published.
  - [x] Acceptance timestamps for >= 95% of 10-K/10-Q accessions of mapped CIKs, or the gap documented.
  - [x] Historical SIC events built, or FSDS unavailability documented with fallback counts.
  - [x] Corporate-action comparison table for U34.
- Validation: standard commands + acquisition/build commands actually run.

### Phase 5 — Universe SEC facts, PIT dataset, feature panel

- Delivery: commits on `develop`, one task per commit.
- Files: profile `sec-universe` (`--cik-list` from the security master), `validation/pit_build.py`
  (new), `validation/pit_data.py` (coverage recording instead of abort), new `factors/panel.py`,
  `research/independent-audit/DATA_COVERAGE.md` (second part), `results/independent-audit/coverage/*`,
  tests.
- Approach:
  1. Acquire companyfacts for all mapped CIKs (reuse the 34 from `core34-v2` via hardlink + checksum,
     no re-download); normalise with the allowlist.
  2. Restatement audit: number of (cik, tag, start, end) with > 1 distinct value across accessions;
     share revised; median |revision|/|value|; share from /A forms; examples.
  3. Cohort-rule reproduction (F01/F09): recompute the 34-cohort and 150→110→76 rules with current
     mapping; list every dropped name with reason (dead/unmapped vs no OperatingIncomeLoss before 2013);
     survivorship delta = equal-weight 2013–2025 return of dropped vs kept names (sp500-data adj_close,
     membership-respecting, settlements as corrected rules).
  4. `pit_build` writes the `independent-v1` contract of `validation/pit_data.py` to
     `data/pit/sp500pit-v1/` (sessions = SPY sessions through END; securities with `prior_research`;
     membership events; sector events; fundamental facts with `available_date` per the protocol
     availability rule and a side table of fallback counts; prices = adj_close; trading events = HALT
     from `no_trade_days`, SETTLEMENT from `exit_gaps` and from series ends while a member) plus
     `source_audit` strings and manifest; also a `pit34` subset (U34 securities) for the ladder.
  5. `pit_data.signals`: replace the 0.8 abort with per-date coverage records (`active`,
     `data_covered`, `eligible`, reasons); raise only on contract violations; a date with < N
     eligible is flagged and the strategy keeps cash for unfilled slots (F15).
  6. `factors/panel.py`: compute features once per (security, signal date, availability mode in
     {legacy_filed_le, filed_lt, accepted_lt}); recompute only when available facts or the price window
     change; Pool workers by security; write Parquet. Regression test: panel equals
     `factors.engine.feature` exactly for all U34 dates (legacy mode) and on synthetic fixtures.
- Exit criteria:
  - [x] PIT dataset passes `verify_manifest` and loads in `PITData`; coverage by date and by name committed.
  - [x] Data coverage of U_PIT member-dates reported (threshold 75% from protocol) with reasons.
  - [x] Restatement and survivorship-delta tables committed.
  - [x] Panel equality test passes; measured build time recorded in the Log.
- Validation: standard commands + build commands actually run.

### Phase 6 — S09 QARP4 legacy replication

- Delivery: commits on `develop`, one task per commit.
- Files: new `strategies/qarp.py` (QARP-family factors and eligibility), `backtesting/run.py`
  (`--strategy S09`), tests, `results/independent-audit/legacy/s09.json`, section in
  LEGACY_REPLICATION.md.
- Approach: implement dossier §IV QARP rules exactly: ROIC proxy, EY = NI0/MC, Growth = (NI0−NI1)/A1,
  eligibility (EBIT, NI, CFO, CAPEX same fiscal end; prior-year NI/EBIT; debt per dossier hierarchy;
  cash; EV > 0; invested capital > 5% of average assets; member at s; price available);
  MC = split-adjusted close at s x reported shares (last DEI observation <= 550 days) x product of split
  ratios after the share date (`stock_splits`); prices from `prices.parquet` rows with
  `source='yahoo'` (as the original), adj_close for returns; ordinal percentiles with ticker
  tie-break R = i/(N−1); top 10, quarterly, monthly signals; legacy fee sizing. Also QARP1–3 and
  ROIC on the same subsample (dossier controls, no new search). Universe: U150 with the original
  filters (current CIK mapping → OperatingIncomeLoss filed <= 2013-01-01).
- Exit criteria:
  - [x] Structural checkpoints 500→150→110→76 and 39–50 (mean 45.4) eligibility compared.
  - [x] S09 parity row (R) and QARP controls vs dossier; legacy status assigned.
- Validation: standard commands + the S09 run.

### Phase 7 — Attribution ladder legacy → corrected

- Delivery: recommended optional branch `research/audit-attribution` with a PR to `develop` for review (it adds toggles to both engines); otherwise commits on `develop`.
- Files: new `validation/attribution.py`, small toggles in `backtesting/corrected.py` /
  `backtesting/engine.py` only where a step needs them (default behaviour unchanged, legacy tests
  green), `results/independent-audit/attribution/*.json`, `research/independent-audit/ATTRIBUTION.md`.
- Approach: steps A0–A9 from the protocol, cumulative, one-at-a-time and reverse-cumulative, for
  S01–S08, S10, S11, EqualWeight, SPY/QQQ (A1 only) and S09 (its own A0 → A1 … A8 on U150). For each
  step and strategy record metrics deltas, holdings Jaccard per rebalance, and the share of the total
  change; aggregate into the seven categories. Also report A0 vs reported checkpoint as the
  "unexplained data-vintage residual".
- Exit criteria:
  - [x] Ladder tables for every strategy; shares and interaction terms add up (test).
  - [x] Each divergence > tolerance has a stated, quantified cause or is labelled unexplained.
- Validation: standard commands + ladder run.

### Phase 8 — Corrected evaluation (periods, universes, latest session)

- Delivery: commits on `develop`, one task per commit.
- Files: new `backtesting/run_corrected.py` (CLI: `--pit`, `--universe U34|U150|U_PIT|U_UNSEEN|U_SEEN`,
  `--windows protocol`, `--strategy all`), metric additions in a shared `validation/metrics.py`
  (Sortino, Calmar, one-way turnover, HHI, FF5 exposure, contributor share, beta/TE/IR, drawdown
  duration), `results/independent-audit/corrected/*.json`, `research/independent-audit/CORRECTED_RESULTS.md`.
- Approach: run S01–S11 + controls under corrected rules on every universe and window (R, Y26R, Y26C,
  C, subperiods, Y26N for comparison); N sensitivity 5/10/20/30/50 on U_PIT; pre-2013 probe (report
  feasibility and results or the documented block); LATEST: rankings and hypothetical compositions at
  END for every strategy (commit tickers, ranks, weights and factor percentiles only; raw values stay
  local), plus current holdings of the continuous runs. Label every table `already_studied` /
  `partly_new` / `unseen-universe`.
- Exit criteria:
  - [x] All strategy x universe x window runs executed with manifests; failures reported, not skipped.
  - [x] Corrected status per strategy (verdict rule) computed where Phase 9/10 inputs are not needed;
    provisional otherwise.
  - [x] Latest-session file committed with a research-only disclaimer.
- Validation: standard commands + runs.

### Phase 9 — Robustness and random portfolios

- Delivery: commits on `develop`, one task per commit.
- Files: `validation/robustness.py` (engine/universe/workers parameters, trials >= 1000, ensemble
  topologies, extra scenarios), tests, `results/independent-audit/robustness/*.json`,
  `research/independent-audit/ROBUSTNESS.md`.
- Approach: for legacy (U34) and corrected (U34, U_PIT, U_UNSEEN): costs 0/0.10/0.25/0.50% plus extra
  slippage 5/10/25 bps; N 5/10/15/20; frequency 1/3/6/12 months; all 6 semiannual and 3 quarterly
  phase calendars; regimes (v6 SPY regimes; stress windows 2015-08→2016-02, 2018-10→2018-12,
  2020-02-19→2020-03-23, 2022); top-1/3/5 contributor exclusion in two variants (original percentiles,
  re-ranked); paired block bootstrap vs SPY, QQQ, EqualWeight; 1,000 random portfolios per strategy
  (S04: four random sleeves with each sleeve's PO rule; S11: six random PO5 phase sleeves; S05: random
  PO1) with percentiles of CAGR, Sharpe, MDD and excess vs EqualWeight. Record runtime per batch.
- Exit criteria:
  - [x] >= 1,000 random portfolios per strategy per evaluated universe (or the measured reason it was not viable).
  - [x] Legacy vs corrected side-by-side table for every scenario.
- Validation: standard commands + runs; determinism test (same seed → identical trial metrics).

### Phase 10 — Search-space inference, walk-forward, factor regressions

- Delivery: commits on `develop`, one task per commit.
- Files: `strategies/ranking.py` (PO2/PO3/PO4 per dossier v7: weights ∝ max(0.01, score), ∝ 1/vol63,
  ∝ max(0.01, score)/vol63, normalised; F13), new `validation/inference.py` (SPA, Reality Check,
  deflated Sharpe, Holm/BH, centered bootstrap, Newey–West OLS in stdlib), `validation/independent.py`
  (all S01–S11, U_PIT, 2026 partial fold), new `validation/ranking_ic.py`, tests,
  `results/independent-audit/inference/*.json`, `research/independent-audit/INFERENCE.md`.
- Approach: rerun the 144-config grid (4 selectors x 6 PO x {N5 at 1/3/6/12 months, N10/N15
  quarterly}) on legacy U34 and corrected U_PIT; SPA and RC vs SPY and vs EqualWeight; deflated
  Sharpe for S01–S11; Holm/BH on primary hypotheses; FF5 + Mom regressions; frozen-rule yearly folds;
  selection walk-forward; ranking IC/ICIR/quintiles with annual non-overlapping cohorts.
- Exit criteria:
  - [x] SPA/RC p-values for both grids; deflated Sharpe table; Holm/BH table; FF alphas with NW t-stats.
  - [x] Selection walk-forward chained OOS vs the in-sample winner.
  - [x] Unit tests reproduce known values (Holm example, OLS on synthetic data, SPA under a null fixture).
- Validation: standard commands + runs.

### Phase 11 — Final report, verdicts, scores

- Delivery: commits on `develop`, one task per commit.
- Files: `research/independent-audit/REPORT.md` (+ links to the phase documents),
  `results/independent-audit/summary.json`, `results/independent-audit/frozen/prospective-v1.json`
  (frozen strategy versions + code commit for any future prospective test), update `README.md`,
  `validation/README.md`, `DATA_SOURCES.md` (new sources: FSDS, cik-lookup, submissions pagination,
  sp500-data repo files), this plan `Status: Done`.
- Report sections (mission order): executive summary; problems found (P0–P3, status); fixes made;
  data and coverage (sources, versions, checksums, limits, name-by-name link); reproduction method;
  original vs reproduced (legacy table); updated results (corrected, all windows, labelled
  studied/unseen); strategy comparison (CAGR, total return, MDD, Sharpe, Sortino, Calmar, turnover,
  costs, sector exposure, concentration, final capital); statistical evidence and limits; per strategy
  keep/improve/abandon with evidence for AND against and the verdict; new hypotheses (with economic
  rationale, untested); Fin Lab integration architecture recommendation (from dossier VI, updated with
  what was learned: separate legacy/corrected engines, PIT contract, security master, run manifests,
  research-only API); 0–100 scores with the rubric and the statement that scores are not success
  probabilities; what could not be confirmed and why; follow-ups (CI for Python tests F16, prospective
  test protocol).
- Exit criteria:
  - [x] Every number in REPORT.md traces to a committed aggregate with run_id + run.json sha256.
  - [x] Every strategy S01–S11 has legacy status, corrected status, final verdict and five scores.
  - [x] Blocks and unconfirmed items listed explicitly.
- Validation: standard commands; a script check that every run_id cited exists in
  `results/independent-audit/**`.

## Risks

- **SEC access** may still be refused (403) or throttled; mitigation: stop, record, continue non-SEC
  work; no UA rotation. Large companyfacts (multi-MB) handled by gzip streaming.
- **Yahoo** may require cookies/crumb or block; mitigation: no bypass; legacy rerun on sp500-data
  prices with the deviation recorded (A1 already measures this effect).
- **FSDS availability/format** may differ from expectation; verify on one file first; fallback to
  current SIC (flagged) and partial A5.
- **Identity mapping** of dead issuers may stay incomplete; mitigation: manual overrides with EDGAR
  evidence; coverage threshold drives "inconclusive for data" rather than silent drops.
- **Data vintage**: reconstructed inputs differ from lost originals; legacy divergences may remain
  partly unexplained; reported as a residual, never tuned away.
- **Runtime** in pure Python for random portfolios and the 144 grid; mitigation: cached panel,
  multiprocessing, profiling before adding numpy.
- **Disk**: guard aborts below 5 GiB free; FSDS streamed and deleted.
- **Interpretive risk**: concentrated top-5 from a ~300-name universe is a different portfolio than
  top-5 from ~22 names; the report separates "same rule" from "same portfolio character" and shows
  N sensitivity.
- **Forking paths in the audit itself**: all variants and windows are frozen in Phase 1; any addition
  is versioned and logged; all runs (including negative ones) are reported.

## Out of scope

Deployment, Fin Lab/MCP integration, paper or live trading, broker connections, CI workflow creation
(proposed as a follow-up for F16), new strategy search or parameter optimisation, intraday/Alpaca
experiments, the pre-2001 and technical-momentum families of the dossier (except as context),
publishing any raw or derived market/fundamental data.

## Log

<!-- One line per session or pause: date, what was done, what is left, what the next agent must know. -->

- 2026-12-11 — Planning stage (Opus): plan written after reading the full dossier and all research
  code. Grilling was finished in the main session; the technical decisions below were taken
  autonomously (non-interactive rule): question → recommended answer → answer and reason.
  - D1 Where do machine-readable outputs go? → `results/independent-audit/` → accepted: already
    excluded from Biome, so JSON/CSV need no formatter changes; Markdown in `research/independent-audit/`.
  - D2 END date given the clock moved past midnight (now 2026-12-11)? → freeze a rule, not a date →
    accepted: END = last session present in Yahoo SPY and sp500-data and closed >= 6 h before
    acquisition; expected 2026-12-10 (the orchestrator's 2026-12-09 was correct at its time).
  - D3 Acceptance-time availability rule? → acceptance date (NY) strictly before the signal date,
    fallback filed + 1 business day → accepted: conservative, simple, matches the strict `<` already in
    `validation/pit_data.py:145`.
  - D4 Historical SIC source? → SEC Financial Statement Data Sets `sub.txt` → accepted: legitimate,
    filing-level SIC and acceptance time; fallback current SIC flagged.
  - D5 SEC raw storage? → gzip per file with stored and content hashes → accepted: keeps companyfacts
    for ~780 CIKs under ~1 GB.
  - D6 S09 legacy prices? → `prices.parquet` rows with `source='yahoo'` (dossier QARP text) →
    accepted; deviation from the reported SPY 58,469 vs 58,420 is a known data-source effect.
  - D7 Multi-class issuers in U_PIT? → one label per CIK (longest membership), others flagged →
    accepted: avoids double-counting fundamentals.
  - D8 Coverage threshold for "inconclusive for data"? → 75% of member-dates with verified identity,
    price window and a prior 10-K → accepted; rule-based ineligibility (e.g. financials without
    OperatingIncomeLoss) is reported separately, not counted as missing data.
  - D9 Latest-session compositions in Git? → tickers, ranks, weights and factor percentiles only →
    accepted: derived research signals, no raw prices or fundamental values.
  - D10 Add numpy? → no until profiling shows need → accepted: keeps the dependency surface minimal.
  - D11 Random portfolios for ensembles? → replicate sleeve topology with random selectors → accepted:
    "comparable" means same constraints, not only same N.
  - Planner checks run (scratchpad, no repo data): sp500-data release metadata and README
    (nightly, prices to 2026-12-09, 1,742 ever-members, delisted recovered, `close` basis varies by
    source); current membership labels reproduce the dossier 34-cohort as an ordered subsequence of
    the 2013 hash order (positions 0–69), supporting F01; 781 labels intersect 2013-01-02→ (86
    suffixed). No SEC request was made by the planner.
  - Left: everything from Phase 1. Next agent: start Phase 1; do not inspect any stock result before
    the protocol commit.
- 2026-12-11 — Delivery model changed by the user mid-planning: no per-phase branches or stacked PRs;
  commits directly on `develop`; optional branch/PR only where review helps (recommended for Phase 7).
- 2026-12-11 — Phase 1 done (implementation stage). No backtest run, no stock result inspected, no
  data fetched. Commits: `af414be` (findings), `a55c0fc` (protocol and checkpoints), `44531cc`
  (test), `e395b82` (F24 fix). Frozen sha256:
  protocol-v1.json `f3641afa9e57d528168005672a6956f080909aafc3de73fdcfbe1913e00701fe`,
  checkpoints-v1.csv `6419969912df4b8ece54ce3ae93b384cae2cc7e8903ce61c9f09aad4fd2a01e0` (1168 rows).
  Validation: `pnpm check` passed (Biome, 6 files); `pnpm typecheck`, `pnpm test`, `pnpm build` exit 0
  but ran zero tasks; Python 3.11.15, duckdb 1.4.3, 48 tests passed (39 existing + 9 new).
  - Corrections to the findings table above (kept as written; `AUDIT_FINDINGS.md` has the verified
    version): wrong line references in F02 (`validation/independent.py:65-72`, `:137-139`), F06
    (`ingestion/core.py:35-43`, `:155-158`), F08 (`ingestion/core.py:28`, `backtesting/run.py:22`),
    F09 (`strategies/ranking.py:6-19`), F13 (`strategies/ranking.py:34-51`), F15
    (`validation/independent.py:21-23`, `:43`), F19 (`backtesting/corrected.py:10-27`); F01: some
    financials (GL, AON, BEN, WY) are in the cohort; F12: the v6 and v7 figures of S07 are identical,
    so the effect on S08 is probably negligible; F16: `pnpm test` runs no test at all; F26: the NAV
    differences are about USD 0.01 and 0.03, not zero. F09, F10, F11, F18 and F25 are only partly
    confirmed. F01 hash positions were reproduced on the planner's local membership file.
  - Open points in protocol v1 (PROTOCOL.md section 12), not decided: deciding block length for the
    "refuted" bound (Phase 8); S08 eligibility in the corrected engine (Phase 8); formula and
    priority of the legacy "inconclusive for data" rule (Phase 3, before any result is looked at).
  - Left: Phases 2-11. `.venv` exists locally (gitignored).
- 2026-12-11 — Protocol v2 frozen before any Phase 2 acquisition and any stock result, settling the
  three v1 open points (decided by the orchestrator): "refuted" needs both 21- and 63-session
  bootstraps, else inconclusive; S08 keeps v6 eligibility when corrected (v7 as sensitivity); legacy
  "inconclusive for data" only replaces "not reproduced" (mean eligible off 21.75 by > 5%, or a
  cohort name with no usable fundamentals or prices). protocol-v2.json sha256
  `09e0d23b2b73fdbd37b5e3ba3cc26873b6bd90154168e7ef5316d496275a34f4`; v1 untouched.
- 2026-12-11 — Phases 2-3 (implementation stage). Both are Blocked; no stock strategy has been run
  and no stock result has been seen.
  - **Block:** at about 00:23 UTC the SEC acquisition command was refused by the local
    `cc-plugin-privacy` plugin of the agent session, because it carried a personal contact. This is
    not an SEC refusal: no request reached sec.gov, so there is no HTTP status. The agent did not
    work around it. `SEC_USER_AGENT` was not set in the agent environment.
  - **To unblock**, the user runs this (in a terminal, or with `!` in the session), replacing the
    placeholder. The value must contain a space and an e-mail address and is never written to disk:
    `SEC_USER_AGENT="<research name> <contact e-mail>" .venv/bin/python -m ingestion.core --snapshot core34-v2 --profile core --seed-market market34-v2 --end-exclusive 2026-12-10 --accept-source-terms`
  - **Then**, from a clean tree:
    1. `.venv/bin/python -m ingestion.normalize --raw data/raw/core34-v2 --out data/normalized/core34-v2`
    2. `.venv/bin/python -m ingestion.validate --snapshot data/normalized/core34-v2 --report data/validation/core34-v2.json`
    3. `.venv/bin/python -m ingestion.source_manifest --snapshot core34-v2 --out results/independent-audit/sources/core34-v2.json`, then commit it (the run refuses a dirty tree).
    4. `.venv/bin/python -m backtesting.run --dataset core34-v2 --periods protocol --out data/runs/legacy-core34-v2`
    5. `.venv/bin/python -m validation.parity --run data/runs/legacy-core34-v2/run.json --out results/independent-audit/legacy/core34-v2.json`
    6. `.venv/bin/python -m validation.legacy_diagnostics --dataset core34-v2 --comparison results/independent-audit/legacy/core34-v2.json --out results/independent-audit/legacy/core34-v2-diagnostics.json`
    7. Write `research/independent-audit/LEGACY_REPLICATION.md` from those two files.
  - **Done:** `sp500-v1` and `market34-v2`, END 2026-12-09 (acquisition started
    2026-12-11T00:22:53Z, under six hours after the 12-10 close, and sp500-data ends 12-09), both
    `passed_with_warnings` with 0 errors; source manifests committed. SPY 58,420.57 and QQQ
    101,880.24 on R (reported 58,420.54 and 101,880.20). 4,505 Yahoo sessions to 2026-11-30 (DG
    4,286) and all FF5/FF12 counts match.
  - **Not tested on real data:** SEC normalisation and validation. Real facts may trip a check (for
    example a filing date before the period end); investigate and report before changing any rule.
  - **Deviations:** the parity report is written straight to `results/` as the committed aggregate
    (the plan named `data/runs/.../comparison.json`); it lists checkpoint
    rows it cannot compute (PO2-PO4 until Phase 10, QARP until Phase 6, labels outside S01-S11) as
    `not_computed` with the reason. `pnpm typecheck`, `test` and `build` run zero tasks.
- 2026-12-11 — Phases 2-3 done. The user acquired `core34-v2` (END 2026-12-09) in their own shell; no
  SEC request was made by the agent.
  - Validation first failed on 2 real facts dated after their filing (McCormick cash, NRG shares:
    filer context typos). The rule was not changed: normalisation 1.2 keeps such facts in
    `sec_quarantined_facts`, validation reports them and fails if anything else is there. No legacy
    feature changes. The failed report stays in `data/validation/core34-v2.failed-normalize-1.1.json`.
  - Run `legacy-core34-v2` (commit `6299a98`), run.json sha256
    `c8d88b26435a64b8b5d41680222e01cbce6c50b33f761c84cfb772a6cee52db5`: S01-S08, S10, S11, SPY, QQQ
    and EqualWeight reproduced; 517 checkpoint rows within tolerance, 0 divergent; 23/23 structural
    items pass; no parity bug fix; legacy engine unchanged.
  - Deviations: variants V1-V10 were run for all strategies (`--all-variants`), although the protocol
    only asks for divergent ones (none); the parity aggregate gained `window_results`.
  - Validation: 69 Python tests pass; `pnpm check` passes (6 files); `pnpm typecheck`, `test` and
    `build` exit 0 and run zero tasks.
  - Left: Phases 4-11. Phase 4 needs new SEC downloads (submissions pages, FSDS, cik-lookup), which
    again require the user's shell.
- 2026-12-11 — Phase 4, part 1 (implementation stage). No request was made to sec.gov, no mapping
  result over the universe exists and no strategy was run.
  - Done: `names-v1` (sp500-data `wiki_changes.csv`, `perma_names_report.txt`); FSDS reader;
    security-master mapping rules; one resumable command, `ingestion.sec_run`, for every SEC download
    of Phases 4 and 5 (company_tickers, cik-lookup, FSDS `sub.txt` 2009q1 onwards, submissions with
    all pages, companyfacts); 781 universe labels with price coverage (1,765,305 of 1,765,424
    member-sessions priced); U34 corporate-action table (differences above 0.5 pp only on nine
    spin-off dates); `DATA_COVERAGE.md` part 1.
  - Verified only on synthetic data: the SEC command end to end (in-memory sec.gov), FSDS zips and
    `sub.txt`, the FSDS URL pattern (a web search agrees; not requested), submissions page files, the
    cik-lookup format. Checked on real local data: the submissions main documents of the 34 (parser,
    UTC reading of acceptance times, 33 of 34 verified by current ticker; VIAV, departed and without
    a published name, stays `no_independent_name`), the universe and name inputs and the reuse of
    the 34 companyfacts files.
  - Choices beyond the plan, fixed before any mapping result, are listed in `DATA_COVERAGE.md`
    section 3 (FSDS instance-prefix candidates, name sources, override check). `.gitignore` now keeps
    `results/independent-audit/coverage`.
  - **User step** (own terminal, repo root, `<email>` replaced; about 7-10 GB of transfer, at most
    1 GB on disk, 20-90 minutes; rerun the same command if it says INCOMPLETE; a leftover
    `data/staging/*.lock` after a killed process must be removed first):
    `SEC_USER_AGENT="quant-research research <email>" .venv/bin/python -m ingestion.sec_run --accept-source-terms`
  - **Then** (no network): `.venv/bin/python -m ingestion.security_master`; read the printed summary
    (acceptance share >= 95%, FSDS agreement as UTC, header, unavailable quarters); write
    `results/independent-audit/sources/{sec-index-v1,fsds-v1,sec-submissions-v1,sec-universe-v1}.json`
    with `ingestion.source_manifest --raw-only`; commit those, the master CSV and summary; complete
    `DATA_COVERAGE.md` section 3 and the Phase 4 exit criteria. Overrides, if added, need one more run
    only for CIKs not already downloaded. Then Phase 5 (normalise `sec-universe`, PIT dataset).
  - Tests: 86 Python tests pass; `pnpm check` passes (6 files).
- 2026-12-11 — Phases 4 and 5 done (implementation stage). The user ran `ingestion.sec_run`
  (`sec-universe-v1`; 0 failed, 11 unavailable). No request to sec.gov by the agent and no strategy
  backtest on the universe.
  - Mapping: 725 of 781 labels `verified_auto`, 51 ambiguous, 5 unmapped; 97.0% of member-sessions;
    acceptance times 42,129 of 42,130; FSDS agrees with the UTC reading (42,345 of 42,348). No
    override added.
  - PIT: `sp500pit-v1` and `pit34-v1` built on a clean tree; factor panel 16.5 s on 16 workers
    (pit34 1.8 s), equal to the direct computation. Coverage on R 94.7%; v7 eligible 49.0% of
    member-dates. Disk free 10.4 GiB. 101 Python tests pass; `pnpm check` passes (`typecheck`, `test` and `build` exit 0 and run no task).
  - Deviations: `PITData.signals` no longer aborts (statuses per member; `min_coverage` only flags,
    which also changes `validation/independent.py`, to be reworked in Phase 10); the panel has no
    change-detection cache (not needed); removals are known the day before they take effect;
    `pit34-v1` keeps the legacy current-ticker CIKs; new finding F27 (one CFO tag). The data-build
    choices are listed in `DATA_COVERAGE.md` section 4.1.
  - **Open decision, to take before any Phase 7 or 8 result:** (a) manual overrides for the
    ambiguous labels (mostly parent against subsidiary, for example AGN, AET, ESRX, RTN, TWX,
    VIAB) and the unnamed ones (AES, EA, TAP, WRK); the planned mechanism, not used so far; (b)
    successor registrants (XOM has no history at all; 24,048 member-sessions in 16 labels) need
    predecessor CIKs by date, which the frozen mapping rule excludes: changing it is a new, logged
    rule version. Either change means rebuilding the security master (into a new `--out`), the PIT
    dataset, panel and coverage; all documents needed are already downloaded for the candidates,
    predecessor CIKs may need checking.
  - Left: Phases 6-11.
- 2026-12-11 — Protocol v3 frozen, before any strategy result on the broader universe and before the
  rebuild (decided by the orchestrator, on data coverage only): reviewed identity overrides (42
  labels); predecessor and successor registrants linked by date in the corrected engine (27 candidate
  pairs, with a legal and an accounting test); operating cash flow falls back to the
  continuing-operations tag in the corrected engine only. v2 unlinked stays as a sensitivity.
  protocol-v3.json sha256
  `d7f550bac6415ad9c2fb4122f973e12c2bdec0f19e22fafb634206b66acb01b1`; v1 and v2 untouched.
  Coverage-only gap check before freezing (member-dates on R with no primary-tag fact in 400 days):
  cfo 9,050 (7,622 have the continuing tag), op 17,769 (14,388 have a pre-tax income tag), cl
  14,174, rev 8,931 (5,726 have another revenue tag), cash 3,579 (1,874), asset 1,421, ni 1,394.
  Only the cfo tag was accepted as a fallback: pre-tax income, goods-only or tax-inclusive revenue
  and cash without equivalents are different measures.
- 2026-12-11 — Protocol v3 applied (commits `8e0c09b`, `092216a`, `cc337aa`, `3f27281`, `72b5e74`,
  `ea20296`, `eff689e`): security master, PIT data and factor panel rebuilt (`security-master-v2`,
  `sp500pit-v2`, `pit34-v2`, `panel-sp500pit-v2`; the v2 datasets are untouched). Coverage on R 94.7%
  to 98.9%, v7 eligible 49.0% to 61.1% (51.1% with the primary cash flow tag only). 40 of 42 overrides
  verified, 17 of 27 successor pairs linked (`DATA_COVERAGE.md` section 5). For the next agent: 900 of
  4,202 periods filled only by the fallback tag also report discontinued operating cash flow, so the
  tag is not always the whole-company figure; the rule was applied as decided. VTRS uses the Upjohn
  carve-out for 2019-12 to 2020-11 (no successor notice, not linked).
  Optional, user only, to get the missing predecessor documents (9 submissions, 11 company facts), from
  the repository root: `SEC_USER_AGENT="<research name> <contact e-mail>" .venv/bin/python -m
  ingestion.sec_run --accept-source-terms`; then normalise into `sec-universe-v2-r13` and rebuild the
  master, PIT data, panel and coverage as version `v3`.
- 2026-12-11 — Phase 6 done: S09 and controls replicated with legacy rules (run `legacy-s09`, commit
  `3fc357f`). S09 not reproduced by 0.014 pp over the CAGR bound; nothing was tuned. The data rule of
  the verdict was applied to the 150-name cohort and its reported mean of 45.4 eligible names (an
  interpretation fixed before the run); it does not apply. Deviations from the phase text: a separate
  command (`python -m validation.qarp_replication`) instead of `backtesting.run --strategy S09`, which
  is tied to the 34-name datasets; prices from `daily_prices_sp500.parquet` (`source='yahoo'`);
  `core34-v2.json` is unchanged and still lists S09 as `not_run`.
- 2026-12-11 — Phase 7 done (commits `ab50520`, `9fddd5d` and the docs commit), directly on `develop`
  instead of the optional PR branch. Run `attribution-v3`, report `ATTRIBUTION.md`. A0 reproduces the
  legacy runs and the last step equals the corrected engine. Company selection (A8, A9) is the largest
  cause; effects are strongly order dependent. S09 gap: 0.42 pp matches the annual-10-K reading of the
  cohort filter (76 names; a diagnostic, not adopted, verdict unchanged), 0.59 pp unexplained. The A11
  limitation (900 of 4,202 fallback periods) is recorded and the frozen rule kept. Corrected U_PIT figures
  on R and 2026 are now known: Phases 8-10 must not tune anything to them. Left: Phases 8-11.
- 2026-12-11 — Dataset v3 and Phase 8 done. The user downloaded the predecessor documents (28 new, 0
  failed, 11 unavailable: the same as before); no SEC request by the agent. Datasets `security-master-v3`,
  `sp500pit-v3`, `pit34-v3` under the unchanged protocol v3 rules (24 successor pairs linked, 3 fail the
  comparatives test). Ladder rerun `attribution-v3-d3`: small changes, same conclusions. Corrected run
  `corrected-v3` (commit `613b11d`), report `CORRECTED_RESULTS.md`. Price check: five held moves beyond
  50% in a day, none corroborable locally; DF 2013-05-24 is suspect (possible unadjusted distribution);
  BBBY-202305 has a price gap treated as a halt in S09-EW. Nothing was tuned or removed. All corrected
  results are now known: Phases 9 and 10 must not tune anything to them. Left: Phases 9-11.
- 2026-12-11 — Phase 9 done (commit `eb79591` for the code; results and report in the next commit). Run
  `robustness-v3`, report `ROBUSTNESS.md`: 45 strategy-universe sets of 1,000 random portfolios, 0 failed
  runs, base runs equal the committed results. The existing engines were fast enough (about 25 ms per
  sleeve), so no second engine. Deviations: new module `validation/robustness_audit.py` (the API still calls
  `validation.robustness`); S11 has no frequency or phase scenarios. For Phase 11: `summary.json` holds the
  bootstrap and random-portfolio inputs of the refutation condition (met on U_PIT by S01, S03, S05, S09, S10,
  S11 through the percentile branch) and the scenario share of the robustness score. Left: Phases 10-11.
- 2026-12-11 — Phase 10 done (commits `5eaaf2c`, `bfd70d2`, `cc64a77`, `529bfab`). Runs `inference-v3` and
  `legacy-core34-v2-p10`, report `INFERENCE.md`. Reality Check and SPA do not reject on either 144 grid
  (p >= 0.31); smallest Holm p on U_PIT 0.88, so no strategy can be "supported"; legacy selection
  walk-forward trails all 144 fixed configurations, U_PIT 16.22% against 21.34% for the in-sample winner;
  97 PO2-PO4 checkpoint rows now computed (95 within tolerance, 2 reported only). Deviations: folds in
  `validation/inference_run.py` (`validation/independent.py` not reworked); runner modules `ranking_ic.py`
  and `inference_run.py`; PO2-PO4 parity from a rerun of the legacy protocol (committed Phase 3 file
  unchanged); one dry run of the uncommitted runner, with identical aggregates. For Phase 11:
  `multiplicity.json` has `supported_inputs`; verdicts, scores and the F02/F13/F15 status remain. Left:
  Phase 11.
- 2026-12-11 — Phase 11 partly done. Verdicts and the frozen score rubric are applied by
  `validation/final_report.py` to `results/independent-audit/summary.json`: 6 refuted (S01, S03, S05,
  S09, S10, S11), 5 inconclusive (S02, S04, S06, S07, S08), none supported. `frozen/prospective-v1.json`
  and `corrected/rolling_12m.json` written; stale finding statuses, README, validation README and
  DATA_SOURCES updated. Choices made with the results known: findings counted for methodological quality
  (the rubric saturates at 0 for all), U_PIT as the score universe, economic rationale values and the
  keep/improve/abandon rule. **Not done:** `REPORT.md`. The implementation sub-agent's file tool refused
  to write the report template, so it was handed back to the orchestrator; the four `ReportTests` are
  skipped until it exists. Then: render, run the tests, update the two "report not written" sentences
  (audit README, root README), tick the Phase 11 criteria and set the status to Done.
- 2026-12-11 — Phase 11 closed by the orchestrator: report template written from the sub-agent hand-back, `REPORT.md` rendered and checked, 177 tests pass. The number checker now ignores section numbers and dated security labels. Unmet mission items are listed in REPORT.md section 17 (data end 2026-12-09, S09 not reproduced, no PRs, no CI, no human review).
