import datetime as dt
import unittest
from validation.rwc_exit_audit import audit, episodes, verify_fills, add_months


def fill(date, delta, price, symbol="A"):
    return dict(date=date, symbol=symbol, delta_shares=delta, price=price,
                notional=abs(delta)*price, fee=abs(delta)*price*.001, reason="rebalance")


class ExitAuditTests(unittest.TestCase):
    def setUp(self):
        self.entry = dt.date(2020, 1, 2)
        self.exit = dt.date(2020, 4, 2)
        self.end = dt.date(2020, 7, 2)
        self.days = [self.entry, self.exit, self.end]
        self.prices = {"A": {self.entry: 100., self.exit: 90., self.end: 120.},
                       "SPY": {self.entry: 100., self.exit: 105., self.end: 110.}}
        self.run = {"fills": [fill(str(self.entry), 2, 100),
                              fill(str(self.exit), -2, 90)],
                    "nav": [{"book": {"SPY": 1000}}]}

    def test_partial_sale_then_full_exit(self):
        self.run["fills"].insert(1, fill("2020-02-03", -1, 110))
        self.run["fills"][-1] = fill(str(self.exit), -1, 90)
        r = episodes(self.run)[0]
        self.assertEqual(r["partial_sales"], 1)
        self.assertAlmostEqual(r["net_return"], 199.8/200.2-1)

    def test_paired_return_and_censoring(self):
        s = audit({"RWC04": self.run}, self.prices, self.days, {}, set())["RWC04"]
        self.assertEqual(s["closed_positions"], 1)
        self.assertAlmostEqual(s["horizons"]["3"]["mean_excess"], 120/90-110/105)
        self.assertEqual(s["horizons"]["3"]["losing_exit_recovered_entry_price"], 1)
        self.assertEqual(s["horizons"]["6"]["statuses"], {"right_censored": 1})

    def test_missing_and_halt(self):
        for missing in (True, False):
            p = {t: dict(v) for t,v in self.prices.items()}
            if missing:
                del p["A"][self.end]
            halts = set() if missing else {("A", self.end)}
            s = audit({"RWC04": self.run}, p, self.days, {}, halts)["RWC04"]
            self.assertEqual(s["horizons"]["3"]["statuses"], {"missing_endpoint": 1})
            self.assertEqual(s["horizons"]["3"]["measured"], 0)

    def test_terminal_cash(self):
        s = audit({"RWC04": self.run}, self.prices, self.days,
                  {"A": (dt.date(2020, 6, 1), 0.)}, set())["RWC04"]
        self.assertEqual(s["horizons"]["3"]["statuses"], {"settled_cash": 1})
        self.assertEqual(s["horizons"]["3"]["mean_stock"], -1.)

    def test_fill_validation(self):
        self.assertEqual(verify_fills({"RWC04": self.run}, self.prices, {}), 2)
        self.prices["A"][self.exit] = 91.
        with self.assertRaisesRegex(ValueError, "price mismatch"):
            verify_fills({"RWC04": self.run}, self.prices, {})

    def test_open_position_not_counted(self):
        self.run["fills"].pop()
        self.run["nav"][-1]["book"]["A"] = 200
        self.assertEqual(episodes(self.run), [])

    def test_month_end(self):
        self.assertEqual(add_months(dt.date(2020, 1, 31), 1), dt.date(2020, 2, 29))


if __name__ == "__main__":
    unittest.main()
