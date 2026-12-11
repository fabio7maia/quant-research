# Data coverage

Part 1 (sections 1-3, Phase 4), part 2 (section 4, Phase 5) and the protocol v3 rebuild (section 5).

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

## 4. Point-in-time dataset (Phase 5)

No strategy was run. Commands, in order (no network): `ingestion.normalize --profile partial` on
`sec-universe-v1`, `validation.pit_build`, `factors.panel`, `validation.pit_coverage`,
`validation.pit_audit`.

### 4.1 Datasets (local, `data/pit/`)

`sp500pit-v1` (all 781 labels, identity from the security master) and `pit34-v1` (the frozen cohort
with its legacy current-ticker CIKs, VIAV included, for the Phase 7 ladder), both under the
`independent-v1` contract of `validation/pit_data.py`.

| Table (`sp500pit-v1`) | Rows |
|---|---|
| sessions (2009-01-02 to 2026-12-09) | 4,512 |
| prices (labels, SPY, QQQ) | 2,977,455 |
| fundamental facts | 1,052,445 |
| sector events | 43,029 |
| halts and settlements | 8,631 |

Choices made in code before any coverage number was computed, where the protocol leaves the detail
open:

- A membership is known on its effective date; a removal the day before it. Neither makes a name
  eligible earlier than a same-day reading would.
- A series that ends while the name can still be held is settled at its last close on the next
  session (124 labels). Two exit-gap cases (SIVB, SBNY) settle at the next real trade.
- A session without a price inside a series is a halt (8,481 label-sessions, almost all while not
  a member); no price is imputed.
- Several facts for the same period on the same day: the latest accepted filing wins
  (34 periods had different values).
- 29 fact rows had no acceptance time and use the session after the filing date.
  3 facts with the wrong period type were dropped.
- Price window: prices at s, s-21, s-252 and every session s-63 to s.
- Acceptance and sector dates are dates: a filing counts from the day after it was accepted.

Checks: the factor panel (three availability modes, 187 signal dates) equals the direct computation
of `PITData` on all 168 monthly signals; on `pit34-v1` the `filed <= s` mode gives a mean of 21.75
eligible names (15 to 27), the dossier checkpoint, and the acceptance-time mode 21.68. The panel
builds in under 20 seconds on 16 workers; it has no change-detection cache, which was not needed.

### 4.2 Coverage against the frozen 75% threshold

Covered: verified CIK, price window and a 10-K available before the signal date. Eligible: the v7
rule (v6 gives the same counts). Monthly signals, 2013-01 to 2026-12; one share class per issuer.

| Year or window | Member-dates | Covered | Share | Eligible v7 | Share |
|---|---|---|---|---|---|
| 2013 | 5,999 | 5,335 | 88.9% | 2,386 | 39.8% |
| 2014 | 6,000 | 5,387 | 89.8% | 2,144 | 35.7% |
| 2015 | 6,005 | 5,438 | 90.6% | 2,036 | 33.9% |
| 2016 | 6,011 | 5,547 | 92.3% | 1,992 | 33.1% |
| 2017 | 6,011 | 5,636 | 93.8% | 2,059 | 34.2% |
| 2018 | 6,011 | 5,704 | 94.9% | 2,289 | 38.1% |
| 2019 | 6,003 | 5,769 | 96.1% | 2,893 | 48.2% |
| 2020 | 6,000 | 5,819 | 97.0% | 3,485 | 58.1% |
| 2021 | 6,000 | 5,853 | 97.5% | 3,777 | 62.9% |
| 2022 | 6,000 | 5,836 | 97.3% | 3,781 | 63.0% |
| 2023 | 6,000 | 5,845 | 97.4% | 3,781 | 63.0% |
| 2024 | 6,000 | 5,857 | 97.6% | 3,779 | 63.0% |
| 2025 | 5,999 | 5,900 | 98.4% | 3,824 | 63.7% |
| 2026 | 6,000 | 5,925 | 98.8% | 3,864 | 64.4% |
| R (2013-2025) | 78,039 | 73,926 | 94.7% | 38,226 | 49.0% |
| R, U_UNSEEN | 50,793 | 48,340 | 95.2% | 25,597 | 50.4% |
| R, U_SEEN | 27,246 | 25,586 | 93.9% | 12,629 | 46.4% |

**Coverage on R is 94.7%, above the threshold, so the corrected status will not be "inconclusive for
data".** The lowest year is 88.9%. Uncovered member-dates (all signals) by first reason: no verified
CIK 2,534, no prior 10-K 1,493, no price window 161. 546 member-dates of a second
share class are outside the counts; 1,227 use the current SIC.

Coverage is not eligibility. Only half of the member-dates are eligible: between 165 and
330 names per date (mean 250.54); no date has fewer than five. So a test on this universe
can conclude about the rules as frozen, applied to the part of the S&P 500 they can score, not about
the whole index. 272 of 769 labels are never eligible.

