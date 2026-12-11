# Data coverage, part 1

Written in Phase 4. Sections 1 and 2 need no SEC data and were written before the SEC downloads;
section 3 was added after them. No strategy was run. The data is reconstructed from the sources in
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

The SEC documents were downloaded by the user with `ingestion.sec_run` (no SEC request was made by
an agent). Snapshots and checksums: `sources/sec-index-v1.json`, `fsds-v1.json`,
`sec-submissions-v1.json`, `sec-universe-v1.json`. Build: `python -m ingestion.security_master`
(no network). Name by name: `coverage/security_master_v1.csv`; totals:
`coverage/security_master_v1_summary.json`.

### 3.1 Mapping rules

Fixed in `ingestion/security_master.py` before any mapping result:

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

**No override was added** (`datasets/security_master_overrides.csv` is empty): the results below are
those of the automatic rules alone.

### 3.2 Mapping result

| Measure | Value |
|---|---|
| Labels | 781 |
| `verified_auto` | 725 (92.8%): current ticker 594, name match 126, XBRL instance prefix 5 |
| `ambiguous` / `unmapped` | 51 / 5 |
| Member-sessions of verified labels | 97.0% (52,679 member-sessions are not verified) |
| Mapped CIKs | 719 |

| Status | Reason | Labels | Names |
|---|---|---|---|
| ambiguous | multiple_verified_candidates | 19 | ADT-201604, AET-201811, AGN, AGN-201503, BBBY-202305, BRCM-201601, CB-201601, CCE, CVC-201606, DF, DNB, DTV-201507, ESRX-201812, KRFT-201507, MON-201806, NE-202102, RTN, TWX-201806, VIAB |
| ambiguous | name_mismatch | 12 | BEAM-201404, CA-201811, DD-201708, HNZ-201306, HOT-201609, IPG, JCP, LO-201506, PAYC, SEDG, TSS, WIN |
| ambiguous | no_independent_name | 9 | AES, EA, FCPT, FTRE, JCI-201609, MWV-201507, TAP, VIAV, WRK |
| ambiguous | no_periodic_report_in_membership | 11 | AMTM, ARNC-202308, FRC, MBC, OKTA, RKT, SBNY, SN, SOLS, TWLO, VYLR |
| unmapped | no_candidate | 2 | CMCSK-201512, FOXA-201903 |
| unmapped | no_independent_name | 3 | AABA, AIRC, WYND |

The 12 `no_independent_name` labels have no name published by sp500-data; several are large and
left the index in 2026 or were removed without a record (AES, EA, TAP, WRK, JCI-201609, WYND, AABA).
Some `name_mismatch` cases are effects of the frozen name rule, not doubts about the company (IPG:
"Companies" is not a dropped word; PAYC: "Paycom" against "Paycom Software"). Most
`multiple_verified_candidates` cases are a parent and a subsidiary or successor that both file.

### 3.3 Successor registrants (verified, but years of history missing)

The mapped CIK is the current holding company; its filings start after the membership does, so the
earlier years are uncovered. Member-sessions before the first periodic report of the mapped CIK:

| Label | First periodic period | Member-sessions without history |
|---|---|---|
| XOM | 2026-06-30 | 3,392 |
| SKYD | 2025-03-31 | 3,079 |
| BLK | 2024-09-30 | 2,955 |
| APA | 2021-03-31 | 2,075 |
| VTRS | 2019-12-31 | 1,761 |
| XRX | 2019-06-30 | 1,634 |
| DIS | 2019-03-30 | 1,571 |
| CI | 2018-12-31 | 1,509 |
| LIN | 2017-09-30 | 1,196 |
| BKR | 2017-03-31 | 1,069 |
| AVGO | 2018-05-06 | 1,006 |
| DXC | 2017-01-31 | 734 |
| GOOGL | 2015-09-30 | 691 |
| MDT | 2015-01-23 | 518 |
| WBA | 2014-11-30 | 482 |
| GOOG | 2015-09-30 | 376 |

Total 24,048 member-sessions (1.4%). XOM is the largest: the 2026 holding company replaced the CIK
that filed from 1993 to 2026, so XOM has no history at all in the corrected universe. This follows
the frozen rule and is a known hole. Spot check of the verified mappings (departed labels mapped by
current ticker, name matches, XBRL-prefix matches, successor notes, shared CIKs) found no label
mapped to an unrelated company.

### 3.4 Acceptance times

42,129 of 42,130 10-K/10-Q accessions with facts of the mapped CIKs have an acceptance time (99.998%,
required 95%). Against the FSDS acceptance times, 42,345 of 42,348 matched filings agree within two
minutes when the submissions value is read as UTC, and none when read as New York time.

### 3.5 Historical SIC

71 FSDS quarters, 2009q1 to 2026q3. 718 mapped CIKs have filing-level SIC history, 1 falls back to
the current SIC of its submissions document, none is without SIC. Filings after 2026q3 use the last
known SIC.

### 3.6 Unavailable documents (11)

HTTP 404 on 2026-12-11:

- FSDS `2026q4` (quarter not yet published).
- companyfacts of 10 CIKs: 0000005907 AT&T CORP, 0000027500 DEAN HOLDING CO, 0000067686 PHARMACIA
  CORP, 0000082267 RAYTHEON CO, 0000784681 CSC HOLDINGS LLC, 0000795581 UNUM CORP, 0000798943
  NABORS INDUSTRIES INC, 0001013761 AETNA INC, 0001021387 HISTORIC TW INC, 0001304559 SLM Holdings.
  None is the mapped CIK of a label: they are other candidates of T, DF, MON-201806, RTN, CVC-201606,
  UNM, NBR, AET-201811, TWX-201806 and SLM.
