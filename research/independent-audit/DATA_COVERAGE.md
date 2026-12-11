# Data coverage, part 1

Written in Phase 4, before the SEC downloads of that phase. It covers what needs no SEC data. No
strategy was run. The data is reconstructed from the sources in
`results/independent-audit/sources/`.

## 1. Universe labels and prices

Universe: every `membership_intervals` label of sp500-data (snapshot `sp500-v1`) that intersects
2013-01-02 to 2026-12-09: **781 labels** (the plan expected about 781), 86 of them with a `-YYYYMM`
suffix. Name by name: `results/independent-audit/coverage/universe_labels_v1.csv`
(`python -m ingestion.security_master --pre-sec`).

| Measure | Value |
|---|---|
| Member-sessions (SPY calendar, from 2013-01-02) | 1,765,424 |
| Member-sessions with a positive `adj_close` | 1,765,305 (all but 119) |
| Labels with at least one unpriced member-session | 59 |
| Labels with fewer than 253 price sessions before first membership | 91 |
| Closed memberships (departed) | 278 |
| Departed labels with no issuer name published by sp500-data | 12 |

Price presence is not price correctness: sp500-data was not checked against an independent source
for 2025-2026.

## 2. Corporate actions, U34 (finding F17)

Daily total returns of the 34 names from 2013-01-02, Yahoo (`market34-v2`) against sp500-data
(`sp500-v1`), 3,506 common sessions per name and no session present in only one source. Tables:
`coverage/corporate_actions_u34_events.csv` and `coverage/corporate_actions_u34_names.csv`
(`python -m validation.corporate_actions`).

Days with a difference above 0.5 pp, all of them spin-off dates (difference is Yahoo minus
sp500-data):

| Name | Date | Difference (pp) |
|---|---|---|
| A | 2014-11-03 | +1.72 |
| EBAY | 2015-07-20 | -1.75 |
| YUM | 2016-11-01 | -2.85 |
| CAG | 2016-11-10 | -0.70 |
| PNR | 2018-05-01 | -1.19 |
| BBWI | 2021-08-03 | -4.71 |
| ZBH | 2022-03-01 | +0.92 |
| GE | 2023-01-04 | -0.51 |
| MMM | 2024-04-01 | +1.09 |

WY, one of the four names the plan listed, shows no day above 0.5 pp (maximum 0.11 pp). The ratio
of the two total returns over the whole window stays between -4.4% (BBWI) and +1.7% (A).

Which source is right on these dates is not established: neither was checked against a third one.
The effect on strategies is measured by ladder step A1 (Phase 7).

## 3. Identity, acceptance times and historical SIC

**Pending.** The code is written and tested on synthetic documents only; no SEC document of this
phase has been downloaded. The mapping rules are fixed in `ingestion/security_master.py`. They are
those of the plan, with these choices made before any mapping result:

- Names compared after dropping legal-form words (the plan's list plus "incorporated",
  "corporation", "limited" and "and") and EDGAR state tags.
- Issuer names come from `wiki_changes.csv` (matched by ticker and date, within 90 days of the
  membership edge, else inside the membership), `perma_ids.csv` and `perma_names_report.txt`.
  `crsp_identity.csv`, named in the plan, has no company names.
- A current member may also be verified against the title of its current ticker. A departed label
  needs an independent name; without one it stays `ambiguous` or `unmapped`.
- Candidates are tried in order: current ticker, name match, then (an addition to the plan) the
  ticker prefix of XBRL instance file names in the Financial Statement Data Sets. One verified
  candidate at a level wins; two or more at the same level are `ambiguous`.
- A manual override needs an EDGAR URL and a periodic report inside the membership; a name
  difference is allowed and noted.
- One CIK per label. A successor registrant whose reports start more than 400 days after the
  membership (clipped to 2013-01-02) is noted; predecessor CIKs are not merged.
- The multi-class rule applies only to labels of one CIK whose memberships overlap.

Acceptance times in the submissions documents are read as UTC. On the 34 submissions already held
in `core34-v2`, that reading gives the same filing date for filings accepted by 17:30 New York time
(1,204 of 1,205 10-K and 10-Q filings) and a later one afterwards (115 of 119). The build also
compares them with the FSDS acceptance times.
