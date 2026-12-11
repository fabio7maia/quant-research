"""The cached factor panel equals factors.engine.feature."""
import datetime as dt
from pathlib import Path
import unittest

from factors import panel
from factors.engine import TAGS, Data, feature
from ingestion.normalize import COHORT
from tests.pit_fixture import sessions

D = dt.date


def synthetic_records(days):
    records = {k: [] for k in TAGS}
    quarters = [(D(y, m, 1), D(y, m + 2, 28)) for y in (2017, 2018, 2019) for m in (1, 4, 7, 10)]
    for n, (start, end) in enumerate(quarters):
        filed = end + dt.timedelta(days=30)
        records["cfo"].append((filed, end, start, 0, 10.0 + n))
        for k in ("asset", "cl", "cash"):
            records[k].append((filed, end, None, 0, {"asset": 1000.0, "cl": 100.0, "cash": 50.0}[k] + n))
    for y in (2017, 2018, 2019):
        for k in ("op", "ni", "rev", "cfo"):
            records[k].append((D(y + 1, 2, 15), D(y, 12, 31), D(y, 1, 1), 0, 100.0 + y - 2017))
    return panel.sort_records(records)


class PanelEquality(unittest.TestCase):
    def test_modes_on_synthetic_facts(self):
        days = sessions()
        prices = {d: 100.0 * 1.0005 ** i for i, d in enumerate(days)}
        records = synthetic_records(days)
        indices = panel.signal_indices(days, D(2020, 1, 1))
        self.assertEqual(indices[-1], len(days) - 1)
        for mode in panel.MODES:
            rows = panel.compute(records, prices, days, indices, mode)
            for i in indices:
                d = days[i]
                seen = records if mode == "legacy_filed_le" else {k: [r for r in v if r[0] < d] for k, v in records.items()}
                self.assertEqual(rows[d], feature(seen, prices, days, i))
        self.assertIn("CFOGrowth", rows[days[indices[0]]])

    def test_strict_mode_hides_a_filing_of_the_signal_date(self):
        days = sessions()
        records = synthetic_records(days)
        i = days.index(D(2020, 2, 14))
        records["op"].append((days[i], D(2019, 12, 31), D(2019, 1, 1), -1, 500.0))
        panel.sort_records(records)
        prices = {d: 100.0 for d in days}
        legacy = panel.compute(records, prices, days, [i], "legacy_filed_le")[days[i]]
        strict = panel.compute(records, prices, days, [i], "filed_lt")[days[i]]
        self.assertNotEqual(legacy["Profitability"], strict["Profitability"])

    @unittest.skipUnless(Path("data/raw/core34-v2/manifest.json").is_file()
                         and Path("data/validation/core34-v2.json").is_file(), "local core34-v2 data not present")
    def test_every_cohort_date_on_core34(self):
        data = Data("data/raw/core34-v2", "data/normalized/core34-v2", "data/validation/core34-v2.json")
        indices = panel.signal_indices(data.days, D(2013, 1, 1), latest=False)
        for t in COHORT:
            rows = panel.compute(data.F[t], data.P[t], data.days, indices, "legacy_filed_le")
            for i in indices:
                self.assertEqual(rows[data.days[i]], feature(data.F[t], data.P[t], data.days, i), t)


if __name__ == "__main__":
    unittest.main()
