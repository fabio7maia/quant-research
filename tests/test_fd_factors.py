"""Factor discovery formulas, market capitalisation and panels (fd-08). Synthetic data only."""
import datetime as dt
import json
import math
from pathlib import Path
import statistics as st
import tempfile
import unittest

from factors import library, market_cap, panel
from factors.engine import TAGS
from ingestion import security_master as sm
from ingestion.normalize import digest
from tests import pit_fixture
from validation import factor_eval, fd_protocol
from validation.pit_build import FD_INSTANT, FD_SCHEMA
from validation.pit_data import PITData

D = dt.date
ONE = dt.timedelta(days=1)


def quarter_ends(first=2014, last=2019):
    return [D(y, m, d) for y in range(first, last + 1) for m, d in ((3, 31), (6, 30), (9, 30), (12, 31))]


def flow(values, ends, lag=30, ytd=False):
    """Records of a flow with one value per quarter; ytd: reported year to date, Q4 as the year."""
    out, total = [], 0.0
    for value, end in zip(values, ends):
        start = D(end.year, end.month - 2, 1)
        if ytd:
            total = value if end.month == 3 else total + value
            out.append((end + lag * ONE, end, D(end.year, 1, 1), total))
        else:
            out.append((end + lag * ONE, end, start, float(value)))
    return out


def instants(values, ends, lag=30):
    return [(end + lag * ONE, end, None, float(v)) for v, end in zip(values, ends)]


def years(values, ends, lag=30):
    """The annual records (as in a 10-K) of quarterly values."""
    return [(end + lag * ONE, end, D(end.year, 1, 1), float(sum(values[i - 3:i + 1])))
            for i, end in enumerate(ends) if end.month == 12]


def company(n=24, **changes):
    """Facts of a company growing every quarter; n quarters from 2014-03-31."""
    ends = quarter_ends()[:n]
    k = range(n)
    by_tag = {
        "NetIncomeLoss": flow([10 + i + (i % 3) for i in k], ends),
        "NetCashProvidedByUsedInOperatingActivities": flow([20 + 2 * i for i in k], ends, ytd=True),
        "Revenues": flow([100 + 5 * i for i in k], ends),
        "CostOfRevenue": flow([60 + 2 * i for i in k], ends),
        "OperatingIncomeLoss": flow([15 + i for i in k], ends) + years([15 + i for i in k], ends),
        "PaymentsToAcquirePropertyPlantAndEquipment": flow([5.0 for i in k], ends, ytd=True),
        "Assets": instants([1000 + 10 * i for i in k], ends),
        "CashAndCashEquivalentsAtCarryingValue": instants([100.0 for i in k], ends),
        "LiabilitiesCurrent": instants([150.0 for i in k], ends),
        "StockholdersEquity": instants([400.0 + i for i in k], ends),
        "LongTermDebtNoncurrent": instants([200.0 for i in k], ends),
        "LongTermDebtCurrent": instants([20.0 for i in k], ends),
        "ShortTermBorrowings": instants([10.0 for i in k], ends),
    }
    by_tag.update(changes)
    return {t: v for t, v in by_tag.items() if v is not None}


def values(by_tag, s, mcap=1000.0):
    return library.accounting_factors(library.Facts(by_tag), s, mcap)


