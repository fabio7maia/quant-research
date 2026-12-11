"""Pre-registered design of the factor-discovery phase, its freeze and the guard.

    python -m validation.fd_protocol --freeze   # once, on a clean tree, after fd-08
    python -m validation.fd_protocol --check    # frozen protocol, code and data unchanged

design() is the whole pre-registered plan (docs/plans/factor-discovery-and-sustainable-alpha.md).
--freeze adds the code, input and data hashes and writes
results/factor-discovery/frozen/protocol-fd-v1.json with its .sha256. The evaluation reads every
threshold from that file, never from design().

--freeze needs results/factor-discovery/coverage/u_eval.json, written by the coverage report
(fd-08): {"required_factors": ["A1", ...]} - the primary factors kept in the U_EVAL
intersection after the 250 names rule (validation.factor_eval.coverage_rule).

Amendments (committed files in results/factor-discovery/frozen/amendments/*.json) may only
replace code or data hashes: {"reason": "...", "code": {path: sha}, "data": {name: sha}}.
An amendment that was not part of the commit of the first evaluation run (done or failed) is post hoc:
nothing can be promoted by a run that uses it.
"""
import argparse
import collections
import csv
import datetime as dt
import json
from pathlib import Path
import subprocess

from ingestion.normalize import digest
from validation import fd_registry

PROTOCOL_ID = "protocol-fd-v1"
FROZEN = Path("results/factor-discovery/frozen")
PROTOCOL = FROZEN / "protocol-fd-v1.json"
SHA = FROZEN / "protocol-fd-v1.sha256"
AMENDMENTS = FROZEN / "amendments"
U_EVAL = Path("results/factor-discovery/coverage/u_eval.json")
SPINOFFS = Path("results/factor-discovery/integrity/spinoff_consistency.csv")
EVIDENCE = Path("datasets/settlement_evidence.csv")
# Files holding contingent rights (columns label, value_per_share_usd, contingent_nominal_usd).
RIGHTS = (Path("datasets/settlement_overrides.csv"), Path("datasets/settlement_contingents.csv"))
INPUTS = (str(SPINOFFS), "datasets/price_overrides.csv", str(EVIDENCE), *map(str, RIGHTS))
VERIFIED = ("ABMD", "WBA")  # defaults of design(); --freeze reads both from the files above
CONTINGENT = {"WBA": dict(cash_usd=11.45, contingent_usd=3.00), "ABMD": dict(cash_usd=380.0, contingent_usd=35.0)}
# Outputs of a run; every other change makes the tree dirty.
OUTPUT_PREFIXES = ("results/factor-discovery/registry.json", "results/factor-discovery/factors/")
CODE_FILES = (
    "factors/engine.py", "factors/library.py", "factors/market_cap.py", "factors/panel.py",
    "validation/pit_data.py", "validation/independent.py", "validation/inference.py", "validation/ranking_ic.py",
    "validation/factor_eval.py", "validation/fd_protocol.py", "validation/fd_registry.py",
    "backtesting/corrected.py",
)

