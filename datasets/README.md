# Dataset layout

Local-only inputs under `data/raw/<snapshot-id>/`. Use a new snapshot ID for each collection, never overwrite a frozen snapshot. Commit only reviewed manifests without confidential URLs/credentials, schemas and data explicitly cleared for redistribution. Large cleared artifacts may be published as GitHub release assets; licensed assets remain in access-controlled storage if the provider permits it.

Canonical tables proposed (not yet implemented):
- daily_prices: instrument_id, session_date, open, high, low, close, adjusted_close, volume, source, snapshot_id
- intraday_bars: instrument_id, timestamp_utc, timeframe, open, high, low, close, volume, feed, adjustment, snapshot_id
- fundamental_facts: cik, taxonomy, tag, unit, period_start, period_end, filed_date, accession, form, value, snapshot_id
- universe_membership: instrument_id, universe, start_date, end_date_exclusive, source
- corporate_actions: instrument_id, effective_date, action_type, ratio, amount, source
- sector_classification: instrument_id, taxonomy, sector, valid_from, valid_to, source

Keep raw and adjusted prices distinct. Map historical identities using permanent identifiers, not ticker strings alone. Validate unique keys, splits, missing sessions and delistings. Point-in-time queries must respect actual publication availability.
