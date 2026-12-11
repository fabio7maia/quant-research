"""Schema and override rules of the fd-05 evidence files; needs only datasets/."""
import csv
import datetime as dt
import json
import unittest
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

DATASETS = Path(__file__).resolve().parents[1] / "datasets"
SCHEMA = json.loads((DATASETS / "overrides_schema.json").read_text())
COLUMNS = ["event_id", "label", "date", "kind", "claim", "source_type", "source_url", "retrieved_on",
           "observed_value", "verdict", "action", "override_value", "notes"]
PRIMARY = {"company", "exchange", "sec"}


def read(name):
    with open(DATASETS / name, newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)


def evidence():
    return [row for name in SCHEMA["evidence_files"] for row in read(name)[1]]


class EvidenceTest(unittest.TestCase):
    def test_schema(self):
        rules = SCHEMA["evidence_rules"]
        for name in SCHEMA["evidence_files"]:
            columns, rows = read(name)
            self.assertEqual(columns, COLUMNS, name)
            self.assertTrue(rows, name)
            for row in rows:
                with self.subTest(file=name, event=row["event_id"]):
                    self.assertNotIn(None, row)
                    for column in COLUMNS[:11]:
                        self.assertTrue(row[column], column)
                    dt.date.fromisoformat(row["date"])
                    dt.date.fromisoformat(row["retrieved_on"])
                    self.assertIn(row["source_type"], rules["source_type"])
                    self.assertIn(row["verdict"], rules["verdict"])
                    self.assertIn(row["action"], rules["action"])
                    url = urlparse(row["source_url"])
                    self.assertEqual(url.scheme, "https")
                    self.assertTrue(url.netloc)

    def test_override_rules(self):
        events = defaultdict(list)
        for row in evidence():
            events[row["event_id"]].append(row)
        for event, rows in events.items():
            with self.subTest(event=event):
                self.assertEqual(len({(r["verdict"], r["action"], r["override_value"]) for r in rows}), 1)
                row = rows[0]
                if row["verdict"] == "unresolved":
                    self.assertEqual(row["action"], "sensitivity")
                if row["action"] != "override":
                    self.assertEqual(row["override_value"], "")
                    continue
                self.assertEqual(row["verdict"], "contradicted")
                float(row["override_value"])
                hosts = {urlparse(r["source_url"]).netloc for r in rows}
                self.assertTrue(any(r["source_type"] in PRIMARY for r in rows) or len(hosts) >= 2)

    def test_override_files_match_evidence(self):
        wanted = {r["event_id"]: r for r in evidence() if r["action"] == "override"}
        urls = {(r["event_id"], r["source_url"]) for r in evidence()}
        seen = []
        for name, value in (("price_overrides.csv", "daily_total_return"),
                            ("settlement_overrides.csv", "value_per_share_usd")):
            columns, rows = read(name)
            self.assertEqual(columns, [c for c in SCHEMA[name] if c != "conversion"], name)
            for row in rows:
                with self.subTest(file=name, event=row["event_id"]):
                    self.assertIn(row["event_id"], wanted)
                    self.assertEqual(float(row[value]), float(wanted[row["event_id"]]["override_value"]))
                    self.assertIn((row["event_id"], row["source_url"]), urls)
                    self.assertTrue(row["event_id"].endswith(":" + row["label"] + ":" + wanted[row["event_id"]]["date"]))
                    seen.append(row["event_id"])
        self.assertEqual(sorted(seen), sorted(wanted))

    def test_every_settlement_has_evidence(self):
        with open(DATASETS.parent / "results/factor-discovery/integrity/settlements.csv", newline="") as handle:
            wanted = {f"settlement:{r['label']}:{r['settlement_session']}" for r in csv.DictReader(handle)}
        have = {r["event_id"] for r in read("settlement_evidence.csv")[1]}
        self.assertEqual(sorted(wanted - have), [])
        self.assertEqual(sorted(have - wanted), [])


if __name__ == "__main__":
    unittest.main()
