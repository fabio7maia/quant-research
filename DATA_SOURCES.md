# Source catalog and reconstruction

Historical results are reported checkpoints, not freshly reproduced results. Original session caches were not retained. Reconstructed snapshots must receive new IDs and must not be described as identical to original inputs.

| ID | Source | Used for |
|---|---|---|
| historical-indices | https://github.com/fja05680/dow-sp500-100-years | DJA.csv, SP500.csv; turn-of-year seasonality |
| sp500-history | https://github.com/Johnbrick123/sp500-data/releases/tag/data | prices.parquet, membership_intervals.parquet, no_trade_days.csv, exit_gaps.csv |
| sec-facts | https://data.sec.gov/api/xbrl/companyfacts/ | filing-date-aware fundamentals |
| sec-tickers | https://www.sec.gov/files/company_tickers.json | current ticker/CIK mapping; survival bias |
| sec-submissions | https://data.sec.gov/submissions/ | SIC and company identity; current SIC not historical |
| sec-fsds | https://www.sec.gov/files/dera/data/financial-statement-data-sets/ | `sub.txt`: SIC and acceptance time of each XBRL filing |
| sec-cik-lookup | https://www.sec.gov/Archives/edgar/cik-lookup-data.txt | issuer name to CIK, for departed issuers |
| sp500-names | https://github.com/Johnbrick123/sp500-data/releases/tag/data | wiki_changes.csv, perma_names_report.txt: issuer names used to verify mappings |
| yahoo-chart | https://query1.finance.yahoo.com/v8/finance/chart/ | daily adjusted closes, raw close, split events; benchmark SPY/QQQ |
| french-library | https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html | monthly factor portfolios and SIC industry mapping |
| sec-submissions-pages | https://data.sec.gov/submissions/ (`filings.files[]` pages) | acceptance time of older filings |
| sp500-repo | https://github.com/Johnbrick123/sp500-data | repository files at a recorded commit: spinoffs.csv, corporate_action_overrides.csv, perma_ids.csv and related identity files |
| sec-filing-documents | https://www.sec.gov/Archives/edgar/data/ | filing index, main document and EX-2/EX-99 exhibits of the 8-K and merger filings listed in `datasets/sec_document_requests.csv` (data-integrity evidence) |
| alpaca | https://docs.alpaca.markets/docs/historical-stock-data-1 | 15-minute SIP bars, NVDA, QQQ, SMH; restricted |

For exact windows, cohort selection, filters, factor formulas and simulation conventions see [dossier](research/Fin_Lab_Dossier_Replicacao_Independente.md). Data rights: [DATA_LICENSES.md](DATA_LICENSES.md).
