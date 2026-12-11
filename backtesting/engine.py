"""Daily close-to-close portfolio parity engine.

Uses adjusted closes and intentionally reproduces approximate fee sizing.
No live order routing. Missing prices are marked stale and locked.
"""
import collections
import math
import statistics as st
from strategies.ranking import SPECS, plan

def simulate(data, signals, start, end, spec, fee=.001, initial=10000., phase=0, planner=None,
             exec_filter=True, last_day_exit=False, exact_fee=False, known_exits=False, unfilled=False):
    """exec_filter=False (V5) and last_day_exit=True (V6) are diagnostics, never the legacy rule.

    The last three switch single corrected rules on for the attribution ladder: exact_fee solves
    the cash balance, known_exits sells a removal disclosed by the previous session and applies
    data.terminal settlements, unfilled leaves the slot of an untradable order in cash.
    """
    mode,allocation,n,freq=spec
    dates=[d for d in data.days if start<=d<=end]
    if len(dates)<2: raise ValueError("At least two common sessions required")
    cash=initial; holdings={}; last={}; nav=[]; fills=[]; decisions=[]
    initialized=False; missing=forced=0
    following=dict(zip(data.days,data.days[1:])) if last_day_exit else {}
    previous=dict(zip(data.days[1:],data.days)) if known_exits else {}
    def stays(t,d):
        return data.member(t,d) and (not last_day_exit or d not in following or data.member(t,following[d]))
    for d in dates:
        flow=0.; fees=0.
        for t in list(holdings):
            terminal=data.terminal.get(t) if known_exits else None
            if terminal and terminal[0]==d:
                qty=holdings.pop(t); v=qty*terminal[1]; cash+=v; flow+=v; forced+=1
                fills.append(dict(date=d,symbol=t,delta_shares=-qty,price=terminal[1],notional=v,reason="terminal_settlement"))
                continue
            if d in data.P[t] and (t,d) not in data.halts:
                last[t]=data.P[t][d]
                gone=not data.member(t,previous.get(d,d)) if known_exits else not stays(t,d)
                if t not in ("SPY","QQQ") and gone:
                    qty=holdings.pop(t); v=qty*last[t]; c=v*fee
                    cash+=v-c; flow+=v; fees+=c; forced+=1
                    fills.append(dict(date=d,symbol=t,delta_shares=-qty,price=last[t],notional=v,reason="membership_exit"))
            else: missing+=1
        val=cash+sum(q*last[t] for t,q in holdings.items())
        if d in signals and (((d.month-1)%freq==phase) or not initialized) and (mode not in ("SPY","QQQ") or not initialized):
            initialized=True
            w=(planner(d,signals[d],mode,allocation,n,holdings,data.G5) if planner is not None
               else plan(signals[d],mode,allocation,n,holdings,data.G5))
            if exec_filter:
                w={t:v for t,v in w.items() if t in ("SPY","QQQ") or stays(t,d)}
            if unfilled:
                w={t:v for t,v in w.items() if d in data.P[t] and (t,d) not in data.halts}
            if known_exits:
                w={t:v for t,v in w.items() if t not in data.terminal or data.terminal[t][0]>d}
            locked={t:q for t,q in holdings.items() if d not in data.P[t] or (t,d) in data.halts}
            lv=sum(q*last[t] for t,q in locked.items())
            cur={t:q*last[t] for t,q in holdings.items() if t not in locked}
            if exact_fee:
                from backtesting.corrected import rebalance  # imported here: corrected imports this module
                target,rest,traded,c=rebalance(cash,cur,{t:v for t,v in w.items() if t not in locked},fee)
                scale=1.
            else:
                target={t:(val-lv)*v for t,v in w.items() if t not in locked}
                traded=sum(abs(target.get(t,0)-cur.get(t,0)) for t in sorted(set(target)|set(cur)))
                c=fee*traded
                scale=(val-lv-c)/max(1e-12,val-lv)
                if scale<0: raise ValueError("Insufficient tradable capital for fees")
                rest=max(0,val-lv-c-sum(v*scale for v in target.values()))
            flow+=traded; fees+=c
            new={**locked,**{t:v*scale/data.P[t][d] for t,v in target.items()}}
            for t in sorted(set(cur)|set(target)):
                delta=new.get(t,0)-holdings.get(t,0)
                if abs(delta)>1e-12:
                    fills.append(dict(date=d,symbol=t,delta_shares=delta,price=data.P[t][d],
                                      notional=abs(delta)*data.P[t][d],reason="rebalance"))
            cash=rest
            holdings=new; last.update({t:data.P[t][d] for t in target})
            decisions.append(dict(date=d,signal_date=signals[d]["signal_date"],eligible=len(signals[d]["blocks"]),weights=w,fee_estimate=c,shares=dict(holdings)))
        book={t:q*last[t] for t,q in holdings.items()}
        nav.append(dict(date=d,nav=cash+sum(book.values()),cash=cash,book=book,turnover_notional=flow,fees=fees))
    if not initialized: raise ValueError("No rebalance signals in requested period")
    return dict(nav=nav,fills=fills,decisions=decisions,missing_position_days=missing,forced_exits=forced,initial=initial)

