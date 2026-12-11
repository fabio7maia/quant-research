# Independent audit

Scientific audit of the quantitative research in this repository. Plan and status:
[docs/plans/independent-quantitative-audit.md](../../docs/plans/independent-quantitative-audit.md).

| Document | Content |
|---|---|
| [AUDIT_FINDINGS.md](AUDIT_FINDINGS.md) | Findings F01-F27 with evidence, severity and status |
| [PROTOCOL.md](PROTOCOL.md) | Frozen protocol v1: windows, strategies, universes, rules, statistics, verdicts |
| [PROTOCOL-v2.md](PROTOCOL-v2.md) | Protocol v2: the three v1 open points, settled before any stock result |
| [PROTOCOL-v3.md](PROTOCOL-v3.md) | Protocol v3: identity overrides, successor registrants and cash flow fallback, before any universe result |
| [LEGACY_REPLICATION.md](LEGACY_REPLICATION.md) | Legacy replication of S01-S08, S10, S11 and controls on reconstructed data |
| [DATA_COVERAGE.md](DATA_COVERAGE.md) | Universe data coverage: prices, identity, point-in-time dataset, restatements and survivorship |

Machine-readable files are in `results/independent-audit/`; `frozen/` holds the protocol and the
reported checkpoints, `sources/` the snapshot source manifests, `coverage/` the name-by-name
data coverage and `legacy/` the replication aggregates. So far only the legacy replication on the 34-name cohort has been run; it is not a
validation of any strategy.
