"""Standalone research simulator for benchmark-residual portfolios.
Adjusted total-return units; target limits at rebalances (not continuous caps).
No broker integration. Reuses the exact-fee solver without altering old engines.
"""
import math
from backtesting.corrected import rebalance

BENCHMARKS = {"SPY", "QQQ"}


def simulate(data, targets, start, end, fee=.001, initial=10000., freq=3):
    dates = [d for d in data.days if start <= d <= end]
    if len(dates) < 2:
        raise ValueError("Insufficient sessions")
    previous = dict(zip(data.days[1:], data.days))
    holdings, last, cash = {}, {}, initial
    nav, fills, decisions = [], [], []
    stale = forced = unfilled = 0
    initialized = False
    for d in dates:
        flow = fees = 0.
        prev = previous.get(d, d)
        forced_today = False
        for t in sorted(holdings):
            q = holdings[t]
            terminal = data.terminal.get(t)
            if terminal and terminal[0] == d:
                price, reason, charge = terminal[1], "terminal_settlement", 0.
            elif (t, d) in data.halts:
                stale += 1
                continue
            else:
                if d not in data.P.get(t, {}):
                    raise ValueError(f"Unexplained held missing quote: {t} {d}")
                last[t] = data.P[t][d]
                if t in BENCHMARKS or data.member(t, prev):
                    continue
                price, reason, charge = last[t], "known_membership_exit", fee
            value = q*price
            cost = value*charge
            cash += value-cost
            holdings.pop(t)
            fills.append(dict(date=d, symbol=t, delta_shares=-q, price=price,
                              notional=value, fee=cost, reason=reason))
            flow += value if charge else 0.
            fees += cost
            forced += 1
            forced_today = True
        due = d in targets and (not initialized or (d.month-1) % freq == 0)
        if due:
            planned = dict(targets[d])
            if not math.isclose(sum(planned.values()), 1., abs_tol=1e-10):
                raise ValueError("Target must sum to one")
            locked = {t:q for t,q in holdings.items() if (t,d) in data.halts}
            actual = {}
            rejected = 0.
            for t, w in sorted(planned.items()):
                if w <= 0:
                    continue
                terminal = data.terminal.get(t)
                if (t,d) in data.halts or (terminal and terminal[0] <= d):
                    unfilled += 1
                    rejected += w
                    continue
                if d not in data.P.get(t, {}):
                    raise ValueError(f"Unexplained missing execution quote: {t} {d}")
                actual[t] = w
            # Failed active slots remain passive; no redistribution to other stocks.
            if rejected:
                actual["SPY"] = actual.get("SPY", 0.) + rejected
            # A locked position cannot be resized. Conservatively avoid any new
            # direct stock targets while a position is locked, so no additional
            # active exposure is added on top of it. Document deviations.
            if locked:
                actual = {"SPY": 1.}
            current = {t:q*last[t] for t,q in holdings.items() if t not in locked}
            target, cash, trade, cost = rebalance(cash, current, actual, fee)
            new = {**locked, **{t:v/data.P[t][d] for t,v in target.items()}}
            for t in sorted(set(current)|set(target)):
                delta = new.get(t,0.)-holdings.get(t,0.)
                if abs(delta) > 1e-12:
                    value = abs(delta)*data.P[t][d]
                    fills.append(dict(date=d, symbol=t, delta_shares=delta, price=data.P[t][d],
                                      notional=value, fee=value*fee, reason="rebalance"))
            holdings = new
            last.update({t:data.P[t][d] for t in target})
            flow += trade
            fees += cost
            initialized = True
            decisions.append(dict(date=d, planned_weights=planned, actual_tradable_weights=actual,
                                  locked=sorted(locked), rejected_weight=rejected))
        elif forced_today and cash > 1e-8:
            # Reinvest forced-exit proceeds in SPY on the exit session, after fees.
            price = data.P["SPY"][d]
            value = cash/(1+fee)
            cost = value*fee
            q = value/price
            holdings["SPY"] = holdings.get("SPY",0.)+q
            last["SPY"] = price
            cash = max(0.,cash-value-cost)
            flow += value
            fees += cost
            fills.append(dict(date=d,symbol="SPY",delta_shares=q,price=price,
                              notional=value,fee=cost,reason="passive_residual"))
        book = {t:q*last[t] for t,q in holdings.items()}
        value = cash + sum(book.values())
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Invalid NAV")
        nav.append(dict(date=d,nav=value,cash=cash,book=book,turnover_notional=flow,fees=fees))
    if not initialized:
        raise ValueError("No entry signal")
    return dict(nav=nav,initial=initial,fills=fills,decisions=decisions,
                forced_exits=forced,missing_position_days=stale,unfilled_orders=unfilled)
