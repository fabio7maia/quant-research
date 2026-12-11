"""Local datasets only: the audit engines see the same inputs and signals on v4 as on v3.

Compares equality only; no value is printed. Names with a price override may differ.
"""
import csv
import datetime as dt
import tempfile
import unittest
from pathlib import Path

import duckdb

from factors import panel
from ingestion.normalize import digest
from validation.pit_data import OPTIONAL_TABLES, TABLES, PITData

PIT = Path("data/pit")
PANEL_V3 = Path("data/derived/panel-sp500pit-v3")
AUDIT_TABLES = [*TABLES, "identity", "annual_reports", "exclusions"]
PAIRS = (("sp500pit-v3", "sp500pit-v4"), ("pit34-v3", "pit34-v4"))
HAS_DATA = all((PIT / n / "manifest.json").is_file() for pair in PAIRS for n in pair) and (PANEL_V3 / "manifest.json").is_file()


def overridden(name):
    with Path("datasets", name).open(newline="", encoding="utf-8") as f:
        return {r["label"] for r in csv.DictReader(f)}


@unittest.skipUnless(HAS_DATA, "needs the local datasets data/pit/*-v3, *-v4 and the v3 panel (never in Git)")
class V4AgainstV3(unittest.TestCase):
    def test_audit_tables_differ_only_in_overridden_names(self):
        prices, settlements = overridden("price_overrides.csv"), overridden("settlement_overrides.csv")
        con = duckdb.connect()
        self.addCleanup(con.close)
        for old, new in PAIRS:
            for name in AUDIT_TABLES:
                columns = {**TABLES, **OPTIONAL_TABLES}[name]
                paths = [str(PIT / n / (name + ".parquet")) for n in (old, new)]
                changed = prices if name == "prices" else prices | settlements if name == "trading_events" else set()
                where = "" if name == "sessions" else " WHERE NOT list_contains(?, security_id)"
                for a, b in (paths, paths[::-1]):
                    query = (f"SELECT count(*) FROM (SELECT {columns} FROM read_parquet(?){where} EXCEPT ALL "
                             f"SELECT {columns} FROM read_parquet(?){where})")
                    extra = [] if name == "sessions" else [sorted(changed)]
                    self.assertEqual(con.execute(query, [a, *extra, b, *extra]).fetchone()[0], 0, (old, new, name))

    def test_audit_panel_and_signals_are_equal(self):
        old, new = PIT / "sp500pit-v3", PIT / "sp500pit-v4"
        skip = overridden("price_overrides.csv")
        report = (PANEL_V3 / "manifest.json").read_text()
        self.assertIn(digest(old / "manifest.json"), report, "the cached v3 panel belongs to another dataset")
        with tempfile.TemporaryDirectory() as tmp:
            panel.build(new, Path(tmp) / "panel")
            panels = {}
            for mode in panel.MODES:
                a, b = panel.read(PANEL_V3, mode), panel.read(Path(tmp) / "panel", mode)
                self.assertEqual({k for k in a if k[0] not in skip}, {k for k in b if k[0] not in skip}, mode)
                self.assertTrue(all(a[k] == b[k] for k in a if k[0] not in skip), mode)
                panels[mode] = (a, b)
        a, b = PITData(old, cfo_fallback=True), PITData(new, cfo_fallback=True)
        ids = sorted(set(a.prior) - skip)
        before, after = panels["accepted_lt_fallback"]
        for profile in ("v6", "v7"):
            x = a.signals(ids, dt.date(2013, 1, 1), a.days[-1], profile=profile, panel=before)
            y = b.signals(ids, dt.date(2013, 1, 1), b.days[-1], profile=profile, panel=after)
            self.assertEqual(x.keys(), y.keys())
            self.assertTrue(all(x[d] == y[d] for d in x), profile)


if __name__ == "__main__":
    unittest.main()
