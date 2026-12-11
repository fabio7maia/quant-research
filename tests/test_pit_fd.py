"""Factor discovery datasets (fd-07): rules on synthetic values, no data/ needed."""
import collections
import csv
import datetime as dt
import json
import math
import tempfile
import unittest
from pathlib import Path

import duckdb

from ingestion import security_master as sm
from ingestion.normalize import allowed_tags, digest, normalize
from tests.pit_fixture import sessions
from validation import pit_build as pb
from validation import pit_build_hist as hist
from validation.pit_data import PITData

D = dt.date
DAYS = sessions(D(2019, 1, 1), D(2021, 3, 31))
NAMES = ("AAA", "ACQ", "BNK", "WBX", "SPN", "END")
SOLD, GAP_LAST, GAP_NEXT, SPIN, JUMP, SERIES_END = (D(2020, 9, 1), D(2020, 7, 31), D(2020, 8, 14), D(2020, 4, 1),
                                                    D(2020, 5, 4), D(2020, 10, 30))
RAW_CLOSE = {"WBX": 40.0}
EVIDENCE_HEADER = ("event_id,label,date,kind,claim,source_type,source_url,retrieved_on,observed_value,verdict,"
                   "action,override_value,notes")


def write_csv(path, header, rows):
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header.split(","))
        w.writerows(rows)
    return Path(path)


def evidence_row(event_id, verdict, action, source="https://example.test/a"):
    kind, label, day = event_id.split(":")
    kind = "extreme_move" if kind == "move" else kind
    return [event_id, label, day, kind, "claim", "sec", source, "2026-01-01", "", verdict, action, "", ""]


def corrections(root, settlement_overrides=(), price_overrides=(), extra=()):
    """Evidence files, overrides, contingents and F17 rows of the synthetic universe."""
    root = Path(root)
    rows = collections.defaultdict(list)
    rows["price_event_evidence.csv"] = [evidence_row(f"move:AAA:{JUMP}", "unresolved", "sensitivity")]
    rows["settlement_evidence.csv"] = [
        evidence_row(f"settlement:WBX:{SOLD}", "contradicted", "override"),
        evidence_row(f"settlement:ACQ:{SOLD}", "confirmed", "none"),
        evidence_row(f"settlement:BNK:{GAP_NEXT}", "unresolved", "sensitivity"), *extra]
    rows["spinoff_evidence.csv"] = [evidence_row(f"spinoff:SPN:{SPIN}", "confirmed", "none")]
    for name in pb.EVIDENCE_FILES:
        write_csv(root / name, EVIDENCE_HEADER, rows[name])
    settlements = write_csv(root / "settlement_overrides.csv",
                            "event_id,label,settlement_session,value_per_share_usd,contingent_nominal_usd,source_url",
                            settlement_overrides)
    prices = write_csv(root / "price_overrides.csv", "event_id,label,session_date,daily_total_return,source_url",
                       price_overrides)
    contingents = write_csv(
        root / "settlement_contingents.csv",
        "event_id,label,settlement_session,value_per_share_usd,contingent_nominal_usd,source_url",
        [[f"settlement:ACQ:{SOLD}", "ACQ", SOLD, "30", "5", "https://example.test/c"]])
    spinoffs = write_csv(root / "spinoffs.csv", "label,ex_date,f17_event,yahoo_return_pct",
                         [["SPN", SPIN, "yes", "-1.5"], ["AAA", SPIN, "no", "2.0"]])
    return pb.Corrections(root, prices, settlements, contingents, spinoffs)


WBX_OVERRIDE = [f"settlement:WBX:{SOLD}", "WBX", SOLD, "30", "4", "https://example.test/a"]


def level(name, i):
    return (20 + NAMES.index(name)) * (1 + .0004 * i) + math.sin(i / 7 + len(name))