def combine(sleeves, initial=10000.):
    # Independent capital sleeves, no transfers/netting or forced equalization.
    nav=[]; fills=[]; decisions=[]
    for i,rows in enumerate(zip(*(s["nav"] for s in sleeves))):
        assert len({r["date"] for r in rows})==1
        book=collections.defaultdict(float)
        for r in rows:
            for t,v in r["book"].items(): book[t]+=v
        nav.append(dict(date=rows[0]["date"],nav=sum(r["nav"] for r in rows),
                        cash=sum(r["cash"] for r in rows),book=dict(book),
                        turnover_notional=sum(r["turnover_notional"] for r in rows),fees=sum(r["fees"] for r in rows)))
    for i,s in enumerate(sleeves):
        fills.extend(dict(r,sleeve=i+1) for r in s["fills"])
        decisions.extend(dict(r,sleeve=i+1) for r in s["decisions"])
    return dict(nav=nav,fills=fills,decisions=decisions,initial=initial,
                missing_position_days=sum(s["missing_position_days"] for s in sleeves),
                forced_exits=sum(s["forced_exits"] for s in sleeves))

def run(data, signals, strategy,start,end,fee=.001,initial=10000.,phase=0,**options):
    """strategy is a legacy ID or a (selector, allocation, positions, frequency) tuple."""
    if strategy=="S04":
        ids=["S01","S06","S07","S10"]
        return combine([simulate(data,signals,start,end,SPECS[k],fee,initial/4,**options) for k in ids],initial)
    if strategy=="S11":
        return combine([simulate(data,signals,start,end,SPECS["S01"],fee,initial/6,p,**options) for p in range(6)],initial)
    spec=SPECS[strategy] if isinstance(strategy,str) else strategy
    return simulate(data,signals,start,end,spec,fee,initial,phase,**options)

def extended(result, g5):
    """Reported checkpoint measures beyond metrics(): concentration and pre-v8 turnover."""
    nav=result["nav"]
    years=(nav[-1]["date"]-nav[0]["date"]).days/365.25
    forced=collections.defaultdict(float)
    for f in result["fills"]:
        if f["reason"]=="membership_exit": forced[f["date"]]+=f["notional"]
    top=[]; group=[]
    for row in nav:
        groups=collections.defaultdict(float)
        for t,v in row["book"].items(): groups[g5.get(t,t)]+=v
        top.append(max(row["book"].values(),default=0)/row["nav"])
        group.append(max(groups.values(),default=0)/row["nav"])
    return dict(annual_turnover_excl_forced=sum((r["turnover_notional"]-forced[r["date"]])/r["nav"] for r in nav)/years,
                mean_max_weight_pct=100*st.mean(top), mean_max_group_weight_pct=100*st.mean(group))

def annual_returns(result):
    out={}; last={}
    for r in result["nav"]: last[r["date"].year]=r["nav"]
    previous=result["initial"]
    for year,v in sorted(last.items()):
        out[str(year)]=100*(v/previous-1); previous=v
    return out

def metrics(result, anchor=None):
    """anchor (V7) replaces the first execution date as the start of the CAGR clock."""
    nav=result["nav"]; v=[r["nav"] for r in nav]; initial=result["initial"]
    years=(nav[-1]["date"]-(anchor or nav[0]["date"])).days/365.25
    r=[v[0]/initial-1]+[y/x-1 for x,y in zip(v,v[1:])]
    peak=initial; dd=0
    for x in v: peak=max(peak,x); dd=min(dd,x/peak-1)
    sd=st.stdev(r)
    return dict(final_nav=v[-1],cagr_pct=100*((v[-1]/initial)**(1/years)-1),
                total_return_pct=100*(v[-1]/initial-1),max_drawdown_pct=100*dd,
                sharpe=st.mean(r)/sd*math.sqrt(252) if sd else None,
                annual_turnover=sum(row["turnover_notional"]/row["nav"] for row in nav)/years,
                total_fees=sum(row["fees"] for row in nav),
                mean_positions=st.mean(len(row["book"]) for row in nav),
                missing_position_days=result["missing_position_days"],forced_exits=result["forced_exits"],
                sessions=len(nav))