class Accounting(unittest.TestCase):
    s = D(2018, 5, 31)  # the quarter to 2018-03-31 was filed on 04-30

    def test_formulas_on_year_to_date_cash_flows(self):
        z, extras = values(company(), self.s)
        # Quarter index 16 is 2018-03-31; the TTM is quarters 13..16.
        cfo = sum(20 + 2 * i for i in range(13, 17))
        ni = sum(10 + i + (i % 3) for i in range(13, 17))
        revenue, before = sum(100 + 5 * i for i in range(13, 17)), sum(100 + 5 * i for i in range(9, 13))
        cost = sum(60 + 2 * i for i in range(13, 17))
        op = sum(15 + i for i in range(13, 17))
        assets, last_year = 1160, 1120
        average = (assets + last_year) / 2
        debt = 200 + 20 + 10
        self.assertAlmostEqual(z["REV_GROWTH"], revenue / before - 1)
        self.assertAlmostEqual(z["ASSET_GROWTH"], assets / last_year - 1)
        self.assertAlmostEqual(z["GP_A"], (revenue - cost) / average)  # no GrossProfit tag
        self.assertAlmostEqual(z["OP_A"], op / average)
        self.assertAlmostEqual(z["ACCRUALS"], (ni - cfo) / average)
        self.assertAlmostEqual(z["EBIT_EV"], op / (1000 + debt - 100))
        self.assertAlmostEqual(z["FCF_YIELD"], (cfo - 20) / 1000)
        self.assertAlmostEqual(z["BM"], 416 / 1000)
        self.assertAlmostEqual(z["EP"], ni / 1000)
        self.assertAlmostEqual(z["SIZE"], math.log(1000))
        self.assertAlmostEqual(z["LEVERAGE"], debt / assets)
        self.assertEqual(extras, dict(ttm_source="quarterly", revenue_source="Revenues", debt_assumed_zero=False,
                                      debt_flag="debt_noncurrent", capex_assumed_zero=False))

    def test_sue(self):
        z, _ = values(company(), self.s)

        def ni(i):
            return 10 + i + (i % 3)

        history = [ni(t) - ni(t - 4) for t in range(8, 16)]
        self.assertAlmostEqual(z["SUE"], (ni(16) - ni(12)) / st.stdev(history))
        short = company(NetIncomeLoss=flow([10 + i for i in range(9)], quarter_ends()[8:17]))
        self.assertNotIn("SUE", values(short, self.s)[0])  # fewer than 6 previous differences
        # 135 days after the latest quarter without a new filing.
        self.assertNotIn("SUE", values(company(17), D(2018, 8, 31))[0])

    def test_a_filing_is_visible_only_after_its_available_date(self):
        by_tag = company(17)  # last quarter 2018-03-31, available 2018-04-30
        on_the_day, _ = values(by_tag, D(2018, 4, 30))
        next_day, _ = values(by_tag, D(2018, 5, 1))
        self.assertAlmostEqual(on_the_day["ASSET_GROWTH"], 1150 / 1110 - 1)
        self.assertAlmostEqual(next_day["ASSET_GROWTH"], 1160 / 1120 - 1)

    def test_53_week_years(self):
        ends = [D(2016, 1, 30), D(2016, 4, 30), D(2016, 7, 30), D(2016, 10, 29), D(2017, 1, 28), D(2017, 4, 29),
                D(2017, 7, 29), D(2017, 10, 28), D(2018, 2, 3), D(2018, 5, 5)]
        revenue = [(e + 30 * ONE, e, (ends[i - 1] if i else D(2015, 10, 31)) + ONE, 100.0 + i)
                   for i, e in enumerate(ends)]
        z, _ = values({"Revenues": revenue, "Assets": instants([100 + i for i in range(10)], ends)}, D(2018, 6, 29))
        self.assertAlmostEqual(z["REV_GROWTH"], sum(range(106, 110)) / sum(range(102, 106)) - 1)
        self.assertAlmostEqual(z["ASSET_GROWTH"], 109 / 105 - 1)  # 371 days apart

    def test_annual_fallback_and_staleness(self):
        annual = [(D(y + 1, 2, 15), D(y, 12, 31), D(y, 1, 1), 100.0 * (y - 2014)) for y in (2015, 2016, 2017)]
        z, extras = values({"Revenues": annual, "OperatingIncomeLoss": annual,
                            "Assets": instants([100, 100], [D(2016, 12, 31), D(2017, 12, 31)])}, D(2018, 5, 31))
        self.assertAlmostEqual(z["REV_GROWTH"], 300 / 200 - 1)
        self.assertAlmostEqual(z["OP_A"], 3.0)
        self.assertEqual(extras["ttm_source"], "annual")
        z, _ = values({"Revenues": annual}, D(2019, 4, 30))  # 485 days after the year end
        self.assertNotIn("REV_GROWTH", z)
        # Quarters older than 180 days are not a TTM; the assets are older than 200 days.
        z, _ = values(company(17, Revenues=None), D(2018, 12, 31))
        self.assertEqual({k for k in ("GP_A", "OP_A", "ASSET_GROWTH", "ACCRUALS") if k in z}, set())

    def test_gross_profit_tag_is_preferred(self):
        by_tag = company(GrossProfit=flow([50.0] * 24, quarter_ends()))
        z, _ = values(by_tag, self.s)
        self.assertAlmostEqual(z["GP_A"], 200 / 1140)

    def test_zero_revenue_does_not_hide_another_revenue_tag(self):
        ends = quarter_ends()
        by_tag = company(Revenues=flow([0] * 24, ends), SalesRevenueNet=flow([100 + 5 * i for i in range(24)], ends))
        self.assertAlmostEqual(values(by_tag, self.s)[0]["REV_GROWTH"], values(company(), self.s)[0]["REV_GROWTH"])

    def test_revenue_growth_compares_one_tag_with_itself(self):
        ends = quarter_ends()
        contract = "RevenueFromContractWithCustomerExcludingAssessedTax"
        total = flow([100 + 5 * i for i in range(24)], ends)
        fees = flow([2.0] * 24, ends)[12:]  # a small part of the total, reported from 2017
        z, extras = values(company(Revenues=total, **{contract: fees}), self.s)
        self.assertEqual(extras["revenue_source"], "Revenues")
        self.assertAlmostEqual(z["REV_GROWTH"], sum(range(165, 181, 5)) / sum(range(145, 161, 5)) - 1)
        # The level of GP_A also reads the total first.
        self.assertAlmostEqual(z["GP_A"], (690 - sum(60 + 2 * i for i in range(13, 17))) / 1140)
        # Only the contract tag has both years: it is used although it ranks second.
        z, extras = values(company(Revenues=total[16:], **{contract: flow([50 + i for i in range(24)], ends)}), self.s)
        self.assertEqual(extras["revenue_source"], contract)
        self.assertAlmostEqual(z["REV_GROWTH"], sum(range(63, 67)) / sum(range(59, 63)) - 1)

    def test_revenue_tag_transition_uses_the_merged_series(self):
        ends = quarter_ends()
        series = flow([100 + 5 * i for i in range(24)], ends)
        contract = "RevenueFromContractWithCustomerExcludingAssessedTax"
        by_tag = company(Revenues=None, SalesRevenueNet=series[:14], **{contract: series[14:]})
        z, extras = values(by_tag, self.s)
        self.assertEqual(extras["revenue_source"], "merged")
        self.assertAlmostEqual(z["REV_GROWTH"], sum(range(165, 181, 5)) / sum(range(145, 161, 5)) - 1)
        # A replaced tag that still has two stale annual values does not win over the current series.
        annual = [(D(y + 1, 2, 15), D(y, 12, 31), D(y, 1, 1), 100.0 * (y - 2014)) for y in (2015, 2016, 2017)]
        z, extras = values(company(Revenues=annual, SalesRevenueNet=series), self.s)
        self.assertEqual(extras["revenue_source"], "SalesRevenueNet")

    def test_negative_enterprise_value_and_equity_are_missing(self):
        z, _ = values(company(CashAndCashEquivalentsAtCarryingValue=instants([5000.0] * 24, quarter_ends()),
                              StockholdersEquity=instants([-1.0] * 24, quarter_ends())), self.s)
        self.assertNotIn("EBIT_EV", z)
        self.assertNotIn("BM", z)

    def test_equity_with_minority_and_enterprise_value_extras(self):
        ends = quarter_ends()
        z, _ = values(company(
            StockholdersEquity=None,
            StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest=instants([500.0] * 24, ends),
            MinorityInterest=instants([30.0] * 24, ends), PreferredStockValue=instants([70.0] * 24, ends)), self.s)
        self.assertAlmostEqual(z["BM"], 470 / 1000)
        self.assertAlmostEqual(z["EBIT_EV"], sum(15 + i for i in range(13, 17)) / (1000 + 230 + 70 + 30 - 100))

    def test_debt_tags_and_the_assumed_zero_flag(self):
        s = self.s
        facts = library.Facts(company(LongTermDebt=instants([300.0] * 24, quarter_ends())))
        self.assertEqual(library.debt(facts, s), (310.0, "debt_total"))
        none = company(LongTermDebtNoncurrent=None, LongTermDebtCurrent=None, ShortTermBorrowings=None)
        z, extras = values(none, s)
        self.assertEqual((z["LEVERAGE"], extras["debt_assumed_zero"], extras["debt_flag"]), (0.0, True, "assumed_zero"))
        self.assertFalse(values({}, s)[1]["debt_assumed_zero"])  # no balance sheet at all

    def test_capex_never_reported_is_zero_and_flagged(self):
        z, extras = values(company(PaymentsToAcquirePropertyPlantAndEquipment=None), self.s)
        self.assertTrue(extras["capex_assumed_zero"])
        self.assertAlmostEqual(z["FCF_YIELD"], sum(20 + 2 * i for i in range(13, 17)) / 1000)
        stale = company(PaymentsToAcquirePropertyPlantAndEquipment=flow([5.0] * 16, quarter_ends()[:16], ytd=True))
        z, extras = values(stale, self.s)  # reported recently but not for the current TTM
        self.assertFalse(extras["capex_assumed_zero"])
        self.assertEqual(z["FCF_YIELD"], (sum(20 + 2 * i for i in range(12, 16)) - 20) / 1000)

    def test_without_market_cap_value_factors_are_missing(self):
        z, _ = values(company(), self.s, None)
        self.assertFalse({"EBIT_EV", "FCF_YIELD", "BM", "EP", "SIZE"} & set(z))
        self.assertIn("OP_A", z)