def market_files(root, days, names=NAMES, benchmarks=("SPY", "QQQ")):
    """The three sp500-data tables. ACQ and WBX stop at SOLD, BNK trades again after a gap."""
    rows = []
    for name in (*names, *benchmarks):
        for i, d in enumerate(days):
            if name in ("ACQ", "WBX") and d >= SOLD or name == "BNK" and GAP_LAST < d < GAP_NEXT:
                continue
            if name == "END" and d > SERIES_END:
                continue
            adj = level(name, i) if name in names else 100 + .01 * i
            raw = RAW_CLOSE.get(name, adj * 2)
            split = 2.0 if name == "ACQ" and d == JUMP else 0.0
            rows.append(dict(date=d, ticker=name, adj_close=adj, close=raw, volume=1000.0, stock_splits=split,
                             source="yahoo" if name == "ACQ" else "tiingo"))
    sm.parquet(root / "daily_prices_sp500.parquet",
               [("date", "TIMESTAMP"), ("ticker", "VARCHAR"), ("adj_close", "DOUBLE"), ("close", "DOUBLE"),
                ("volume", "DOUBLE"), ("stock_splits", "DOUBLE"), ("source", "VARCHAR")], rows)
    sm.parquet(root / "no_trade_days_sp500.parquet", [("ticker", "VARCHAR"), ("date", "DATE"), ("kind", "VARCHAR")], [])
    sm.parquet(root / "exit_gaps_sp500.parquet",
               [("ticker", "VARCHAR"), ("removed", "DATE"), ("last_trade", "DATE"), ("next_trade", "DATE")],
               [dict(ticker="BNK", removed=GAP_LAST, last_trade=GAP_LAST, next_trade=GAP_NEXT)])


def fact(cik, tag, start, end, filed, value, unit="USD", taxonomy="us-gaap"):
    return dict(cik=cik, taxonomy=taxonomy, tag=tag, unit=unit, period_start=start, period_end=end, filed_date=filed,
                accession=f"{cik}-{filed}", form="10-K", value=value)


class SyntheticInputs(pb.Inputs):
    def __init__(self, root):
        self.data_root = self.sp500 = self.facts = Path(root)
        self.end = DAYS[-1]
        self.links = {}
        self.universe = {t: [(D(2010, 1, 1), SOLD if t in ("ACQ", "WBX") else None)] for t in NAMES}
        self.universe["BNK"] = [(D(2010, 1, 1), GAP_LAST)]
        self.universe["END"] = [(D(2010, 1, 1), SERIES_END - dt.timedelta(days=30))]
        self.master = {t: dict(cik=t, duplicate_issuer_class="") for t in NAMES}
        market_files(self.sp500, DAYS)
        facts = []
        for t in NAMES:
            for year in (2018, 2019, 2020):
                span = (D(year, 1, 1), D(year, 12, 31))
                filed = D(year + 1, 2, 15)
                facts += [fact(t, "NetIncomeLoss", *span, filed, 10.0 + year), fact(t, "Assets", None, span[1], filed, 100.0),
                          fact(t, "GrossProfit", *span, filed, 30.0),
                          fact(t, "EarningsPerShareDiluted", *span, filed, 1.5, unit="USD/shares"),
                          fact(t, "EntityCommonStockSharesOutstanding", None, D(year + 1, 1, 31), filed, 5e6,
                               unit="shares", taxonomy="dei")]
        sm.parquet(self.facts / "fundamental_facts_sec.parquet",
                   [("cik", "VARCHAR"), ("taxonomy", "VARCHAR"), ("tag", "VARCHAR"), ("unit", "VARCHAR"),
                    ("period_start", "DATE"), ("period_end", "DATE"), ("filed_date", "DATE"), ("accession", "VARCHAR"),
                    ("form", "VARCHAR"), ("value", "DOUBLE")], facts)

    def hashes(self):
        return {}

    def sec_history(self, ciks):
        return {}, {c: {D(2019, 2, 15)} for c in ciks}, {c: [(None, "Cnsmr", "NoDur")] for c in ciks}


def write(root, name, inputs, **kwargs):
    out = Path(root) / name
    report = pb.write_dataset(out, name, inputs, sorted(NAMES), {t: t for t in NAMES},
                              {t: "verified" for t in NAMES}, set(), {}, **kwargs)
    return out, report