# id: (name, factor family, expected sign (0 = two-sided), kind, uses MCAP, previously exposed, formula)
PRIMARY = {
    "A1": ("MOM_12_1", "momentum", 1, "price", False, True, "TR(i-21)/TR(i-252)-1"),
    "A2": ("MOM_6_1", "momentum", 1, "price", False, False, "TR(i-21)/TR(i-126)-1"),
    "A3": ("RESMOM_12_1", "momentum", 1, "price", False, False,
           "OLS of monthly R_k on SPY R_k, k=2..37, >=30 months; sum(e_2..e_12)/sd(e_2..e_12)"),
    "B1": ("CFO_GROWTH", "growth", 1, "accounting", False, True,
           "(TTM CFO - previous TTM CFO)/Assets at dates[4]; 9 quarter chain"),
    "B2": ("REV_GROWTH", "growth", 0, "accounting", False, True, "TTM revenue/previous TTM revenue-1, previous > 0, both from one tag, else merged tags"),
    "B3": ("ASSET_GROWTH", "growth", -1, "accounting", False, False, "Assets(e)/Assets(e-1y)-1"),
    "C1": ("GP_A", "quality", 1, "accounting", False, False, "TTM GrossProfit/AvgAssets"),
    "C2": ("OP_A", "quality", 1, "accounting", False, True, "TTM OperatingIncomeLoss/AvgAssets"),
    "C3": ("ACCRUALS", "quality", -1, "accounting", False, True, "(TTM NI - TTM CFO)/AvgAssets"),
    "D1": ("EBIT_EV", "value", 1, "accounting", True, False,
           "TTM OperatingIncomeLoss/(MCAP+debt+preferred+minority-cash); EV<=0 missing"),
    "D2": ("FCF_YIELD", "value", 1, "accounting", True, False, "(TTM CFO - TTM CapEx)/MCAP"),
    "D3": ("BM", "value", 1, "accounting", True, False, "StockholdersEquity(e)/MCAP; <=0 missing"),
    "E1": ("SUE", "surprise", 1, "accounting", False, False,
           "d=NI_q(t)-NI_q(t-4); d_e/sd(8 previous d), >=6, (s-e)<=135d"),
    "F1": ("LOW_VOL", "risk", 1, "price", False, True, "-sd(252 daily total returns)*sqrt(252), >=240 valid"),
}
SECONDARY = {
    "S1": ("MOM_3M", "momentum", 1, "price", False, False, "TR(i)/TR(i-63)-1"),
    "S2": ("MOM_IND_REL", "momentum", 1, "price", False, True, "A1 - FF12 (PIT) median of A1 in U_PIT"),
    "S3": ("MOM_PERSIST", "momentum", 1, "price", False, False, "share of positive R_2..R_12"),
    "S4": ("ROIC", "quality", 1, "accounting", False, True, "factors.engine ROIC"),
    "S5": ("EP", "value", 1, "accounting", True, False, "TTM NI/MCAP"),
    "S6": ("LOW_BETA", "risk", 1, "price", False, False, "-beta of the A3 regression"),
}
CONTROLS = {"SIZE": "ln MCAP", "DV63": "median close*volume over 63 sessions", "LEVERAGE": "debt/Assets"}
TAGS_USED = {
    "ni": "factors.engine.TAGS['ni']",
    "cfo": ["NetCashProvidedByUsedInOperatingActivities",
            "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax"],  # merged series: first tag wins; 0 missing
    "revenue_growth": "first revenue tag with both TTM ending no earlier than the merged TTM, else merged series",
    "gross_profit": ["GrossProfit", "revenue - (CostOfRevenue|CostOfGoodsAndServicesSold|CostOfGoodsSold)"],
    "operating_income": ["OperatingIncomeLoss"], "assets": ["Assets"], "cash": "factors.engine.TAGS['cash']",
    "equity": ["StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest - MinorityInterest"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets", "0 flagged"],
    "debt": ["LongTermDebt", "LongTermDebtAndCapitalLeaseObligations",
             "LongTermDebtNoncurrent + (LongTermDebtCurrent|DebtCurrent|0)", "+ (ShortTermBorrowings|0)",
             "no long-term tag: 0 flagged debt_assumed_zero"],
    "ev_extra": ["PreferredStockValue", "MinorityInterest"],
    "shares": ["dei:EntityCommonStockSharesOutstanding", "WeightedAverageNumberOfDilutedSharesOutstanding"],
    "public_float": ["dei:EntityPublicFloat"],
}
HORIZONS = [3, 6, 12, 24, 36]
SECONDARY_HORIZONS = [3, 6, 12]  # keeps phase 3 within the 130 cell budget
BLENDS = {"K2": {"B1": 0.7, "A1": 0.3}, "K3": {"B1": 0.5, "A1": 0.5}, "K4": {"B1": 0.3, "A1": 0.7}}
DATA_PATHS = {  # relative to the data root
    "pit": "pit/sp500pit-v4", "hist": "pit/sp500hist-v1",
    "panel": "derived/panel-fd-v1", "panel_hist": "derived/panel-fdhist-v1",
    "panel:df_void": "derived/panel-fd-v1-df_void",
    "panel:dxc_frc_void": "derived/panel-fd-v1-dxc_frc_void",
    "panel:f17_yahoo": "derived/panel-fd-v1-f17_yahoo",
}


def factor_table(table, role):
    return {k: dict(name=v[0], family=v[1], sign=v[2], kind=v[3], uses_mcap=v[4], previously_exposed=v[5],
                    formula=v[6], role=role) for k, v in table.items()}


def cells(factors, required):
    """The declared phase 3 cells; a factor dropped from U_EVAL is measured on U_OWN."""
    out = []

    def add(factor, universe, horizon):
        out.append(dict(id=f"{factor}|{universe}|{horizon}", factor=factor, universe=universe, horizon=horizon))

    for k, f in factors.items():
        if f["role"] == "primary":
            primary = "U_EVAL" if k in required else "U_OWN"
            for h in HORIZONS:
                add(k, primary, h)
            add(k, "U_UNSEEN", 6)
            if f["kind"] == "price":
                add(k, "U_PIT_ALL", 6)
                add(k, "HIST", 6)
            elif primary != "U_OWN":
                add(k, "U_OWN", 6)
        else:
            for h in SECONDARY_HORIZONS:
                add(k, "U_EVAL", h)
    for k in BLENDS:
        add(k, "U_EVAL", 6)
    return out


def sensitivities(f17_events, verified=VERIFIED, rights=None):
    """One at a time against the base; every mandatory one is required for GO."""
    verified, rights = sorted(verified), rights or CONTINGENT
    return [
        dict(id="df_void", kind="void_day", events=[["DF", "2013-05-24"]], changes_prices=True),
        dict(id="dxc_frc_void", kind="void_day", events=[["DXC", "2020-03-24"], ["FRC", "2023-05-03"]],
             changes_prices=True),
        dict(id="sivb_sbny_zero", kind="settlement_zero", labels=["SIVB", "SBNY"]),
        dict(id="unverified_minus30", kind="terminal_return", value=-0.30, verified=verified,
             excluded_labels=["SIVB", "SBNY"]),
        dict(id="unverified_0", kind="terminal_return", value=0.0, verified=verified,
             excluded_labels=["SIVB", "SBNY"]),
        # The base value of a right holder is the cash paid (override or last close).
        dict(id="contingent_nominal", kind="contingent", rights=rights),
        dict(id="f17_yahoo", kind="day_return", events=f17_events, changes_prices=True),
        dict(id="current_sector", kind="current_sector"),
        dict(id="mrna_excluded", kind="exclude", labels=["MRNA"]),
        dict(id="exclude_debt_assumed_zero", kind="exclude_flag", flag="debt_assumed_zero"),
        dict(id="exclude_mcap_fallback", kind="exclude_flag", flag="mcap_fallback"),
        dict(id="hist_delisting_minus30", kind="hist_delisting", sample="hist", value=-0.30, drop=0.80,
             sessions=252),
    ]


def design(required=None, f17_events=(), verified=VERIFIED, rights=None):
    """The whole pre-registered design (no hashes)."""
    factors = {**factor_table(PRIMARY, "primary"), **factor_table(SECONDARY, "secondary")}
    required = list(PRIMARY) if required is None else [k for k in PRIMARY if k in required]
    return dict(
        id=PROTOCOL_ID,
        factors=factors,
        controls=dict(CONTROLS, note="no IC; attribution and correlation only"),
        tags=TAGS_USED,
        notation=dict(
            signal="last session of each month", execution="next session",
            visibility="available_date < s", ttm_max_age_days=180, ttm_annual_fallback_days=456,
            instant_max_age_days=200, sector="last non-FALLBACK sector_events row, else UNKNOWN",
            mcap_float_ratio_range=[0.5, 5], financials="FF12 Money: no accounting factors, not in U_EVAL"),
        universes=dict(
            required_factors=required, dropped_factors=[k for k in PRIMARY if k not in required],
            min_mean_u_eval=250, dropped_factor_rule="u_own_primary",
            u_pit="S&P 500 member at s, verified identity, no duplicate class, not terminal, priced and not halted",
            u_eval="U_PIT, known non-Money sector, mcap reliable, all required factors present",
            u_own="U_PIT with the factor; accounting factors also known non-Money sector (value: mcap reliable); "
                  "primary universe of a dropped factor, gated and promotable on it",
            u_pit_all="price factors only, financials included",
            u_unseen="primary universe without the prior_research ledger",
            hist="sp500hist-v1 members 1996-2012, price factors only"),
        periods=dict(
            exploratory=dict(first_signal="2012-12-01", horizon_end_before="2026-12-09",
                             subperiods=[["2012-12-01", "2016-11-30"], ["2016-12-01", "2020-11-30"],
                                         ["2020-12-01", "2026-12-31"]]),
            historical=dict(first_signal="1996-12-01", last_signal="2012-12-31",
                            horizon_end_on_or_before="2012-12-31"),
            prospective="first quarterly signal strictly after the prospective protocol commit "
                        "(2026-12-31 if frozen before, else 2027-03-31); no historical holdout"),
        horizons_months=HORIZONS,
        primary_horizon=6,
        cells=cells(factors, required),
        statistics=dict(
            metric="Spearman IC of the signed factor against total return, monthly overlapping cohorts",
            forward_return="close of E to the first session >= E + h months (ranking_ic.forward_return)",
            hac=dict(estimator="hansen_hodrick", kernel="uniform", lags="horizon_months - 1",
                     fallback="newey_west (Bartlett) when the Hansen-Hodrick variance is not positive",
                     fallback_lags="2 * horizon_months",
                     applies_to="every overlapping cohort t: promotion, indication, Holm, BH, secondary, "
                                "Fama-MacBeth, blend differences"),
            p_value="one-sided in the registered direction; two-sided for B2",
            p_reference=dict(distribution="student_t", df="max(1, floor(monthly_cohorts / horizon_months) - 1)",
                             applies_to="every HAC t: promotion, indication, Holm and BH"),
            bootstrap=dict(kind="stationary", mean_block=12, trials=10000, seed=0, level=0.95),
            monotonic_relation_test="Patton-Timmermann over quintiles, descriptive",
            min_names_per_cohort=20, min_names_per_sector=10,
            annualisation="mean(r_Q1 - r_universe) * 12 / h",
            non_overlapping="cohorts every h months from January, simple t; 24M and 36M descriptive",
            redundancy="mean cross-sectional Spearman, IC series correlation, pairwise Fama-MacBeth on ranks",
            multiple_testing="Holm 5% = strong; Benjamini-Hochberg q <= 0.10 = promising; secondary cells raw p"),
        families=dict(
            F_P=dict(members=list(PRIMARY), holm_alpha=0.05, bh_q=0.10, missing_p=1.0),
            F_S=dict(members=list(SECONDARY), holm_alpha=0.05, bh_q=0.10, missing_p=1.0, promotable=False),
            F_C=dict(max_tests=8, holm_alpha=0.05, bh_q=0.10, only_after="GO")),
        gates=dict(bh_q=0.10, min_ic=0.02, consistency_horizons=[3, 12], min_subperiods=2,
                   min_q1_excess_pp_year=1.0,
                   exposed_requires_positive_unseen_q1_excess=True,
                   abandoned_if_fails=["g1_sign", "g2_bh"]),
        decision=dict(
            family="F_P", factor_families=["momentum", "growth", "quality", "value", "surprise", "risk"],
            go="at least one promoted factor that stays promoted in every mandatory sensitivity",
            indication=dict(max_p=0.05, min_ic=0.02, min_q1_excess_pp_year=1.0, min_subperiods=2,
                            requires=["unseen_same_sign", "hist_same_sign_for_price_factors"],
                            evaluated_on="base", note="two-sided p for B2"),
            hold="no GO, and indications in >= min_families families or a promoted factor that is not robust",
            min_families=2, stop="everything else", composites_count=False, max_hold_hypotheses=3,
            post_hoc_amendment="no decision: nothing is promoted"),
        cfo_momentum=dict(factors=["A1", "B1"], blends=BLENDS, horizon=6, universe="U_EVAL",
                          role="Fama-MacBeth and blends are descriptive and do not enter the decision"),
        composites=dict(
            ranks="ordinal percentile ranks in U_EVAL, ties by mean, each factor signed",
            F_C={**BLENDS, "K6": {"C1": 0.5, "A1": 0.5}, "K7": {"C1": 0.5, "D1": 0.5},
                 "K8": {"D1": 0.5, "A1": 0.5}, "K9": {"C1": 1 / 3, "D1": 1 / 3, "A1": 1 / 3},
                 "K10": "equal weight of all promoted primaries, only if >= 2"},
            weight_grid=[1.0, 0.7, 0.5, 0.3, 0.0],
            cross_validation=dict(folds=5, purge_months=6, embargo_months=1, select_by="training IC")),
        portfolios=dict(
            only="promoted hypotheses, at most 3, by HAC t of the 6M IC, after GO and user confirmation",
            primary=dict(long_only=True, universe="U_EVAL", names=30, weights="equal", calendar="quarterly",
                         signal_months=[12, 3, 6, 9], band_rank=60, sector_cap=0.30, fee=0.001,
                         engine="backtesting.corrected.simulate"),
            grid=dict(names=[5, 10, 20, 50, "top_quintile"], weights=["linear_rank", "inverse_vol63_cap_2_over_n"],
                      calendar=["quarterly x3 offsets", "semiannual x6", "annual x12"], band=["none"],
                      sector_cap=["none"], fee=[0.0025, 0.005], core_satellite_spy=[0.7, 0.5], max_configs=32),
            isolation=dict(cfo_weights=[1.0, 0.7, 0.5, 0.3, 0.0], specs=["S02", "S06"], dataset="sp500pit-v4",
                           reconciliation="w=0.7 reproduces the audit S02 on v3")),
        costs=dict(base_fee=0.001, sensitivities=[0.0025, 0.005]),
        benchmarks=dict(primary="SPY", others=["QQQ", "EW U_EVAL", "EW U_PIT", "random N from U_EVAL",
                                              "random sector matched", "random beta tercile matched",
                                              "French five factors plus momentum"],
                        random_portfolios=1000),
        overfitting=dict(tests=["White Reality Check", "Hansen SPA", "deflated Sharpe", "CSCV PBO (S=16)",
                                "paired block bootstrap (block 63)", "yearly selection walk-forward from 2016"],
                         bootstrap_trials=5000, mean_block=63, audit_trials=144),
        success_criteria={
            "1": "CAGR excess over SPY >= 1.0pp at 10bp and >= 0.5pp at 25bp",
            "2": "excess over EW U_EVAL >= 1.0pp",
            "3": "max drawdown <= SPY + 5pp, volatility <= 1.2x SPY, beta <= 1.2",
            "4": "positive excess in >= 2 of 3 subperiods and >= 50% of calendar years",
            "5": "excess > 0 without the 5 largest contributors",
            "6": "percentile >= 90 against random portfolios",
            "7": "mean of calendar offsets >= 0.5pp",
            "8": ">= 70% of grid variants with excess > 0",
            "9": "factor or composite promoted (BH q <= 0.10)",
            "10": "paired bootstrap one-sided p of excess over EW <= 0.20",
            "11": "price hypotheses: excess over EW in HIST >= 0",
            "abandon_if_fails": ["1", "2", "6"]},
        sensitivities=sensitivities([list(e) for e in f17_events], verified, rights),
        f17_events_expected=9,
        budgets=dict(factor_cell=130, portfolio_config=120),
        primary_tests=len(PRIMARY), secondary_tests=len(SECONDARY),
        seed=0,
        data_paths=DATA_PATHS,
        panel_feature_sets=dict(panel="fd-v1", panel_hist="fdhist-v1"),
        amendments="code or data hashes only; after results they are post hoc and promote nothing")


# ---------------------------------------------------------------- freeze and guard

class NotFrozen(SystemExit):
    """The evaluation refuses to run."""


Frozen = collections.namedtuple("Frozen", "protocol sha commit post_hoc code data")


def git(root, *args):
    try:
        done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    except OSError as error:
        raise NotFrozen("git unavailable: " + str(error))
    return done.returncode, done.stdout.rstrip("\n")


def head(root):
    code, out = git(root, "rev-parse", "HEAD")
    if code:
        raise NotFrozen("Not a git repository with a commit")
    return out


def require_clean(root):
    code, out = git(root, "status", "--porcelain", "--untracked-files=all")
    if code:
        raise NotFrozen("git status failed")
    dirty = [line[3:] for line in out.splitlines() if not line[3:].startswith(OUTPUT_PREFIXES)]
    if dirty:
        raise NotFrozen("Refusing to run on a dirty tree: " + ", ".join(dirty[:5]))


def file_hashes(root, paths):
    missing = [p for p in paths if not (Path(root) / p).is_file()]
    if missing:
        raise NotFrozen("Missing files: " + ", ".join(missing))
    return {p: digest(Path(root) / p) for p in paths}


def data_hashes(data_root, paths):
    out = {}
    for name, relative in paths.items():
        manifest = Path(data_root) / relative / "manifest.json"
        if not manifest.is_file():
            raise NotFrozen(f"Missing dataset manifest for {name}: {manifest}")
        out[name] = digest(manifest)
    return out


def f17_events(root, expected):
    path = Path(root) / SPINOFFS
    with path.open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["f17_event"] == "yes"]
    if len(rows) != expected:
        raise ValueError(f"Expected {expected} F17 events, found {len(rows)}")
    return [[r["label"], r["ex_date"], float(r["yahoo_return_pct"]) / 100] for r in rows]