def detail(days, close=100.0, source="yahoo", splits=None):
    return {d: (close, 1000.0, (splits or {}).get(d, 0.0), source) for d in days}


SPLIT_DAYS = pit_fixture.sessions(D(2019, 1, 1), D(2019, 12, 31))


def covers(*rows):
    """dei share facts (cover date, shares[, available])."""
    return [(r[2] if len(r) > 2 else r[0] + 10 * ONE, r[0], None, float(r[1])) for r in rows]


def weighted(*rows):
    return [(end + 30 * ONE, end, end - 90 * ONE, float(v)) for end, v in rows]


class MarketCap(unittest.TestCase):
    days = SPLIT_DAYS
    split = D(2019, 7, 1)

    def at(self, day, facts, rows):
        events = market_cap.split_events(rows)
        return market_cap.market_cap(facts, rows, events, self.days, self.days.index(day))

    def test_split_basis_is_detected_event_by_event(self):
        # Yahoo: already adjusted, no jump. The close before the split traded at 4 times the quote.
        rows = detail(self.days, splits={self.split: 4.0})
        events = market_cap.split_events(rows)
        self.assertEqual(market_cap.raw_close(rows, events, D(2019, 6, 28)), 400.0)
        self.assertEqual(market_cap.raw_close(rows, events, self.split), 100.0)
        # A raw source jumps by the ratio and is left alone.
        raw = {d: (400.0 if d < self.split else 100.0, 1.0, 4.0 if d == self.split else 1.0, "tiingo") for d in self.days}
        events = market_cap.split_events(raw)
        self.assertEqual(market_cap.raw_close(raw, events, D(2019, 6, 28)), 400.0)
        # An adjusted series of another source shows no jump and is reversed too.
        spliced = detail(self.days, source="crsp-splice", splits={self.split: 4.0})
        events = market_cap.split_events(spliced)
        self.assertEqual(market_cap.raw_close(spliced, events, D(2019, 6, 28)), 400.0)

    def test_market_cap_across_a_split(self):
        rows = detail(self.days, splits={self.split: 4.0})
        facts = {market_cap.SHARES: covers((D(2019, 4, 15), 10e6), (D(2019, 7, 20), 40e6))}
        for day in (D(2019, 6, 28), D(2019, 7, 15), D(2019, 8, 30)):  # before, between split and cover, after
            self.assertEqual(self.at(day, facts, rows)["mcap"], 4e9, day)

    def test_a_cover_count_filed_after_the_split_is_already_restated(self):
        rows = detail(self.days, splits={self.split: 4.0})
        facts = {market_cap.SHARES: covers((D(2019, 3, 31), 10e6), (D(2019, 6, 28), 40e6, D(2019, 7, 17)))}
        self.assertEqual(self.at(D(2019, 7, 31), facts, rows)["mcap"], 4e9)

    def test_share_splits_are_not_spin_off_ratios(self):
        for ratio in (2.0, 1.5, 4 / 3, 0.125, 0.005, 2.002, 7.0):
            self.assertTrue(market_cap.is_share_split(ratio), ratio)
        for ratio in (1.046, 1.065, 1.281, 1.402, 2.202, 0.955, 0.4873):
            self.assertFalse(market_cap.is_share_split(ratio), ratio)
        events = [(self.split, 1.281, "yahoo", True)]
        self.assertEqual(market_cap.share_factor(events, D(2019, 1, 1), D(2019, 12, 1)), 1.0)
        events = [(self.split, 0.4873, "yahoo", True)]  # reverse split with a distribution
        self.assertIsNone(market_cap.share_factor(events, D(2019, 1, 1), D(2019, 12, 1)))
        out = self.at(D(2019, 8, 30), {market_cap.SHARES: covers((D(2019, 4, 15), 10e6))},
                      detail(self.days, splits={self.split: 0.4873}))
        self.assertEqual((out["mcap"], out["unreliable"], out["flag"]), (None, True, "unknown_share_change"))

    def test_multi_class_issuer_uses_the_weighted_diluted_shares(self):
        facts = {market_cap.WEIGHTED: weighted((D(2019, 3, 31), 12e9), (D(2019, 6, 30), 13e9))}
        out = self.at(D(2019, 8, 30), facts, detail(self.days))
        self.assertEqual((out["mcap"], out["fallback"], out["flag"]), (1.3e12, True, "weighted_shares"))
        # A stale cover count (more than 200 days) falls back too; no source means missing, not unreliable.
        facts[market_cap.SHARES] = covers((D(2019, 1, 2), 5e6))
        self.assertTrue(self.at(D(2019, 8, 30), facts, detail(self.days))["fallback"])
        out = self.at(D(2019, 8, 30), {}, detail(self.days))
        self.assertEqual((out["mcap"], out["unreliable"], out["flag"]), (None, False, "no_shares"))

    def test_public_float_check(self):
        rows = detail(self.days)
        floats = [(D(2019, 4, 1), D(2019, 3, 29), None, 8e8)]
        good = {market_cap.SHARES: covers((D(2019, 4, 15), 10e6)), market_cap.FLOAT: floats}
        self.assertEqual(self.at(D(2019, 8, 30), good, rows)["flag"], "ok")
        # Class A equivalent shares: market cap a thousandth of the float.
        tiny = {market_cap.SHARES: covers((D(2019, 4, 15), 1e4)), market_cap.FLOAT: floats}
        out = self.at(D(2019, 8, 30), tiny, rows)
        self.assertEqual((out["mcap"], out["unreliable"], out["flag"]), (None, True, "float_ratio"))
        # The count of the float date is right but the latest filing is off by 1000.
        scaled = {market_cap.SHARES: covers((D(2019, 4, 15), 10e6), (D(2019, 7, 20), 10e9)),
                  market_cap.FLOAT: floats}
        self.assertTrue(self.at(D(2019, 8, 30), scaled, rows)["unreliable"])
        # Without a float an impossible size is unreliable.
        out = self.at(D(2019, 8, 30), {market_cap.SHARES: covers((D(2019, 4, 15), 1000.0))}, rows)
        self.assertEqual((out["unreliable"], out["flag"]), (True, "implausible"))

    def test_dollar_volume(self):
        rows = detail(self.days)
        self.assertEqual(market_cap.dollar_volume(rows, self.days, 100), 1e5)
        self.assertIsNone(market_cap.dollar_volume(rows, self.days, 40))


