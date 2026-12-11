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
| [ATTRIBUTION.md](ATTRIBUTION.md) | Ladder from the legacy replication to the corrected rules, and the S09 gap |
| [CORRECTED_RESULTS.md](CORRECTED_RESULTS.md) | Corrected evaluation: every strategy and control on five universes and all windows, latest session, price data quality |
| [ROBUSTNESS.md](ROBUSTNESS.md) | Costs, positions, calendars, contributor exclusion, bootstraps, random portfolios and regimes |
| [INFERENCE.md](INFERENCE.md) | The 144-configuration search tests, multiple testing, deflated Sharpe, factor regressions, walk-forward and ranking tests |
| [DATA_COVERAGE.md](DATA_COVERAGE.md) | Universe data coverage: prices, identity, point-in-time dataset, restatements and survivorship |

Machine-readable files are in `results/independent-audit/`; `frozen/` holds the protocol and the
reported checkpoints, `sources/` the snapshot source manifests, `coverage/` the name-by-name
data coverage, `legacy/` the replication aggregates, `attribution/` the ladder, `corrected/` the
corrected evaluation, `robustness/` the robustness aggregates and `inference/` the inference
aggregates. `summary.json` holds the legacy and corrected status, final verdict and the five rubric scores
of every strategy, with their inputs; `frozen/prospective-v1.json` freezes the rules for a possible
prospective observation (a record only, no paper trading). Both are written by
`python -m validation.final_report`.

[REPORT.md](REPORT.md) is the final report (European Portuguese), rendered from
`validation/report_template.md`; do not edit it by hand. Nothing here is a validation of any strategy.

`frozen/prospective-v2.json` supersedes `prospective-v1.json`, which is kept byte-identical (v2 records its
sha256). It only clarifies the universe: v1 names U34 (S09: U150) in each strategy and U_PIT in its rules;
U_PIT applies, and the original value is kept in `original_universe`. No other rule or parameter changes.