### 4.3 Why so many names are not eligible

Two causes are rules, not missing downloads. Banks, insurers and others report no
`OperatingIncomeLoss` or no current liabilities. And the frozen tag list has only
`NetCashProvidedByUsedInOperatingActivities` for operating cash flow, while many filers used
`NetCashProvidedByUsedInOperatingActivitiesContinuingOperations` for several years (finding F27).
Spot check on single signals: members lacking CashQuality or CFOGrowth, and among them those whose
companyfacts show the continuing-operations tag filed in the previous 200 days:

| Signal month | Members | Lacking a CFO factor | Of which filed the other tag |
|---|---|---|---|
| 2013-07 | 500 | 205 | 92 |
| 2016-07 | 501 | 268 | 180 |
| 2018-07 | 501 | 245 | 109 |
| 2021-07 | 500 | 131 | 23 |
| 2025-07 | 500 | 129 | 24 |

AAPL, ABBV and AME are examples in 2016. The tag list is not changed.

### 4.4 Never covered (54 of 769 labels with member-dates; member-dates in brackets)

- no verified CIK, 49 labels: AABA (54), ADT-201604 (41), AES (168), AET-201811 (72), AGN (89), AGN-201503 (27), AMTM (2), BBBY-202305 (55), BEAM-201404 (17), BRCM-201601 (38), CA-201811 (71), CB-201601 (37), CCE (41), CMCSK-201512 (3), CVC-201606 (42), DD-201708 (57), DF (5), DNB (52), DTV-201507 (31), EA (164), ESRX-201812 (72), FOXA-201903 (75), FRC (52), HNZ-201306 (6), HOT-201609 (45), IPG (155), JCI-201609 (45), JCP (12), KRFT-201507 (31), LO-201506 (30), MON-201806 (66), MWV-201507 (31), NE-202102 (31), OKTA (1), PAYC (74), RTN (88), SBNY (15), SEDG (24), SOLS (2), TAP (165), TSS (81), TWLO (2), TWX-201806 (66), VIAB (84), VIAV (12), VYLR (2), WIN (28), WRK (108), WYND (65).
- too little price history or no 10-K yet (recent listing or short membership), 4 labels: BXLT-201606 (11), FDXF (6), HONA (6), VNT (5).
- no 10-K of the mapped CIK, 1 label: XOM (168).

12 labels have no monthly member-date of their own (second share classes, memberships of a few
days): they stay in the dataset and in `coverage/pit_coverage_by_name.csv`, which gives every label
with its counts and reasons. `coverage/pit_coverage_by_date.csv` gives every signal date.
The largest partial gaps are the successor registrants of section 3.3.

### 4.5 Restatements

(CIK, tag, period) with more than one value across filings, verified CIKs, the tags the factors read.
Change is the last filed value against the first. 3.7% of the revised periods involve a
different value in an amendment form; the rest are restated in later regular filings.

| Factor input | Periods | Revised | Revised among repeated | Median change | Changes above 5% |
|---|---|---|---|---|---|
| all | 454,106 | 7.9% | 11.1% | 1.2% | 30.1% |
| asset | 42,541 | 5.6% | 16.7% | 0.2% | 4.6% |
| cash | 63,544 | 4.5% | 6.3% | 0.5% | 33.1% |
| cfo | 42,146 | 8.9% | 11.1% | 1.2% | 25.7% |
| cl | 35,482 | 3.3% | 10.8% | 0.5% | 13.4% |
| ni | 136,322 | 6.8% | 8.4% | 0.9% | 26.8% |
| op | 56,261 | 14.2% | 16.7% | 2.6% | 37.3% |
| rev | 77,810 | 10.7% | 13.8% | 1.9% | 37.7% |

The largest relative changes among material values are all in one tag, cash including restricted
cash (CME, KDP, ICE), which points to a change in what the line includes rather than to corrections
of errors (not checked in the filings). The list is in `coverage/restatements.json` (no raw values).

### 4.6 Original cohort rules and survivorship (F01, F09)

Applied to today's SEC ticker table: 150 sampled, 110 mapped (dossier 110), 79 with operating income
by 2013 (dossier 76). "First 50 mapped, then operating income" gives exactly the 34 dossier names,
all at hash positions 0 to 69. Dropped names: 40 not in the current ticker table,
31 without operating income by 2013 (`coverage/cohort_rules.csv`).

Equal weight of fixed groups, 2013-2025, quarterly, no fees, corrected exit rules. A diagnostic, not
a strategy; `coverage/survivorship.json`.