class Prices(unittest.TestCase):
    days = pit_fixture.sessions(D(2014, 1, 1), D(2018, 12, 31))

    def series(self, drift, noise, seed):
        value, out = 100.0, {}
        for i, d in enumerate(self.days):
            value *= math.exp(drift + noise * math.sin(seed + 1.7 * i) + noise * math.cos(seed * 3 + 0.013 * i * i))
            out[d] = value
        return out

    def test_momentum_and_volatility(self):
        p, spy = self.series(0.0004, 0.01, 1), self.series(0.0003, 0.008, 2)
        month_ends = library.month_end_indices(self.days)
        i = month_ends[-2]
        z = library.price_factors(p, spy, self.days, i, month_ends)
        d = self.days
        self.assertAlmostEqual(z["MOM_12_1"], p[d[i - 21]] / p[d[i - 252]] - 1)
        self.assertAlmostEqual(z["MOM_6_1"], p[d[i - 21]] / p[d[i - 126]] - 1)
        self.assertAlmostEqual(z["MOM_3M"], p[d[i]] / p[d[i - 63]] - 1)
        returns = [p[d[j]] / p[d[j - 1]] - 1 for j in range(i - 251, i + 1)]
        self.assertAlmostEqual(z["LOW_VOL"], -st.stdev(returns) * math.sqrt(252))

        points = library.monthly_points(d, i, month_ends)
        self.assertEqual(len(points), 38)
        self.assertEqual(len({(d[j].year, d[j].month) for j in points}), 38)
        own = {k: p[d[points[k - 1]]] / p[d[points[k]]] - 1 for k in range(1, 38)}
        market = {k: spy[d[points[k - 1]]] / spy[d[points[k]]] - 1 for k in range(1, 38)}
        x, y = [market[k] for k in range(2, 38)], [own[k] for k in range(2, 38)]
        beta, alpha = st.linear_regression(x, y)
        errors = [own[k] - alpha - beta * market[k] for k in range(2, 13)]
        self.assertAlmostEqual(z["LOW_BETA"], -beta)
        self.assertAlmostEqual(z["RESMOM_12_1"], sum(errors) / st.stdev(errors))
        self.assertAlmostEqual(z["MOM_PERSIST"], sum(own[k] > 0 for k in range(2, 13)) / 11)

    def test_short_or_broken_history_is_missing(self):
        p, spy = self.series(0.0004, 0.01, 1), self.series(0.0003, 0.008, 2)
        month_ends = library.month_end_indices(self.days)
        i = month_ends[20]  # 21 months of history: no regression
        z = library.price_factors(p, spy, self.days, i, month_ends)
        self.assertNotIn("RESMOM_12_1", z)
        self.assertNotIn("LOW_BETA", z)
        del p[self.days[i - 21]]
        self.assertNotIn("MOM_12_1", library.price_factors(p, spy, self.days, i, month_ends))

    def test_industry_relative_momentum_uses_the_universe_median(self):
        rows = {t: dict(MOM_12_1=v, sector_ff12=sector) for t, v, sector in
                (("A", 0.1, "Shops"), ("B", 0.3, "Shops"), ("C", 0.9, "Shops"), ("D", 0.2, "UNKNOWN"))}
        library.relative_momentum(rows, ["A", "B"])  # C is a member outside U_PIT
        self.assertAlmostEqual(rows["A"]["MOM_IND_REL"], -0.1)
        self.assertAlmostEqual(rows["C"]["MOM_IND_REL"], 0.7)
        self.assertNotIn("MOM_IND_REL", rows["D"])