def verified_settlements(root):
    """Labels whose every evidence row is confirmed or applied as an override."""
    ok = {}
    with (Path(root) / EVIDENCE).open(newline="") as f:
        for r in csv.DictReader(f):
            good = r["verdict"] == "confirmed" or r["action"] == "override"
            ok[r["label"]] = ok.get(r["label"], True) and good
    return sorted(k for k, v in ok.items() if v)


def contingent_rights(root):
    out = {}
    for path in RIGHTS:
        with (Path(root) / path).open(newline="") as f:
            for r in csv.DictReader(f):
                right = float(r["contingent_nominal_usd"] or 0)
                if right > 0:
                    value = dict(cash_usd=float(r["value_per_share_usd"]), contingent_usd=right)
                    if out.setdefault(r["label"], value) != value:
                        raise ValueError("Conflicting contingent rights: " + r["label"])
    if not out:
        raise ValueError("No contingent right found")
    return out


def build_protocol(root, data_root, u_eval_path=None, code_files=CODE_FILES, inputs=INPUTS):
    root = Path(root)
    u_eval = root / (u_eval_path or U_EVAL)
    if not u_eval.is_file():
        raise NotFrozen(f"Missing U_EVAL coverage decision: {u_eval}")
    required = json.loads(u_eval.read_text())["required_factors"]
    if not required or not set(required) <= set(PRIMARY):
        raise ValueError("required_factors must be a non-empty subset of the primary ids")
    protocol = design(required, f17_events(root, design()["f17_events_expected"]), verified_settlements(root),
                      contingent_rights(root))
    if len(protocol["cells"]) > protocol["budgets"]["factor_cell"]:
        raise ValueError("Declared cells exceed the budget")
    protocol["code"] = file_hashes(root, code_files)
    protocol["inputs"] = file_hashes(root, inputs)
    protocol["data"] = data_hashes(data_root, protocol["data_paths"])
    protocol["code_commit"] = head(root)
    protocol["frozen_on"] = dt.date.today().isoformat()
    return protocol