| Group | Names | CAGR | Maximum drawdown | Mean names held |
|---|---|---|---|---|
| 150 sample, kept by the original filters | 79 | 12.73% | -39.3% | 73.3 |
| 150 sample, dropped | 71 | 12.54% | -44.0% | 40.5 |
| dropped: not in the current ticker table | 40 | 16.81% | -41.5% | 13.4 |
| dropped: no operating income by 2013 | 31 | 11.60% | -44.9% | 27.1 |
| 150 sample, all | 150 | 12.67% | -40.6% | 113.8 |
| first 50 mapped: the dossier cohort of 34 | 34 | 13.41% | -38.1% | 30.7 |
| first 50 mapped: the other names of the same hash span | 36 | 11.37% | -47.0% | 20.6 |

In the 150 sample the kept names beat the dropped ones by only 0.19 pp a year: the dead names
(mostly acquired, settled at the last close) did well and the survivors without operating income did
worse. Against the other names of its own hash span, the dossier cohort of 34 is ahead by
2.04 pp a year. This measures the groups, not what any strategy would have picked from them.

### 4.7 Limits

- Prices are not checked against an independent source; there are no CRSP delisting returns.
- Membership announcement dates are unknown.
- sp500-data labels are not permanent identifiers; one CIK per label (successor gaps, section 3.3).
- 56 labels have no verified identity and no override was added.

## 5. Protocol v3 rebuild (before any universe strategy result)

[PROTOCOL-v3.md](PROTOCOL-v3.md) adds reviewed identity overrides, successor registrants and the
operating cash flow fallback to the corrected engine. Sections 1-4 describe v2, which stays as the
`unlinked_v2` sensitivity (`data/pit/sp500pit-v1`, files in `coverage/`). v3 files are in
`results/independent-audit/coverage/v3/`. No new download was made.

Commands (no network): `ingestion.normalize --profile partial` (the fallback tag added to the
allowlist), `ingestion.security_master --out data/derived/security-master-v2 --results
results/independent-audit/coverage/v3 --name security_master`, `validation.pit_build --version v2
--derived security-master-v2 --facts sec-universe-v1-r13`, `factors.panel`,
`validation.pit_coverage` (and once more with `--primary-tag-only`).

### 5.1 Identity

| Status | v2 | v3 |
|---|---|---|
| verified automatically | 725 | 725 |
| verified by override | 0 | 40 |
| ambiguous / unmapped | 51 / 5 | 15 / 1 |
| share of member-sessions verified | 97.0% | 99.8% |

Left: AMTM, ARNC-202308, MBC, OKTA, RKT, SN, SOLS, TWLO, VYLR (identity is clear, but no periodic
report falls inside the short or very recent membership, which the frozen override check requires);
FRC and SBNY (banks that report to the FDIC, no SEC periodic report); AIRC, FCPT, FTRE (memberships
of a few days, same check); AABA and WYND (override recorded, filings not downloaded).

### 5.2 Successor registrants (`coverage/v3/successor_links.csv`)

Of 27 reviewed pairs, 17 are linked, 1 fails the comparatives test and 9 lack predecessor
documents. Baker Hughes fails as it should (0 of 37 periods match: the new company's accounts are
those of GE Oil & Gas). Not linked until downloaded: Westar (EVRG), Ferguson plc (FERG), Praxair
(LIN), Walgreen (WBA), Endo Health (ENDP), RF Micro (QRVO), Actavis Inc (AGN), and the company
facts of the former Apollo (APO) and Marvell (MRVL).

No successor notice, so not linked: Viatris/Mylan (VTRS), DXC/CSC, Perrigo plc (PRGO) and DIRECTV.
VTRS is a known defect in both versions: from 2019-12 to 2020-11 the mapped registrant reports the
Upjohn business before the merger, not Mylan, the index member.

### 5.3 Coverage and eligibility (v7), monthly signals

`primary` is v3 identity and linking with the primary cash flow tag only (the legacy input rule).

| Year or window | Covered v2 | Covered v3 | Eligible v2 | Eligible primary | Eligible v3 |
|---|---|---|---|---|---|
| 2013 | 88.9% | 97.5% | 39.8% | 44.2% | 52.7% |
| 2014 | 89.8% | 98.0% | 35.7% | 39.5% | 54.1% |
| 2015 | 90.6% | 98.0% | 33.9% | 37.2% | 55.7% |
| 2016 | 92.3% | 98.0% | 33.1% | 35.9% | 56.1% |
| 2017 | 93.8% | 98.7% | 34.2% | 36.4% | 55.9% |
| 2018 | 94.9% | 99.3% | 38.1% | 40.4% | 57.8% |
| 2019 | 96.1% | 99.1% | 48.2% | 50.4% | 62.4% |
| 2020 | 97.0% | 99.2% | 58.1% | 59.4% | 64.6% |
| 2021 | 97.5% | 99.6% | 62.9% | 64.0% | 66.7% |
| 2022 | 97.3% | 99.3% | 63.0% | 64.1% | 66.8% |
| 2023 | 97.4% | 99.6% | 63.0% | 64.3% | 67.1% |
| 2024 | 97.6% | 99.4% | 63.0% | 64.1% | 67.2% |
| 2025 | 98.4% | 99.8% | 63.7% | 64.7% | 67.7% |
| 2026 | 98.8% | 99.5% | 64.4% | 64.7% | 66.5% |
| R | 94.7% | 98.9% | 49.0% | 51.1% | 61.1% |
| R, U_UNSEEN | 95.2% | 98.7% | 50.4% | 52.4% | 62.6% |
| R, U_SEEN | 93.9% | 99.3% | 46.4% | 48.7% | 58.4% |