# ---------------------------------------------------------------- whole panels

DAYS = pit_fixture.sessions(D(2015, 1, 1), D(2019, 6, 28))
SIGNAL = D(2018, 6, 29)
SPLIT = D(2018, 9, 4)  # after the signal: only the vendor adjustment of earlier quotes knows it
NAMES = ("AAA", "BBB", "CCC")


def dataset(root, truncated=False):
    """AAA splits 4:1 after SIGNAL. truncated: everything as it was known at SIGNAL (one more
    session with absurd prices follows, so that SIGNAL stays a signal date)."""
    days = [d for d in DAYS if d <= SIGNAL + 3 * ONE] if truncated else DAYS
    prices, details = {}, []
    for n, t in enumerate((*NAMES, "SPY", "QQQ")):
        series = {}
        for i, d in enumerate(DAYS):
            if d not in set(days):
                continue
            level = 100.0 + n + 0.05 * i + math.sin(i * (n + 1) * 0.7) + math.cos(i * i * 0.001 * (n + 1))
            if truncated and d > SIGNAL:
                level *= 7
            # Total return units are rescaled by later dividends; the ratios are what is known.
            series[d] = level * (1.0 if truncated else 0.9)
            if t in NAMES:
                close, split = 50.0 + n + math.sin(i), 0.0
                if truncated and t == "AAA":
                    close *= 4  # unadjusted: the split had not happened yet
                if t == "AAA" and d == SPLIT:
                    split = 4.0
                details.append((t, d, close, 1000.0 / (4 if truncated and t == "AAA" else 1), split, "yahoo"))
        prices[t] = series
    facts, audit = [], []
    ends = quarter_ends()
    for n, t in enumerate(NAMES):
        by_tag = company()
        by_tag[market_cap.SHARES] = covers(*((e + 20 * ONE, 1e8 * (n + 1) + i) for i, e in enumerate(ends)))
        by_tag[market_cap.FLOAT] = [(D(y + 1, 3, 1), D(y, 6, 29), None, 5e9 * (n + 1)) for y in (2015, 2016, 2017)]
        for tag, records in by_tag.items():
            taxonomy = "dei" if tag in (market_cap.SHARES, market_cap.FLOAT) else "us-gaap"
            unit = "shares" if tag == market_cap.SHARES else "USD"
            for available, end, start, value in records:
                if truncated and available >= SIGNAL:
                    continue
                assert (tag in FD_INSTANT) == (start is None)
                facts.append((t, taxonomy, tag, unit, "10-Q", start, end, available, value, available))
                if tag in {x for tags in TAGS.values() for x in tags}:
                    audit.append((t, tag, "10-Q", start, end, available, value, available))
        if truncated:  # a filing of the signal date itself, with absurd values, must be invisible
            end = D(2018, 6, 28)
            facts.append((t, "us-gaap", "Assets", "USD", "10-Q", None, end, SIGNAL, 1.0, SIGNAL))
            audit.append((t, "Assets", "10-Q", None, end, SIGNAL, 1.0, SIGNAL))
    tables = dict(
        securities=[(t, False) for t in NAMES],
        membership_events=[(t, D(2015, 1, 2), D(2015, 1, 2), True) for t in NAMES],
        sector_events=[(t, D(2015, 1, 2), D(2015, 1, 2), "Cnsmr", "Shops") for t in NAMES],
        identity=[(t, "1", "verified") for t in NAMES],
        fundamental_facts=audit,
        prices=prices)
    root = pit_fixture.write(root, days, tables, optional=("identity",))
    for name, rows in (("price_detail", details), ("fundamental_facts_fd", facts)):
        schema = FD_SCHEMA[name]
        sm.parquet(root / (name + ".parquet"), schema, [dict(zip([c for c, _ in schema], r)) for r in rows])
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["artifacts"] = [dict(path=p.name, bytes=p.stat().st_size, sha256=digest(p))
                             for p in sorted(root.glob("*.parquet"))]
    (root / "manifest.json").write_text(json.dumps(manifest))
    return root


