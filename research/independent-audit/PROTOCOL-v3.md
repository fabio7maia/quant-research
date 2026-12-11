# Independent audit: frozen protocol v3

Frozen on 2026-12-11, after the legacy replication on the 34-name cohort and before any strategy
result on the broader universe (U150, U_PIT or a subset) existed. The three changes were decided on
data-coverage evidence only. v1 and v2 stay unchanged and their runs are kept.

- File: `results/independent-audit/frozen/protocol-v3.json`
- sha256: `d7f550bac6415ad9c2fb4122f973e12c2bdec0f19e22fafb634206b66acb01b1`
- Supersedes: `results/independent-audit/frozen/protocol-v2.json`, sha256
  `09e0d23b2b73fdbd37b5e3ba3cc26873b6bd90154168e7ef5316d496275a34f4`

Everything not listed here is as in [PROTOCOL-v2.md](PROTOCOL-v2.md): strategies, windows,
universes, legacy rules, statistics, the 75% coverage threshold and the verdict rules.

## Changes

1. **Identity overrides.** `datasets/security_master_overrides.csv`
   (sha256 `9f19939e1f1242d669c9a26f11341159a7be97229a08ec701c0cc6cf6cf8bb56`) maps ambiguous and
   unmapped labels on identity evidence only. Parent against subsidiary: the registrant whose common
   stock was the index member; unsure stays unmapped. The override check (a periodic report inside
   the membership) is unchanged.
2. **Successor registrants** (corrected engine only). Pairs in `datasets/successor_links.csv`
   (sha256 `7e30d8d07e232d3e592f44951e7c58382ee9b7368c8364b5bb5d5b6a2f266c3e`) are linked only when
   - the successor filed a successor-issuer notice (8-K12B, 8-K12G3 or 8-K15D5) in 2010 or later,
     whose first acceptance date since 2009 is the succession date; and
   - at least 10 factor-tag periods ended before that date are reported by both, with at least 80%
     of the successor's values (first filed from the succession date, within 450 days) within 1% of
     the predecessor's (last filed before it).

   Predecessor filings accepted before the succession date and successor filings accepted on or
   after it are used; earlier successor filings (shells) are ignored. A filing is never used before
   its acceptance. A pair that fails or lacks documents is not linked and is reported.
3. **Operating cash flow** (corrected engine only). Per period, among filings visible at the signal
   date, `NetCashProvidedByUsedInOperatingActivities` is used when it exists, otherwise
   `NetCashProvidedByUsedInOperatingActivitiesContinuingOperations`. A comparison chain may combine
   periods from either tag. The legacy rule is unchanged and is still reported on the universe.
   Limitation: over the mapped CIKs, 4,202 periods have only the fallback tag and 900 of them also
   report a nonzero discontinued operating cash flow, so for those the two tags do not mean the same.
   No other factor input got a fallback.

## Sensitivities and ladder

- `unlinked_v2`: the v2 dataset (no overrides, no linking, primary tag only).
- `primary_tag_only`: v3 identity and linking with the primary tag only.
- Ladder: steps A0-A9 are unchanged; A10 (overrides and linking) and A11 (cash flow fallback) are
  added after A9.