Eligible names per signal date go from 165-330 (mean 250.5) to 251-341 (mean 307.6). Member-dates on
R fall from 78,039 to 77,994 because two second share classes are now recognised. Labels never
covered fall from 54 to 13.

### 5.4 Other single-tag inputs

Counted before freezing v3, on member-dates of R with a verified identity (75,542), as no fact of
the input's tags filed in the previous 400 days; then how many of those have another tag.

| Input | Missing | With another tag | Tags found | Fallback in v3 |
|---|---|---|---|---|
| Operating cash flow | 9,050 | 7,622 | continuing operations | yes |
| Operating income | 17,769 | 14,388 | two pre-tax income tags | no: a different measure |
| Current liabilities | 14,174 | 0 | none | no |
| Revenue | 8,931 | 5,726 | goods only, tax-inclusive, lease, utility and other revenue | no: not the same total |
| Cash | 3,579 | 1,874 | cash without equivalents, cash and due from banks, cash and short-term investments | no: different content |
| Assets | 1,421 | 0 | none | no |
| Net income | 1,394 | 0 | none of the candidates | no |

The operating cash flow fallback is not always exact: of 4,202 (registrant, period) pairs with only
the continuing-operations tag, 900 also report a nonzero discontinued operating cash flow.

## 6. Dataset v3: the missing predecessor documents (protocol v3 unchanged)

The user downloaded the missing predecessor documents (no SEC request by an agent): `sec-submissions-v2`
(17 new documents, 9 predecessor CIKs) and `sec-universe-v2` (11 new company facts), checksums in
`sources/sec-submissions-v2.json` and `sources/sec-universe-v2.json`. Run totals: 28 downloaded, 0
failed, 11 unavailable. The 11 are the same as in section 3.6: FSDS `2026q4` and the company facts of
CIKs 0000005907 (AT&T CORP), 0000027500 (DEAN HOLDING), 0000067686 (PHARMACIA), 0000082267 (RAYTHEON
CO), 0000784681 (CSC HOLDINGS), 0000795581 (UNUM CORP), 0000798943 (NABORS), 0001013761 (AETNA),
0001021387 (HISTORIC TW) and 0001304559 (SLM Holdings). They were not requested again, so the new
manifests do not repeat them; the earlier manifests are the record.

Rebuild (no network): `ingestion.normalize --profile partial` into `sec-universe-v2-r13`,
`security_master` into `security-master-v3`, `pit_build --version v3` (`sp500pit-v3`, `pit34-v3`),
`factors.panel` and `pit_coverage` (also `--primary-tag-only`). Files:
`coverage/dataset-v3/`. The rules, overrides and successor pairs are those of protocol v3; only the
inputs grew. The v2-input datasets and files of section 5 are kept.

| Measure | Section 5 | Dataset v3 |
|---|---|---|
| Successor pairs linked / comparatives fail / documents missing | 17 / 1 / 9 | 24 / 3 / 0 |
| Labels verified by override | 40 | 42 (AABA and WYND added) |
| Verified share of member-sessions | 99.8% | 99.9% |
| Covered member-dates on R | 98.9% | 99.1% |
| Eligible v7 on R | 61.1% | 61.4% (51.3% with the primary cash flow tag only) |
| Covered / eligible on R, U_UNSEEN | 98.7% / 62.6% | 98.8% / 62.8% |
| Eligible names per signal date, mean (range) | 307.6 (251-341) | 309.1 (255-341) |
| Labels never covered | 13 | 11 |

Newly linked: APO, EVRG, FERG, LIN, MRVL, QRVO, AGN (Actavis). Walgreen (WBA, 26 of 40 comparative
periods match) and Endo Health (ENDP, 22 of 39) now have their documents and fail the accounting test,
as Baker Hughes does; they stay unlinked. Never covered: AMTM, BXLT-201606, FDXF, FRC, HONA, OKTA,
SBNY, SOLS, TWLO, VNT, VYLR (short memberships, or banks without SEC periodic reports).