class Panels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.pit = dataset(root / "full")
        cls.cut = dataset(root / "cut", truncated=True)
        for name, source in (("panel", cls.pit), ("panel_cut", cls.cut)):
            panel.build(source, root / name, workers=2, feature_set="fd-v1")
        cls.full = panel.read(root / "panel", feature_set="fd-v1")
        cls.truncated = panel.read(root / "panel_cut", feature_set="fd-v1")
        cls.root = root

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_truncating_everything_after_the_signal_changes_nothing(self):
        for t in NAMES:
            full, cut = self.full[(t, SIGNAL)], self.truncated[(t, SIGNAL)]
            self.assertEqual(set(full), set(cut))
            for key, value in full.items():
                if isinstance(value, float):
                    self.assertAlmostEqual(value, cut[key], places=9, msg=(t, key))
                else:
                    self.assertEqual(value, cut[key], (t, key))

    def test_the_rows_hold_every_factor_and_flag(self):
        row = self.full[("AAA", SIGNAL)]
        for factor in fd_protocol.design()["factors"].values():
            self.assertIn(factor["name"], row)
        self.assertEqual((row["mcap_unreliable"], row["mcap_fallback"], row["debt_assumed_zero"]),
                         (False, False, False))
        self.assertEqual((row["sector_ff5"], row["sector_ff12"], row["mcap_flag"]), ("Cnsmr", "Shops", "ok"))
        # shares of the latest cover x raw close (4 times the adjusted quote, before the split).
        i = DAYS.index(SIGNAL)
        self.assertAlmostEqual(math.exp(row["SIZE"]), (1e8 + 16) * (50 + math.sin(i)) * 4, delta=1.0)

    def test_the_evaluation_accepts_the_panel(self):
        data = PITData(self.pit, cfo_fallback=True)
        cohorts = factor_eval.universe_cohorts(data, self.full, factor_eval.signal_dates(data, D(2018, 1, 1)))
        self.assertTrue(all(len(c["names"]) == len(NAMES) for c in cohorts))
        rule = factor_eval.coverage_rule(cohorts, fd_protocol.design()["factors"], list(fd_protocol.PRIMARY), 3)
        self.assertIsInstance(rule["required_factors"], list)

    def test_historical_panel_and_feature_set_checks(self):
        panel.build(self.pit, self.root / "hist", workers=2, feature_set="fdhist-v1")
        rows = panel.read(self.root / "hist", feature_set="fdhist-v1")
        row = rows[("AAA", SIGNAL)]
        self.assertEqual(row["MOM_12_1"], self.full[("AAA", SIGNAL)]["MOM_12_1"])
        self.assertLessEqual(set(row), {*panel.PRICE_FACTORS, "DV63"})
        with self.assertRaises(ValueError):
            panel.read(self.root / "hist", feature_set="fd-v1")
        with self.assertRaises(ValueError):
            panel.read(self.root / "hist", feature_set="fd-v2")

    def test_variant_panel_changes_only_the_named_series(self):
        variant = dict(id="x", kind="void_day", events=[["BBB", "2018-03-15"]])
        panel.build(self.pit, self.root / "void", workers=2, feature_set="fd-v1", variant=variant)
        rows = panel.read(self.root / "void", feature_set="fd-v1")
        self.assertNotEqual(rows[("BBB", SIGNAL)]["MOM_12_1"], self.full[("BBB", SIGNAL)]["MOM_12_1"])
        self.assertEqual(rows[("AAA", SIGNAL)]["MOM_12_1"], self.full[("AAA", SIGNAL)]["MOM_12_1"])
        self.assertEqual(rows[("BBB", SIGNAL)]["SIZE"], self.full[("BBB", SIGNAL)]["SIZE"])


if __name__ == "__main__":
    unittest.main()