def freeze(root=".", data_root="data", u_eval_path=None, code_files=CODE_FILES, inputs=INPUTS):
    root = Path(root)
    if (root / PROTOCOL).exists() or (root / SHA).exists():
        raise NotFrozen("The protocol is already frozen; changes are amendments")
    if any(e["kind"] == "factor_run" for e in fd_registry.load(root)):
        raise NotFrozen("Evaluation runs are already registered; cannot freeze")
    require_clean(root)
    protocol = build_protocol(root, data_root, u_eval_path, code_files, inputs)
    (root / FROZEN).mkdir(parents=True, exist_ok=True)
    with (root / PROTOCOL).open("x") as f:
        f.write(json.dumps(protocol, indent=2, allow_nan=False) + "\n")
    sha = digest(root / PROTOCOL)
    with (root / SHA).open("x") as f:
        f.write(f"{sha}  {PROTOCOL.name}\n")
    fd_registry.append(root, [dict(kind="protocol_freeze", family=None, config=dict(protocol_sha=sha),
                                   protocol_sha=sha, state="done", result_file=str(PROTOCOL), result_sha=sha,
                                   commit=protocol["code_commit"])])
    return sha


def committed(root, relative):
    if git(root, "ls-files", "--error-unmatch", "--", str(relative))[0]:
        raise NotFrozen(f"Not committed: {relative}")
    if git(root, "diff", "--quiet", "HEAD", "--", str(relative))[0]:
        raise NotFrozen(f"Modified since commit: {relative}")


