# Independent audit: frozen protocol v2

Frozen on 2026-12-11, before any stock result was produced or inspected and before any Phase 2 data
was acquired. v2 settles the three open points of [PROTOCOL.md](PROTOCOL.md) section 12. Everything
else is identical to v1. v1 and its hash stay as they were.

Machine-readable form (this is the authority if the two differ):

- File: `results/independent-audit/frozen/protocol-v2.json`
- sha256: `09e0d23b2b73fdbd37b5e3ba3cc26873b6bd90154168e7ef5316d496275a34f4`
- Supersedes: `results/independent-audit/frozen/protocol-v1.json`, sha256
  `f3641afa9e57d528168005672a6956f080909aafc3de73fdcfbe1913e00701fe`

The reported checkpoints are unchanged (`checkpoints-v1.csv`). Runs made under this audit record the
v2 hash.

## Amendments

### 1. Block length of the "refuted" rule (corrected status)

The refutation condition of v1 section 10 is evaluated once with the 21-session block bootstrap and
once with the 63-session block bootstrap. "Refuted in corrected version" requires it under both. If
the two disagree, the corrected status is "inconclusive".

### 2. S08 eligibility in the corrected engine

S08 keeps v6 eligibility (no volatility requirement), which is its original rule. The v7 result is
reported next to it as a sensitivity. All other strategies keep v7 (S09 keeps the QARP rules).

### 3. Legacy "inconclusive for data"

It can only replace "not reproduced"; "reproduced" and "partially reproduced" keep their status. It
applies when any of these holds:

- `abs(mean_eligible / 21.75 - 1) > 0.05`, where `mean_eligible` is the mean number of v7 eligible
  names over the monthly signals whose execution date is between January 2013 and November 2026;
- any of the 34 cohort names has no usable fundamentals at all (no fact the legacy engine reads:
  `factors.engine.TAGS`, us-gaap, USD, forms 10-K, 10-Q and amendments);
- any of the 34 cohort names has no usable prices at all (no positive adjusted close in the dataset
  of the run).
