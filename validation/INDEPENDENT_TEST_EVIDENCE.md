# PR6 executed verification (2026-12-10)

Python 3.11 / DuckDB 1.4.3. Tested engine and protocol code from commit 830efb5cd47e9b74a87f4eb6cf7a9d66619e0d96, with the fixture SQL alias corrected as included in this follow-up commit.

`python -m unittest discover -s tests -v`: **29 tests passed**, exit code 0; test execution 2.720 s. All 23 previous regression tests continue to pass, plus six new tests.

- Exact post-fee target allocation and cash reconciliation.
- Historical membership availability cutoff (same-day disclosure unavailable).
- Deterministic disjoint cohort split, Holm adjustment and centered bootstrap tests.
- Explicit zero terminal settlement, stale halt and failure on unexplained missing held price.
- Halted execution target not replaced or silently reallocated.
- Complete synthetic curated dataset: 48 security IDs, six calendar years of artificial weekday prices and synthetic fundamentals, one rolling fold (2021–23 development, 2024 test), five frozen candidates plus three controls, 100% synthetic eligibility coverage, all inference records generated, plan mismatch rejected, tampered Parquet rejected. Removing an execution-day quote did not change the previous signal.

First execution exposed a reserved SQL keyword in the synthetic fixture; the alias was corrected and all six new tests and the complete 29-test suite rerun successfully. No real historical independent dataset, real stock strategy replication or independent alpha result is claimed. The synthetic input uses artificial weekdays rather than an authoritative exchange calendar and cannot establish empirical performance. The prior SEC access blocker remains; the independent input additionally requires historical security identities, sector/membership availability and documented terminal settlements, not merely the common34 snapshot.

No licensed raw data or broker orders included.
