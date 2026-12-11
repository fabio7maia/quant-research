"""Synthetic factor-discovery data. Every value is invented for software tests.

Securities have a latent drift q in [-1, 1]; the "informative" factors are q plus noise (negated
for the factors whose registered sign is negative), the others are pure noise.
"""
import copy
import datetime as dt
import math
import random

from validation import fd_protocol
from validation.pit_data import FALLBACK, PITData

NAMED = ["DF", "DXC", "FRC", "SIVB", "SBNY", "WBA", "ABMD", "MRNA"]
INFORMATIVE = ("MOM_12_1", "ASSET_GROWTH", "REV_GROWTH")


class FakeData:
    """The part of PITData the evaluation reads."""
    member = PITData.member
    exclusion = PITData.exclusion
    state = staticmethod(PITData.state)

    def __init__(self, days, prices, members, terminal=None, sectors=None, prior=(), kind="synthetic"):
        self.days, self.P, self.terminal = days, prices, dict(terminal or {})
        self.M = {t: [(e, e - dt.timedelta(days=1), True)] for t, e in members.items()}
        self.S = sectors or {}
        self.prior = {t: t in prior for t in members}
        self.verified_ids = set(members)
        self.halts, self.excluded = set(), {}
        self.manifest = dict(kind=kind)
        self.manifest_hash = "synthetic"


def weekdays(first, last):
    return [first + dt.timedelta(days=i) for i in range((last - first).days + 1)
            if (first + dt.timedelta(days=i)).weekday() < 5]


def market(first=dt.date(2012, 1, 2), last=dt.date(2019, 12, 31), n=60, seed=1):
    rng = random.Random(seed)
    days = weekdays(first, last)
    ids = NAMED + ["T%02d" % i for i in range(n - len(NAMED))]
    q = {t: (i - (n - 1) / 2) / ((n - 1) / 2) for i, t in enumerate(rng.sample(ids, len(ids)))}
    prices = {}
    for t in ids:
        value, series = 100.0, {}
        for d in days:
            value *= math.exp(0.0004 * q[t] + rng.gauss(0, 0.01))
            series[d] = value
        prices[t] = series
    for t in ("SPY", "QQQ"):
        prices[t] = {d: 100.0 for d in days}
    terminal = {}
    for t, when in (("SIVB", -150), ("SBNY", -150), ("WBA", -120), ("ABMD", -300), ("T00", -200)):
        d = days[when]
        prices[t] = {x: v for x, v in prices[t].items() if x < d}
        terminal[t] = (d, prices[t][days[when - 1]])
    prices["T01"] = {x: v for x, v in prices["T01"].items() if x < days[-250]}  # ends, no settlement
    members = {t: dt.date(1990, 1, 1) for t in ids}
    sectors = {t: [(dt.date(1990, 1, 1), dt.date(1990, 1, 1), ("Cnsmr", "HiTec")[i % 2], ("Shops", "BusEq")[i % 2])]
               for i, t in enumerate(ids)}
    sectors["T02"] = [(dt.date(1990, 1, 1), dt.date(1990, 1, 1), "Other", "Money")]
    sectors["T03"] = [(FALLBACK, FALLBACK, "Cnsmr", "Shops")]
    prior = ids[-6:]
    return FakeData(days, prices, members, terminal, sectors, prior), q


def panel(data, q, protocol, seed=2, hist=False):
    """A row for every member at every month end, as factors.panel.read would return it."""
    rng = random.Random(seed)
    days = data.days
    ends = [d for i, d in enumerate(days[:-1]) if days[i + 1].month != d.month]
    out = {}
    for s in ends:
        for t in sorted(data.prior):
            if not data.member(t, s):
                continue
            row = {}
            for fid, f in protocol["factors"].items():
                if hist and f["kind"] != "price":
                    continue
                signal = (f["sign"] or -1) * q[t] if f["name"] in INFORMATIVE else 0.0
                row[f["name"]] = signal + rng.gauss(0, 0.5 if f["name"] in INFORMATIVE else 1.0)
            if not hist:
                known = [r for r in data.S.get(t, []) if r[0] != FALLBACK]
                row.update(sector_ff5=known[-1][2] if known else "UNKNOWN",
                           sector_ff12=known[-1][3] if known else "UNKNOWN",
                           mcap_unreliable=t == "T04", mcap_fallback=t == "T05", debt_assumed_zero=t == "T06")
            out[(t, s)] = row
    return out


def protocol(required=None, trials=200):
    """The registered design with test periods, events and a small bootstrap."""
    p = copy.deepcopy(fd_protocol.design(required, [["T10", "2015-03-02", 0.03]]))
    p["statistics"]["bootstrap"]["trials"] = trials
    p["periods"]["exploratory"] = dict(
        first_signal="2012-12-01", horizon_end_before="2019-12-31",
        subperiods=[["2012-12-01", "2014-12-31"], ["2015-01-01", "2016-12-31"], ["2017-01-01", "2019-12-31"]])
    p["periods"]["historical"] = dict(first_signal="2000-12-01", last_signal="2004-12-31",
                                      horizon_end_on_or_before="2004-12-31")
    events = {"df_void": [["DF", "2013-05-24"]], "dxc_frc_void": [["DXC", "2016-03-24"], ["FRC", "2017-05-03"]]}
    for v in p["sensitivities"]:
        if v["id"] in events:
            v["events"] = events[v["id"]]
    return p


def study(seed=1):
    """(data, panel, hist data, hist panel, protocol, variant panels)."""
    p = protocol()
    data, q = market(seed=seed)
    hist, hq = market(dt.date(2000, 1, 3), dt.date(2005, 6, 30), seed=seed + 10)
    base = panel(data, q, p)
    variants = {v["id"]: base for v in p["sensitivities"] if v.get("changes_prices")}
    return data, base, hist, panel(hist, hq, p, hist=True), p, variants


def values(**changes):
    """Gate inputs of a factor that passes everything."""
    out = dict(ic=0.05, p=0.001, bh=0.01, holm=0.01, ic_consistency=[0.03, 0.06], subperiod_ic=[0.04, 0.05, 0.02],
               q1_excess_pp_year=2.0, unseen_ic=0.03, unseen_q1_excess_pp=0.5, hist_ic=0.02, promotable=True)
    out.update(changes)
    return out
