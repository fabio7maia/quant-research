# Local reconstruction

Run from the repository root with Python 3.10+ after reviewing DATA_LICENSES.md. All downloaded files stay under ignored data/raw/. Examples:

```sh
export SEC_USER_AGENT="Your research organization your-contact@example.org"
python ingestion/download.py --snapshot sec-rebuild-001 --source sec --accept-source-terms
python ingestion/download.py --snapshot daily-rebuild-001 --source yahoo --source indices --source sp500 --source french --accept-source-terms
```

Use --symbols and --start/--end-exclusive for other historical cohorts/windows documented in the dossier (e.g. ^GSPC ^DJI ^NDX for indices). Defaults are the 34-name cohort plus SPY/QQQ, 2009-01-01 through November 2026. A download is not a validated dataset. Check schema, actual dates, duplicates, ticker identity, split basis, errors and coverage. The importer is new and has not been run end-to-end in this PR. No automatic retry of partial snapshots; use a new snapshot ID. No licenses are granted by the script.

Alpaca SIP: use your authorized account through Fin Lab or Alpaca Historical Stock Bars API, request 15Min raw bars for NVDA/QQQ/SMH and the exact date windows in the dossier, page through all results, preserve UTC timestamps, feed and adjustment, restrict regular US market sessions with America/New_York timezone. Record permissions and entitlement. No keys or restricted bars in Git. The Alpaca downloader and canonical Parquet conversion are follow-up work.

The original session caches are not available. These commands create reconstructed snapshots, not the original snapshots used in the published experiments.