def is_ancestor(root, older, newer):
    return git(root, "merge-base", "--is-ancestor", older, newer)[0] == 0


def require_frozen(root=".", data_root="data"):
    """The guard of every evaluation on real data; raises NotFrozen with the reason."""
    root = Path(root)
    if not (root / PROTOCOL).is_file() or not (root / SHA).is_file():
        raise NotFrozen("No frozen protocol: refusing to run")
    committed(root, PROTOCOL)
    committed(root, SHA)
    sha = digest(root / PROTOCOL)
    if (root / SHA).read_text().split()[:1] != [sha]:
        raise NotFrozen("Protocol does not match protocol-fd-v1.sha256")
    log = git(root, "log", "--format=%H", "--", str(PROTOCOL))[1].split()
    if len(log) != 1:
        raise NotFrozen("The frozen protocol must have exactly one commit (never edited)")
    protocol = json.loads((root / PROTOCOL).read_text())
    commit = head(root)
    if not is_ancestor(root, log[0], commit) or not is_ancestor(root, protocol["code_commit"], commit):
        raise NotFrozen("The freeze commit is not an ancestor of HEAD")
    require_clean(root)

    code, data, inputs = dict(protocol["code"]), dict(protocol["data"]), dict(protocol["inputs"])
    # A run in any state may have shown results.
    first = next((e for e in fd_registry.load(root) if e["kind"] == "factor_run"), None)
    post_hoc = False
    for path in sorted((root / AMENDMENTS).glob("*.json")):
        relative = path.relative_to(root)
        committed(root, relative)
        amendment = json.loads(path.read_text())
        if set(amendment) - {"reason", "code", "data", "inputs"} or not amendment.get("reason"):
            raise NotFrozen("An amendment holds a reason and replacement hashes only: " + path.name)
        code.update(amendment.get("code", {}))
        data.update(amendment.get("data", {}))
        inputs.update(amendment.get("inputs", {}))
        if first:
            added = git(root, "log", "-1", "--format=%H", "--", str(relative))[1]
            post_hoc = post_hoc or not is_ancestor(root, added, first["commit"])
    for label, expected, actual in (("code", code, file_hashes(root, list(code))),
                                    ("input", inputs, file_hashes(root, list(inputs))),
                                    ("data", data, data_hashes(data_root, protocol["data_paths"]))):
        changed = sorted(k for k in expected if expected[k] != actual.get(k))
        if changed or set(expected) != set(actual):
            raise NotFrozen(f"Frozen {label} hashes differ: " + ", ".join(changed))
    return Frozen(protocol, sha, commit, post_hoc, code, data)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--freeze", action="store_true")
    group.add_argument("--check", action="store_true")
    p.add_argument("--data-root", type=Path, default=Path("data"))
    p.add_argument("--u-eval", type=Path)
    a = p.parse_args()
    if a.freeze:
        print("frozen", freeze(".", a.data_root, a.u_eval))
    else:
        frozen = require_frozen(".", a.data_root)
        print("ok", frozen.sha, "(post hoc amendment)" if frozen.post_hoc else "")


if __name__ == "__main__":
    main()
