"""Corporate-action comparison on synthetic series."""
import datetime as dt
import unittest

from validation.corporate_actions import compare

D = [dt.date(2013, 1, d) for d in (2, 3, 4, 7)]


class Compare(unittest.TestCase):
    def test_differences_events_and_gap(self):
        yahoo = {"ABC": dict(zip(D, [100.0, 101.0, 90.9, 90.9]))}
        other = {"ABC": dict(zip(D[:3], [50.0, 50.5, 50.5]))}
        rows, names = compare(yahoo, other, {("ABC", D[1]): {"spinoff"}})
        self.assertEqual([(r["date"], r["events"], r["difference_pp"]) for r in rows],
                         [(D[1], "spinoff", 0.0), (D[2], "none_recorded", -10.0)])
        self.assertEqual(names[0]["days_over_0_5pp"], 1)
        self.assertEqual(names[0]["cumulative_gap_pct"], -10.0)
        self.assertEqual((names[0]["sessions_only_yahoo"], names[0]["sessions_only_sp500"]), (1, 0))


if __name__ == "__main__":
    unittest.main()
