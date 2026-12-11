"""Separate causal-date/fee-corrected research engine.

Economic holdings are total-return-index units, not broker-executable shares.
Exact fee reconciliation uses dollar traded notional on those units.
"""
import math
from backtesting.engine import combine, metrics
from strategies.ranking import SPECS, plan

def rebalance(cash,current,weights,fee):
    """Solve post-fee tradable NAV E' = E - fee * sum |E'w-current|."""
    if not 0<=fee<1 or cash<0 or any(v<0 or not math.isfinite(v) for v in current.values()) or any(w<0 or not math.isfinite(w) for w in weights.values()) or sum(weights.values())>1+1e-12:
        raise ValueError("Invalid rebalance inputs")
    E=cash+sum(current.values())
    names=sorted(set(current)|set(weights))
    def turnover(v):
        return sum(abs(v*weights.get(t,0)-current.get(t,0)) for t in names)
    lo,hi=0.,E
    for _ in range(80):
        mid=(lo+hi)/2
        if mid+fee*turnover(mid)>E: hi=mid
        else: lo=mid
    target={t:lo*w for t,w in weights.items() if w>0}
    trade=turnover(lo);cost=fee*trade
    remaining=E-sum(target.values())-cost
    if remaining<-1e-7*max(1,E): raise ArithmeticError("Negative cash")
    return target,max(0.,remaining),trade,cost

def simulate(data,signals,start,end,spec,fee=.001,initial=10000.,phase=0,planner=None):
    """planner replaces strategies.ranking.plan (same arguments as backtesting.engine.simulate)."""
    mode,allocation,n,freq=spec
    dates=[d for d in data.days if start<=d<=end]
    if len(dates)<2: raise ValueError("Insufficient fold sessions")
    idx={d:i for i,d in enumerate(data.days)}
    holdings={};last={};cash=initial;nav=[];fills=[];decisions=[]
    stale=forced=unfilled=0;initialized=False
    def sell(t,d,value,reason,charge):
        nonlocal cash
        q=holdings.pop(t);v=q*value;c=v*fee if charge else 0.
        cash+=v-c
        fills.append(dict(date=d,symbol=t,delta_shares=-q,price=value,notional=v,fee=c,reason=reason))
        return v,c
    for d in dates:
        flow=fees=0.;prev=data.days[idx[d]-1] if idx[d] else d
        # terminal outcome is processed on the event date, never used in a
        # prior signal. Explicit settlement is mandatory for a terminal loss.
        for t in sorted(list(holdings)):
            terminal=data.terminal.get(t)
            if terminal and terminal[0]==d:
                _,v=sell(t,d,terminal[1],"terminal_settlement",False)
                forced+=1;continue
            if (t,d) in data.halts:
                stale+=1;continue
            if d not in data.P[t]:
                raise ValueError(f"Unexplained missing held price: {t} {d}")
            last[t]=data.P[t][d]
            # membership removal only if effective and disclosed by previous
            # session; inability to trade a halt leaves the position locked.
            if t not in ("SPY","QQQ") and not data.member(t,prev):
                v,c=sell(t,d,last[t],"known_membership_exit",True)
                flow+=v;fees+=c;forced+=1
        if d in signals and (((d.month-1)%freq==phase) or not initialized) and (mode not in ("SPY","QQQ") or not initialized):
            initialized=True;s=signals[d]
            planned=(plan(s,mode,allocation,n,holdings,s["g5"]) if planner is None
                     else planner(d,s,mode,allocation,n,holdings,s["g5"]))
            locked={t:q for t,q in holdings.items() if (t,d) in data.halts}
            w={}
            for t,v in planned.items():
                terminal=data.terminal.get(t)
                if (t,d) in data.halts or (terminal and terminal[0]<=d):
                    unfilled+=1;continue
                if d not in data.P[t]:
                    raise ValueError(f"Unexplained missing execution quote: {t} {d}")
                w[t]=v
            current={t:q*last[t] for t,q in holdings.items() if t not in locked}
            target,cash,trade,cost=rebalance(cash,current,w,fee)
            new={**locked,**{t:v/data.P[t][d] for t,v in target.items()}}
            for t in sorted(set(current)|set(target)):
                delta=new.get(t,0.)-holdings.get(t,0.)
                if abs(delta)>1e-12:
                    v=abs(delta)*data.P[t][d]
                    fills.append(dict(date=d,symbol=t,delta_shares=delta,price=data.P[t][d],notional=v,fee=fee*v,reason="rebalance"))
            holdings=new;last.update({t:data.P[t][d] for t in target})
            flow+=trade;fees+=cost
            decisions.append(dict(date=d,signal_date=s["signal_date"],planned_weights=planned,
                                  filled_target_weights=w,shares=dict(holdings),fee=cost))
        book={t:q*last[t] for t,q in holdings.items()}
        value=cash+sum(book.values())
        if value<=0: raise ValueError("Portfolio exhausted; CAGR/log inference unavailable")
        nav.append(dict(date=d,nav=value,cash=cash,book=book,turnover_notional=flow,fees=fees))
    if not initialized: raise ValueError("No fold entry")
    return dict(nav=nav,fills=fills,decisions=decisions,missing_position_days=stale,forced_exits=forced,
                unfilled_orders=unfilled,initial=initial)

def run(data,signals,strategy,start,end,fee=.001,initial=10000.):
    if strategy in ("S04","S11"):
        specs=([("S01",0),("S06",0),("S07",0),("S10",0)] if strategy=="S04"
               else [("S01",p) for p in range(6)])
        sleeves=[simulate(data,signals,start,end,SPECS[k],fee,initial/len(specs),phase) for k,phase in specs]
        r=combine(sleeves,initial)
        r["unfilled_orders"]=sum(s["unfilled_orders"] for s in sleeves)
        return r
    return simulate(data,signals,start,end,SPECS[strategy],fee,initial)
