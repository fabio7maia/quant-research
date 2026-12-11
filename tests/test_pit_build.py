"""Rules of the audit universe build, on synthetic values only."""
import collections
import datetime as dt
import unittest

from tests.pit_fixture import sessions
from validation import pit_build as pb
from validation.pit_data import FALLBACK, PITData

D = dt.date
DAYS = sessions(D(2020, 1, 1), D(2020, 3, 31))


def at(days):
    return {d: 10.0 + i for i, d in enumerate(days)}


class Membership(unittest.TestCase):
    def test_neither_edge_makes_a_name_eligible_early(self):
        rows = pb.membership_rows("A", [(D(2020, 1, 6), D(2020, 2, 3)), (D(2020, 2, 3), D(2020, 3, 2))])
        records = sorted((e, k, a) for _, e, k, a in rows)
        self.assertEqual(len(records), 2)  # touching intervals are merged
        state = lambda d: bool((r := PITData.state(records, d)) and r[2])
        self.assertEqual([state(d) for d in (D(2020, 1, 6), D(2020, 1, 7))], [False, True])
        self.assertEqual([state(d) for d in (D(2020, 2, 28), D(2020, 3, 2))], [True, False])

    def test_hash_sample_and_ledger(self):
        universe = {t: [(D(2000, 1, 1), None)] for t in ("AAPL", "ZZZ", "YYY")}
        universe["LATE"] = [(D(2014, 1, 1), None)]
        self.assertEqual(sorted(pb.hash_sample(universe)), ["YYY", "ZZZ"])
        self.assertEqual(len(pb.ORIGINAL_61), 61)
        self.assertIn("AAPL", pb.prior_ledger(universe))


class TradingEvents(unittest.TestCase):
    def test_unpriced_sessions_halt_and_no_price_is_added(self):
        prices = at(DAYS)
        del prices[DAYS[10]]
        events, settlement, _ = pb.trading_events(DAYS, [(D(2019, 1, 1), None)], prices, {DAYS[3]})
        self.assertEqual(events, {DAYS[3]: "no_trade_day", DAYS[10]: "unpriced_session"})
        self.assertIsNone(settlement)

    def test_series_end_while_holdable_settles_at_the_last_close(self):
        prices = at(DAYS[:21])
        _, settlement, _ = pb.trading_events(DAYS, [(D(2019, 1, 1), DAYS[22])], prices, set())
        self.assertEqual(settlement, (DAYS[21], prices[DAYS[20]], "series_end"))
        _, still_member, _ = pb.trading_events(DAYS, [(D(2019, 1, 1), None)], prices, set())
        self.assertEqual(still_member[2], "series_end")

    def test_series_that_outlives_the_sale_has_no_settlement(self):
        _, settlement, _ = pb.trading_events(DAYS, [(D(2019, 1, 1), DAYS[5])], at(DAYS[:21]), set())
        self.assertIsNone(settlement)
        _, none, note = pb.trading_events(DAYS, [(D(2019, 1, 1), DAYS[22]), (DAYS[40], None)], at(DAYS[:21]), set())
        self.assertEqual((none, note), (None, "series_ends_before_a_later_membership"))

    def test_exit_gap_halts_until_the_next_real_trade(self):
        prices = at(DAYS)
        events, settlement, _ = pb.trading_events(DAYS, [(D(2019, 1, 1), DAYS[12])], prices, set(),
                                                  (DAYS[10], DAYS[15]))
        self.assertEqual(sorted(events), DAYS[11:15])
        self.assertEqual(settlement, (DAYS[15], prices[DAYS[15]], "exit_gap"))


class Facts(unittest.TestCase):
    def test_availability_conflicts_and_drops(self):
        accepted = {("1", "a"): dt.datetime(2020, 2, 3, 17, 0), ("1", "b"): dt.datetime(2020, 2, 3, 18, 0)}
        duration = ("1", "NetIncomeLoss", "10-K", D(2019, 1, 1), D(2019, 12, 31))
        raw = [(*duration, D(2020, 2, 3), "a", 5.0), (*duration, D(2020, 2, 4), "b", 7.0),
               ("1", "Assets", "10-K", None, D(2019, 12, 31), D(2020, 2, 7), "missing", 9.0),
               ("1", "Assets", "10-K", D(2019, 1, 1), D(2019, 12, 31), D(2020, 2, 7), "a", 1.0),
               ("1", "Assets", "10-Q", None, D(2020, 3, 31), D(2020, 2, 3), "a", 1.0)]
        counts = collections.Counter()
        rows, fallback = pb.facts_rows(raw, accepted, DAYS, {"1": [("A", None, None), ("B", None, None)]}, counts)
        mine = {r[1]: r for r in rows if r[0] == "A"}
        self.assertEqual(len(rows), 4)  # two facts for each of two labels of the issuer
        # latest accepted filing of the day; without an acceptance time, the session after filed
        self.assertEqual((mine["NetIncomeLoss"][5], mine["NetIncomeLoss"][6]), (D(2020, 2, 3), 7.0))
        self.assertEqual(mine["Assets"][5], D(2020, 2, 10))
        self.assertEqual(fallback, {"A": 1, "B": 1})
        self.assertEqual(counts["dropped_wrong_instant_or_duration"], 1)
        self.assertEqual(counts["dropped_available_before_period_end"], 1)

    def test_sector_and_share_class_rows(self):
        history = [(dt.datetime(2020, 1, 2, 9), "a", "x"), (dt.datetime(2020, 1, 2, 17), "b", "y"), (None, "c", "z")]
        self.assertEqual(pb.sector_rows("A", history), [("A", FALLBACK, FALLBACK, "c", "z"),
                                                        ("A", D(2020, 1, 2), D(2020, 1, 2), "b", "y")])
        universe = {"OLD": [(D(2006, 1, 1), None)], "NEW": [(D(2014, 1, 1), D(2016, 1, 1))]}
        master = {"OLD": dict(cik="1", duplicate_issuer_class=""), "NEW": dict(cik="1", duplicate_issuer_class="OLD")}
        self.assertEqual(pb.exclusion_rows(universe, master),
                         [("NEW", D(2014, 1, 1), D(2016, 1, 1), "duplicate_issuer_class")])


if __name__ == "__main__":
    unittest.main()
