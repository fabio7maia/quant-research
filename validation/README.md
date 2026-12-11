# Independent validation

1. Freeze strategy IDs, universe and snapshot checksums before looking at results.
2. Replicate SPY/QQQ and S01–S05 with original eligibility and fee-sizing rules; compare first signal, holdings, turnover, NAV and CAGR.
3. Separately correct filing timestamps, split/share basis, ticker identity, historical sector mapping, delistings and fee sizing. Never conflate parity with corrected results.
4. Test untouched historical constituents, block-resampled confidence intervals and calendar phases. 2026 has already been observed and is not a pristine holdout.
5. Compare market and equal-weight baselines, random portfolios matched for size and costs, and factor exposures. Preserve failed experiments.
6. Gate any future paper deployment on documented independent evidence. No live trading in this repository.

See research/Fin_Lab_Prompt_Segunda_Opiniao.md.

## Audit modules

The [independent audit](../research/independent-audit/README.md) uses `parity`, `legacy_diagnostics`,
`qarp_replication`, `attribution`, `robustness_audit`, `inference_run` and `final_report`.

```sh
python -m validation.final_report            # verdicts and scores from the committed aggregates
python -m validation.final_report --check    # fail if the committed outputs are stale
python -m validation.final_report --rolling  # needs the local data/runs/corrected-v3
```

The older `robustness` and `independent` commands remain for the research API and the curated cohort; they
are not the audit's results.
