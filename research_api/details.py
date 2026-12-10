"""Read-only, integrity-checked derived data for the research dashboard."""
import math
from research_api.service import Problem,read_sealed,read_json,sha,valid_id,iso,STOCK,CONTROLS

def verified_detail(path,expected):
    if not expected:raise Problem(409,"detail_not_sealed_rerun_required")
    try:
        if sha(path)!=expected:raise Problem(409,"artifact_integrity_failure")
        return read_json(path)
    except (OSError,ValueError):raise Problem(409,"result_missing_or_invalid")

def curve(root,job,strategy):
    if strategy not in STOCK+CONTROLS:raise Problem(400,"unknown_strategy")
    p,seal=read_sealed(root,job)
    kind=job["request"]["kind"]
    if kind=="parity":
        rows=verified_detail(p.parent/strategy/"nav.json",seal.get("nav_sha256",{}).get(strategy))
    elif kind=="benchmark":
        rows=read_json(p).get("curves",{}).get(strategy)
        if rows is None:raise Problem(409,"detail_not_sealed_rerun_required")
    else:raise Problem(400,"curve_requires_backtest")
    if not isinstance(rows,list) or not rows or len(rows)>10000:raise Problem(409,"invalid_curve")
    points=[];peak=10000.;prev=None
    for row in rows:
        day=iso(row["date"]);v=row["nav"]
        if (prev and day<=prev) or type(v) not in (int,float) or not math.isfinite(v) or v<0:raise Problem(409,"invalid_curve")
        peak=max(peak,v);points.append({"date":str(day),"nav":v,"drawdown_pct":100*(v/peak-1)})
        prev=day
    return {"strategy":strategy,"points":points,"evidence":"benchmark_only" if kind=="benchmark" else "exploratory_parity","initial_usd":10000}

def robustness(root,job,strategy):
    if job["request"]["kind"]!="robustness" or strategy not in STOCK:raise Problem(400,"invalid_robustness_strategy")
    p,seal=read_sealed(root,job)
    x=verified_detail(p.parent/(strategy+".json"),seal.get("robustness_sha256",{}).get(strategy))
    out={k:x[k] for k in ("baseline","costs","sizes","frequencies","calendar_phases","exclusion","bootstrap","subperiods","sweep_limitation") if k in x}
    # Expose scenario statistics, not raw facts, individual random trials or symbol contribution data.
    rc=x.get("random_control")
    if rc:out["random_control"]={k:rc[k] for k in ("cagr_distribution","candidate_percentile","note") if k in rc}
    if "exclusion" in out:out["exclusion"]=[{k:v for k,v in row.items() if k!="excluded"} for row in out["exclusion"]]
    return {"evidence":"exploratory_robustness","strategy":strategy,"scenarios":out}

def dataset_details(registry,key):
    valid_id(key)
    row=registry.entries().get(key)
    if row is None:raise Problem(404,"unknown_dataset")
    try:fp=registry.fingerprints(key,row)
    except OSError:raise Problem(409,"dataset_unavailable")
    if row["kind"]=="independent":
        m=read_json(registry.safe_path("data","independent",key,"manifest.json"))
        return {"id":key,"kind":row["kind"],"fingerprints":fp,"source_kind":m.get("kind"),"schema_version":m.get("schema_version"),"note":"Curator-attested contract; no independence certification."}
    report=read_json(registry.safe_path("data","validation",key+".json"))
    m=read_json(registry.safe_path("data","normalized",key,"manifest.json"))
    coverage=report.get("coverage",{}).get("yahoo",[])
    return {"id":key,"kind":row["kind"],"fingerprints":fp,"validation_status":report.get("status"),"profile":report.get("profile"),
            "error_count":len(report.get("errors",[])),"warning_count":len(report.get("warnings",[])),
            "tables":[{"table":a["path"],"rows":a["rows"]} for a in m.get("artifacts",[])],
            "price_series":len(coverage),"first_date":min((r[1] for r in coverage),default=None),
            "last_date":max((r[2] for r in coverage),default=None),"note":"Manifest and quality status, not a rights or independence certification."}