def table(path, name):
    con = duckdb.connect()
    cursor = con.execute("SELECT * FROM read_parquet(?)", [str(path / (name + ".parquet"))])
    columns = [c[0] for c in cursor.description]
    rows = [dict(zip(columns, r)) for r in cursor.fetchall()]
    con.close()
    return rows


class Datasets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.inputs = SyntheticInputs(root)
        cls.base, _ = write(root, "base", cls.inputs)
        cls.corrections = corrections(root, [WBX_OVERRIDE])
        cls.full, cls.report = write(root, "full", cls.inputs, corrections=cls.corrections, fd=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_audit_signals_are_equal_without_a_price_override(self):
        base, full = PITData(self.base), PITData(self.full)
        self.assertEqual((base.P, base.F, base.M, base.S, base.halts), (full.P, full.F, full.M, full.S, full.halts))
        start, end = D(2020, 2, 1), D(2021, 3, 31)
        self.assertEqual(base.signals(NAMES, start, end), full.signals(NAMES, start, end))
        for i in range(260, len(DAYS), 21):
            for t in NAMES:
                if DAYS[i] in base.P[t]:
                    self.assertEqual(base.features(t, i), full.features(t, i))
        # the only difference is the overridden settlement
        self.assertEqual({t for t in NAMES if base.terminal.get(t) != full.terminal.get(t)}, {"WBX"})
        last = DAYS[DAYS.index(SOLD) - 1]
        self.assertAlmostEqual(full.terminal["WBX"][1], full.P["WBX"][last] * 30 / RAW_CLOSE["WBX"])
        self.assertEqual(full.terminal["WBX"][0], SOLD)
        self.assertEqual(self.report["overrides_applied"], [f"WBX:{SOLD}"])

    def test_event_evidence_flags_every_sensitivity(self):
        rows = {(r["security_id"], r["sensitivity"]): r for r in table(self.full, "event_evidence")}
        data = PITData(self.full)
        last = DAYS[DAYS.index(SOLD) - 1]
        self.assertEqual(rows[("AAA", "annul_day")]["session_date"], JUMP)
        self.assertEqual(rows[("BNK", "settle_zero")]["session_date"], GAP_NEXT)
        self.assertEqual(rows[("BNK", "final_return")]["status"], "unresolved")
        self.assertEqual(rows[("END", "final_return")]["category"], "series_end_unsettled")
        self.assertEqual(rows[("SPN", "yahoo_return")]["sensitivity_value"], -0.015)
        self.assertEqual(rows[("WBX", "contingent_nominal")]["status"], "override_applied")
        self.assertAlmostEqual(rows[("WBX", "contingent_nominal")]["sensitivity_value"],
                               data.P["WBX"][last] * 34 / RAW_CLOSE["WBX"])
        # confirmed by evidence: no final return; Yahoo close without later splits
        self.assertNotIn(("ACQ", "final_return"), rows)
        raw = level("ACQ", DAYS.index(last)) * 2
        self.assertAlmostEqual(rows[("ACQ", "contingent_nominal")]["sensitivity_value"], data.P["ACQ"][last] * 35 / raw)
        self.assertNotIn(("AAA", "yahoo_return"), rows)

    def test_side_tables(self):
        facts = table(self.full, "fundamental_facts_fd")
        self.assertEqual({r["tag"] for r in facts}, {"NetIncomeLoss", "Assets", "GrossProfit", "EarningsPerShareDiluted",
                                                     "EntityCommonStockSharesOutstanding"})
        self.assertTrue(all(r["available_date"] > r["filed_date"] for r in facts))
        detail = table(self.full, "price_detail")
        self.assertEqual({(r["security_id"], r["session_date"]) for r in detail},
                         {(r["security_id"], r["session_date"]) for r in table(self.full, "prices")})

    def test_replace_rebuilds_and_never_the_audit_versions(self):
        root = Path(self.tmp.name)
        with self.assertRaises(FileExistsError):
            write(root, "full", self.inputs)
        write(root, "again", self.inputs)
        out, _ = write(root, "again", self.inputs, corrections=self.corrections, fd=True, replace=True)
        self.assertTrue((out / "event_evidence.parquet").is_file())
        with self.assertRaisesRegex(ValueError, "frozen"):
            pb.build(version="v3", replace=True)


class Overrides(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_several_overrides_each_need_evidence(self):
        second = [f"settlement:ACQ:{SOLD}", "ACQ", SOLD, "29", "", "https://example.test/b"]
        extra = [evidence_row(f"settlement:ACQ:{SOLD}", "contradicted", "override", "https://example.test/b")]
        found = corrections(self.tmp.name, [WBX_OVERRIDE, second], extra=extra)
        self.assertEqual(len(found.settlements), 2)
        # an override without contingent keeps the declared one
        self.assertEqual(found.contingents[("ACQ", SOLD)][0], 35)
        with self.assertRaisesRegex(ValueError, "evidence"):
            corrections(self.tmp.name, [second])

    def test_price_override_replaces_one_return(self):
        prices = {DAYS[0]: 10.0, DAYS[1]: 5.0, DAYS[2]: 6.0}
        settlement = pb.override_returns("A", prices, (DAYS[3], 6.0, "series_end"),
                                         {("A", DAYS[1]): dict(daily_total_return="0.1", event_id="x")})
        self.assertAlmostEqual(prices[DAYS[1]] / prices[DAYS[0]], 1.1)
        self.assertAlmostEqual(prices[DAYS[2]] / prices[DAYS[1]], 1.2)
        self.assertAlmostEqual(settlement[1], prices[DAYS[2]])

    def test_override_without_a_settlement_is_refused(self):
        with self.assertRaisesRegex(ValueError, "matching settlement"):
            pb.settlement_override("A", None, {}, {}, [], {("A", DAYS[1]): {}})

    def test_repository_files_are_consistent(self):
        found = pb.Corrections(price_overrides=Path("datasets/price_overrides.csv"),
                               settlement_overrides=Path("datasets/settlement_overrides.csv"))
        self.assertIn(("WBA", D(2025, 8, 28)), found.settlements)
        self.assertEqual(found.contingents[("ABMD", D(2022, 12, 22))][0], 415)
        self.assertEqual(len(found.yahoo), 9)
        # a contingent right named by the evidence is always a sensitivity
        with Path("datasets/settlement_evidence.csv").open(newline="", encoding="utf-8") as f:
            named = {(r["label"], D.fromisoformat(r["date"])) for r in csv.DictReader(f)
                     if "nominal up to" in r["notes"]}
        self.assertLessEqual(named, set(found.contingents))


class Allowlist(unittest.TestCase):
    def test_fd_keeps_the_audit_facts_and_adds_units(self):
        self.assertLess(allowed_tags(), allowed_tags("fd-v1"))
        self.assertNotIn(("us-gaap", "GrossProfit"), allowed_tags())
        with self.assertRaises(ValueError):
            allowed_tags("other")
        x = dict(end="2019-12-31", filed="2020-02-01", accn="a", val=1, form="10-K")
        concept = lambda unit: dict(units={unit: [x]})
        company = dict(cik=1, facts={"us-gaap": {"Assets": concept("USD"), "GrossProfit": concept("EUR"),
                                                 "EarningsPerShareDiluted": concept("USD/shares")},
                                     "dei": {"EntityPublicFloat": concept("USD")}})
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw"
            (raw / "sec").mkdir(parents=True)
            facts = raw / "sec/0000000001-facts.json"
            facts.write_text(json.dumps(company))
            (raw / "manifest.json").write_text(json.dumps(dict(status="reconstructed", snapshot_id="s", files=[
                dict(path="sec/" + facts.name, bytes=facts.stat().st_size, sha256=digest(facts))])))
            kept = {}
            for name in ("audit", "fd-v1"):
                report = normalize(raw, Path(tmp) / name, "partial", name)
                kept[name] = sorted(r["tag"] for r in table(Path(tmp) / name, "fundamental_facts_sec"))
            self.assertEqual(kept, {"audit": ["Assets"],
                                    "fd-v1": ["Assets", "EarningsPerShareDiluted", "EntityPublicFloat"]})
            self.assertEqual(report["sec_tag_allowlist"]["allowlist"], "fd-v1")


class History(unittest.TestCase):
    def test_prices_only_dataset_without_later_information(self):
        days = sessions(D(2011, 1, 1), D(2013, 3, 29))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sp = root / "normalized/sp500-v1"
            sp.mkdir(parents=True)
            repo = root / "raw/sp500-v1/sp500-repo"
            repo.mkdir(parents=True)
            write_csv(repo / "crsp_permnos.csv", "label,permno", [["STAY", "7"]])
            rows = []
            fall = days.index(D(2012, 6, 29))
            for name, start in (("STAY", 0), ("FELL", 0), ("SPY", 0), ("QQQ", 30)):
                for i, d in enumerate(days[start:], start):
                    if name == "FELL" and i > fall:
                        break
                    v = 1.0 if name == "FELL" and i == fall else 10.0
                    rows.append(dict(date=d, ticker=name, adj_close=v, close=v, volume=1.0, stock_splits=0.0, source="crsp"))
            sm.parquet(sp / "daily_prices_sp500.parquet",
                       [("date", "TIMESTAMP"), ("ticker", "VARCHAR"), ("adj_close", "DOUBLE"), ("close", "DOUBLE"),
                        ("volume", "DOUBLE"), ("stock_splits", "DOUBLE"), ("source", "VARCHAR")], rows)
            sm.parquet(sp / "universe_membership_sp500.parquet",
                       [("ticker", "VARCHAR"), ("start", "DATE"), ("end", "DATE")],
                       [dict(ticker="STAY", start=D(1990, 1, 1), end=D(2013, 2, 1)),
                        dict(ticker="FELL", start=D(1990, 1, 1), end=None),
                        dict(ticker="LATE", start=D(2013, 1, 15), end=None),
                        dict(ticker="OLD", start=D(1980, 1, 1), end=D(1995, 6, 1))])
            sm.parquet(sp / "no_trade_days_sp500.parquet", [("ticker", "VARCHAR"), ("date", "DATE")], [])
            sm.parquet(sp / "exit_gaps_sp500.parquet",
                       [("ticker", "VARCHAR"), ("removed", "DATE"), ("last_trade", "DATE"), ("next_trade", "DATE")], [])
            names = ("daily_prices_sp500", "universe_membership_sp500", "no_trade_days_sp500", "exit_gaps_sp500")
            (sp / "manifest.json").write_text(json.dumps(dict(artifacts=[
                dict(path=n + ".parquet", sha256=digest(sp / (n + ".parquet"))) for n in names])))
            report = hist.build(root)
            data = PITData(root / "pit" / hist.SNAPSHOT)
            self.assertEqual(sorted(data.prior), ["FELL", "STAY"])
            self.assertLessEqual(data.days[-1], hist.END)
            # the removal of 2013 is not known in 2012
            self.assertTrue(data.member("STAY", data.days[-1]))
            self.assertEqual(data.terminal["FELL"][0], days[fall + 1])
            self.assertEqual(data.S["STAY"][0][2:], ("UNKNOWN", "UNKNOWN"))
            self.assertIsNone(data.verified_ids)
            self.assertLess(len(data.P["QQQ"]), len(data.P["SPY"]))
            self.assertEqual(report["delisting_flags"], 1)
            flags = {(r["security_id"], r["sensitivity"]) for r in table(root / "pit" / hist.SNAPSHOT, "event_evidence")}
            self.assertEqual(flags, {("FELL", "final_return"), ("FELL", "delisting_return")})
            with self.assertRaises(FileExistsError):
                hist.build(root)


if __name__ == "__main__":
    unittest.main()
