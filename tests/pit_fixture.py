"""A tiny synthetic validation.pit_data contract. Values are invented for software tests."""
import datetime as dt
import json
from pathlib import Path

from ingestion import security_master as sm
from ingestion.normalize import digest
from validation.pit_build import SCHEMA
from validation.pit_data import AUDITS


def sessions(first=dt.date(2019, 1, 1), last=dt.date(2020, 6, 30)):
    return [first + dt.timedelta(days=i) for i in range((last - first).days + 1)
            if (first + dt.timedelta(days=i)).weekday() < 5]


def write(root, days, tables, optional=("identity", "annual_reports", "exclusions")):
    """tables {name: [tuples]} for every SCHEMA table; prices {id: {day: value}} under "prices"."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    core = [n for n in SCHEMA if n not in ("identity", "annual_reports", "exclusions")] + list(optional)
    for name in core:
        columns = [c for c, _ in SCHEMA[name]]
        sm.parquet(root / (name + ".parquet"), SCHEMA[name],
                   [dict(zip(columns, r)) for r in tables.get(name, [])])
    sm.parquet(root / "sessions.parquet", [("session_date", "DATE")], [dict(session_date=d) for d in days])
    sm.parquet(root / "prices.parquet",
               [("security_id", "VARCHAR"), ("session_date", "DATE"), ("total_return_close", "DOUBLE")],
               [dict(security_id=t, session_date=d, total_return_close=v)
                for t, p in tables["prices"].items() for d, v in sorted(p.items())])
    artifacts = [dict(path=p.name, bytes=p.stat().st_size, sha256=digest(p)) for p in sorted(root.glob("*.parquet"))]
    (root / "manifest.json").write_text(json.dumps(dict(
        schema_version="independent-v1", price_basis="total_return_units_usd", kind="synthetic",
        snapshot_id="fixture", source_audit={k: "synthetic fixture" for k in AUDITS}, artifacts=artifacts)))
    return root
