# Local reconstruction

Run from the repository root with Python 3.10+ after reviewing DATA_LICENSES.md. All downloaded files stay under ignored data/raw/. Examples:

```sh
export SEC_USER_AGENT="Your research organization your-contact@example.org"
python -m ingestion.download --snapshot sec-rebuild-001 --end-exclusive 2026-12-10 --source sec --accept-source-terms
python -m ingestion.download --snapshot daily-rebuild-001 --end-exclusive 2026-12-10 --source yahoo --source indices --source sp500 --source french --accept-source-terms
```

--end-exclusive is required: it is the day after the last session wanted (END). Use --symbols and --start for other historical cohorts/windows documented in the dossier (e.g. ^GSPC ^DJI ^NDX for indices). Defaults are the 34-name cohort plus SPY/QQQ from 2009-01-01. A download is not a validated dataset. Check schema, actual dates, duplicates, ticker identity, split basis, errors and coverage. The importer is new and has not been run end-to-end in this PR. No automatic retry of partial snapshots; use a new snapshot ID. No licenses are granted by the script.

Alpaca SIP: use your authorized account through Fin Lab or Alpaca Historical Stock Bars API, request 15Min raw bars for NVDA/QQQ/SMH and the exact date windows in the dossier, page through all results, preserve UTC timestamps, feed and adjustment, restrict regular US market sessions with America/New_York timezone. Record permissions and entitlement. No keys or restricted bars in Git. The Alpaca downloader and canonical Parquet conversion are follow-up work.

The original session caches are not available. These commands create reconstructed snapshots, not the original snapshots used in the published experiments.

## SEC access

The requester identification is read only from the `SEC_USER_AGENT` environment variable (a name and
a contact). It is sent to sec.gov over HTTPS only and never written to files, manifests or messages.
Requests are limited to 5 per second; 401/403 stops the run and is recorded in the staging manifest.
SEC documents are stored gzip-compressed, with the stored and the decompressed checksums in the
manifest. Every download aborts if it would leave less than 5 GiB of disk free.

SEC facts whose period ends after their own filing date (filer context typos) cannot be known-at-date
values. Normalisation keeps them unchanged in `sec_quarantined_facts.parquet`, outside the facts
table; validation lists them as a warning and fails if the quarantine holds anything else.

## Research snapshots

```sh
python -m ingestion.core --snapshot sp500-v1 --profile sp500 --end-exclusive 2026-12-10 --accept-source-terms
python -m ingestion.core --snapshot market34-v2 --profile market --end-exclusive 2026-12-10 --accept-source-terms
python -m ingestion.core --snapshot core34-v2 --profile core --seed-market market34-v2 --end-exclusive 2026-12-10 --accept-source-terms
python -m ingestion.source_manifest --snapshot core34-v2 --out results/independent-audit/sources/core34-v2.json
```

## SEC universe downloads (audit Phases 4 and 5)

One resumable command makes every SEC download of the security master and of the universe
fundamentals:

```sh
SEC_USER_AGENT="<research name> <e-mail>" .venv/bin/python -m ingestion.sec_run --accept-source-terms
```

It needs the local snapshots `sp500-v1`, `names-v1` and, to reuse the 34 companyfacts files,
`core34-v2`. It writes `sec-index-v1` (tickers and CIK name list), `fsds-v1` (`sub.txt` of every
Financial Statement Data Sets quarter; the zips are deleted), `sec-submissions-v1` and
`sec-universe-v1` (companyfacts). Allow about 7 GB of transfer, 1 GB of disk and 30-90 minutes.
Running it again requests only what is missing; a missing document (404) is recorded in the
manifest as unavailable. Afterwards, with no network:

```sh
.venv/bin/python -m ingestion.security_master
```

writes `data/derived/security-master-v1/` (acceptance times, sector events) and the name-by-name
coverage in `results/independent-audit/coverage/`. Mapping overrides go in
`datasets/security_master_overrides.csv` and need an EDGAR evidence URL.
