"""Phase 11: verdicts, the frozen score rubric and the final report, built from committed aggregates.

No backtest is run and nothing is tuned. Verdicts and scores follow protocol-v3.json; the choices the
protocol leaves open (which findings count against the original design, which universe feeds the
scores, the economic rationale and the keep/improve/abandon rule) were made in Phase 11, after every
result was known, and the report says so.

    python -m validation.final_report            # summary.json, prospective-v1.json (once), REPORT.md
    python -m validation.final_report --check    # fail if the committed files differ
    python -m validation.final_report --rolling  # worst rolling 12 months, needs data/runs/corrected-v3
"""
import argparse
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/independent-audit"
TEMPLATE = ROOT / "validation/report_template.md"
REPORT = ROOT / "research/independent-audit/REPORT.md"
SUMMARY = RESULTS / "summary.json"
PROSPECTIVE = RESULTS / "frozen/prospective-v1.json"
ROLLING = RESULTS / "corrected/rolling_12m.json"

STRATEGIES = [f"S{i:02d}" for i in range(1, 12)]
CONTROLS = ["EW-Q", "EW-S", "SPY", "QQQ"]
SCORE_UNIVERSE = "U_PIT"
ROLLING_UNIVERSES = ("U34", "U_PIT", "U_UNSEEN")
ROLLING_SESSIONS = 252

AGGREGATES = {
    "legacy": "legacy/core34-v2.json",
    "s09": "legacy/s09.json",
    "ladder": "attribution/ladder-v3-d3.json",
    "corrected": "corrected/results.json",
    "latest": "corrected/latest-2026-12-09.json",
    "n_sensitivity": "corrected/n_sensitivity.json",
    "rolling": "corrected/rolling_12m.json",
    "summary": "robustness/summary.json",
    "bootstrap": "robustness/bootstrap.json",
    "exclusion": "robustness/exclusion.json",
    "multiplicity": "inference/multiplicity.json",
    "search": "inference/search_space.json",
    "walk": "inference/walk_forward.json",
    "ranking": "inference/ranking.json",
    "regressions": "inference/regressions.json",
    "deflated": "inference/deflated_sharpe.json",
    "parity_po": "inference/parity_po.json",
    "coverage": "coverage/dataset-v3/pit_coverage_summary.json",
    "master": "coverage/dataset-v3/security_master_summary.json",
    "restatements": "coverage/restatements.json",
    "survivorship": "coverage/survivorship.json",
}

# Findings that are flaws of the original research design (not of this repository's tooling).
DESIGN_FINDINGS = {"F01": "P0", "F02": "P0", "F03": "P1", "F04": "P1", "F05": "P1", "F06": "P1", "F22": "P1",
                   "F18": "P2", "F19": "P2", "F20": "P2", "F21": "P2", "F27": "P2"}
NOT_APPLICABLE = {"S09": {"F05"}}
PENALTY = {"P0": 25, "P1": 10, "P2": 3}

# Economic rationale, 0-100: the auditor's judgement, not evidence and not computed.
RATIONALE = {
    "S01": (40, "crescimento do CFO: sinal de crescimento, suporte económico fraco a moderado"),
    "S02": (55, "crescimento do CFO combinado com momentum de 12 meses, que tem literatura ampla"),
    "S03": (40, "o mesmo sinal da S01, com mais rotação"),
    "S04": (45, "mistura de sinais correlacionados; a diversificação não acrescenta um mecanismo"),
    "S05": (45, "votação entre rankings correlacionados, sem mecanismo próprio"),
    "S06": (55, "o mesmo sinal da S02, sem limite setorial"),
    "S07": (70, "rentabilidade: mecanismo económico bem estabelecido"),
    "S08": (60, "qualidade dos lucros (accruals): mecanismo documentado"),
    "S09": (70, "qualidade e valor em conjunto: mecanismo económico bem estabelecido"),
    "S10": (50, "média de fatores heterogéneos, sem justificação para os pesos iguais"),
    "S11": (40, "o mesmo sinal da S01 repartido por calendários: reduz o acaso da data, não cria sinal"),
}

NAMES = {
    "S01": "CFOGrowth, 5 nomes, semestral", "S02": "CFOBlend, 5 nomes, semestral",
    "S03": "CFOGrowth, 5 nomes, trimestral", "S04": "E3: quatro carteiras (S01, S06, S07, S10)",
    "S05": "E2: consenso, 5 nomes, trimestral", "S06": "CFOBlend, 5 nomes, trimestral",
    "S07": "Rentabilidade, 5 nomes, trimestral", "S08": "CashQuality, 5 nomes, trimestral",
    "S09": "QARP4, 10 nomes, trimestral", "S10": "EqualFactors, 5 nomes, trimestral",
    "S11": "E4: seis calendários da S01", "EW-Q": "Pesos iguais, trimestral",
    "EW-S": "Pesos iguais, semestral", "EW-E4": "Pesos iguais, seis calendários",
    "S09-EW": "Pesos iguais da S09", "SPY": "SPY", "QQQ": "QQQ",
}
LEGACY_PT = {"reproduced": "reproduzida", "partially_reproduced": "reproduzida parcialmente",
             "not_reproduced": "não reproduzida"}
CORRECTED_PT = {"refuted": "refutada na versão corrigida", "inconclusive": "inconclusiva",
                "supported": "suportada", "inconclusive_for_data": "inconclusiva por dados"}
ACTION_PT = {"keep": "manter (só observação)", "improve": "melhorar", "abandon": "abandonar"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load():
    data = {k: read(RESULTS / v) for k, v in AGGREGATES.items()}
    data["protocol"] = read(RESULTS / "frozen/protocol-v3.json")
    return data


# ---------------------------------------------------------------- rolling 12 months

def worst_rolling_excess(nav, benchmark, sessions=ROLLING_SESSIONS):
    """Lowest difference, in points, of the returns over `sessions` sessions of two NAV series."""
    if [d for d, _ in nav] != [d for d, _ in benchmark] or len(nav) <= sessions:
        raise ValueError("Unaligned or short series")
    worst, at = None, None
    for i in range(sessions, len(nav)):
        own = nav[i][1] / nav[i - sessions][1] - 1
        other = benchmark[i][1] / benchmark[i - sessions][1] - 1
        value = 100 * (own - other)
        if worst is None or value < worst:
            worst, at = value, nav[i][0]
    return worst, at


def rolling(run_dir=ROOT / "data/runs/corrected-v3"):
    committed = read(RESULTS / "corrected/results.json")
    if sha(run_dir / "run.json") != committed["run_sha256"]:
        raise SystemExit("Local run.json differs from the committed corrected run")
    manifest = read(run_dir / "run.json")["artifacts"]
    used = {}

    def series(name):
        key = f"{name}/nav.json.gz"
        if sha(run_dir / key) != manifest[key]:
            raise SystemExit(f"Checksum differs: {key}")
        used[key] = manifest[key]
        with gzip.open(run_dir / key, "rt", encoding="utf-8") as f:
            return [(r["date"], r["nav"]) for r in json.load(f)]

    out = {}
    spy = series("corrected__U_PIT__SPY__R")  # the benchmark does not depend on the universe
    for universe in ROLLING_UNIVERSES:
        out[universe] = {}
        for key in STRATEGIES:
            worst, at = worst_rolling_excess(series(f"corrected__{universe}__{key}__R"), spy)
            out[universe][key] = {"worst_excess_pp": round(worst, 6), "ending": at}
    return dict(run_id=committed["run_id"], run_sha256=committed["run_sha256"], window="R",
                sessions=ROLLING_SESSIONS, benchmark="SPY", artifacts=used, universes=out)


# ---------------------------------------------------------------- verdicts and scores

def corrected_status(coverage, refutation, holm, percentile, positive_subperiods, unseen_excess):
    """Protocol v3 rule on U_PIT over R. `refutation` is the block of robustness/summary.json."""
    if coverage < 0.75:
        return "inconclusive_for_data"
    upper = refutation["upper_cagr_difference_below_half"]
    point = refutation["point_not_positive_and_percentile_below_075"]
    if (upper["21"] and upper["63"]) or point:
        return "refuted"
    if holm and percentile >= 0.95 and positive_subperiods >= 2 and unseen_excess > 0:
        return "supported"
    return "inconclusive"


def final_verdict(legacy, corrected):
    if corrected in ("refuted", "inconclusive_for_data"):
        return CORRECTED_PT[corrected]
    qualifier = "inconclusiva na versão corrigida" if corrected == "inconclusive" else "suportada na versão corrigida"
    return f"{LEGACY_PT[legacy]}; {qualifier}"


def recommendation(corrected, relevant, percentile, unseen_excess):
    """Defined in Phase 11, after the results: not part of the frozen protocol."""
    if corrected in ("refuted", "inconclusive_for_data") or not relevant:
        return "abandon"
    if percentile >= 0.95 and unseen_excess > 0:
        return "keep"
    return "improve"


def methodological_quality(strategy):
    counted = [f for f in sorted(DESIGN_FINDINGS) if f not in NOT_APPLICABLE.get(strategy, set())]
    raw = 100 - sum(PENALTY[DESIGN_FINDINGS[f]] for f in counted)
    return dict(score=max(0, raw), raw=raw, findings=counted)


def robustness_score(share, percentile, positive_subperiods, positive_without_top5):
    return 40 * share + 30 * percentile + 15 * positive_subperiods / 3 + 15 * positive_without_top5


def reproducibility_score(legacy, coverage):
    status = {"reproduced": 100, "partially_reproduced": 70, "not_reproduced": 30, "inconclusive_for_data": 10}
    return 0.7 * status[legacy] + 0.3 * 100 * coverage


def risk_score(max_drawdown_pct, mean_max_weight_pct, worst_rolling_pp):
    return (100 - 40 * min(1, abs(max_drawdown_pct) / 60) - 30 * min(1, mean_max_weight_pct / 40)
            - 30 * min(1, abs(worst_rolling_pp) / 30))


def potential_score(corrected, rationale, robustness):
    status = {"supported": 100, "inconclusive": 50, "refuted": 10, "inconclusive_for_data": 50}
    return 0.4 * status[corrected] + 0.3 * rationale + 0.3 * robustness


def cagr(data, universe, key, window="R"):
    return data["corrected"]["universes"][universe][key][window]["metrics"]["cagr_pct"]


def robustness_inputs(data, universe, key):
    block = data["summary"]["results"][f"corrected/{universe}"][key]["R"]
    control = data["corrected"]["matched_control"][key]
    positive = sum(cagr(data, universe, key, w) > cagr(data, universe, control, w)
                   for w in ("2013-2016", "2017-2020", "2021-2025"))
    without = block["excess_ew_pp_without_top5"]
    return dict(share_scenarios_positive=block["share_scenarios_excess_ew_positive"], scenarios=block["scenarios"],
                random_cagr_percentile=block["random_cagr_percentile"], positive_subperiods=positive,
                positive_without_top5=int(without["original"] > 0 and without["reranked"] > 0))


def robustness_of(inputs):
    return robustness_score(inputs["share_scenarios_positive"], inputs["random_cagr_percentile"],
                            inputs["positive_subperiods"], inputs["positive_without_top5"])


def evaluate(data):
    coverage = data["coverage"]["replication_window_R"]["covered_share"]
    out = {}
    for key in STRATEGIES:
        legacy = data["s09"]["strategy"] if key == "S09" else data["legacy"]["strategies"][key]
        block = data["summary"]["results"][f"corrected/{SCORE_UNIVERSE}"][key]["R"]
        multi = data["multiplicity"]["families"]["corrected/U_PIT"]["strategies"][key]
        control = data["corrected"]["matched_control"][key]
        inputs = robustness_inputs(data, SCORE_UNIVERSE, key)
        unseen = cagr(data, "U_UNSEEN", key) - cagr(data, "U_UNSEEN", control)
        status = corrected_status(coverage, block["refutation_inputs"], multi["holm_below_0_05_both_blocks"],
                                  inputs["random_cagr_percentile"], inputs["positive_subperiods"], unseen)
        metrics = data["corrected"]["universes"][SCORE_UNIVERSE][key]["R"]["metrics"]
        worst = data["rolling"]["universes"][SCORE_UNIVERSE][key]["worst_excess_pp"]
        quality = methodological_quality(key)
        robustness = robustness_of(inputs)
        scores = dict(
            methodological_quality=quality["score"], robustness=robustness,
            reproducibility=reproducibility_score(legacy["status"], coverage),
            risk=risk_score(metrics["max_drawdown_pct"], metrics["mean_max_weight_pct"], worst),
            research_potential=potential_score(status, RATIONALE[key][0], robustness))
        out[key] = dict(
            name=NAMES[key], legacy_status=legacy["status"], corrected_status=status,
            final_verdict=final_verdict(legacy["status"], status),
            recommendation=recommendation(status, block["economically_relevant"],
                                          inputs["random_cagr_percentile"], unseen),
            excess_ew_pp=dict(U_PIT=block["excess_ew_pp"], U_PIT_at_025_fee=block["excess_ew_pp_at_025_fee"],
                              U_UNSEEN=unseen),
            economically_relevant=block["economically_relevant"],
            scores={k: round(v, 1) for k, v in scores.items()},
            score_inputs=dict(
                design_findings=quality["findings"], methodological_raw=quality["raw"], robustness=inputs,
                coverage_share=coverage, max_drawdown_pct=metrics["max_drawdown_pct"],
                mean_max_weight_pct=metrics["mean_max_weight_pct"], worst_rolling_12m_excess_spy_pp=worst,
                economic_rationale=RATIONALE[key][0], economic_rationale_reason=RATIONALE[key][1]),
            robustness_sensitivity={u: round(robustness_of(robustness_inputs(data, u, key)), 1)
                                    for u in ("U34", "U_UNSEEN")})
    return out


def traceability(data):
    rows = []
    for key, name in AGGREGATES.items():
        d = data[key]
        rows.append(dict(file=f"results/independent-audit/{name}", sha256=sha(RESULTS / name),
                         run_id=d.get("run_id"), run_sha256=d.get("run_sha256")))
    return rows


def build_summary(data):
    return dict(
        status="audit_final_summary", protocol_sha256=sha(RESULTS / "frozen/protocol-v3.json"), end="2026-12-09",
        score_universe=SCORE_UNIVERSE,
        note="Scores are the frozen rubric applied by code. They are not probabilities of success. "
             "Nothing here validates a strategy or is investment advice.",
        strategies=evaluate(data), sources=traceability(data))


def prospective(data):
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                            check=True).stdout.strip()
    files = ("factors/engine.py", "factors/panel.py", "strategies/ranking.py", "strategies/qarp.py",
             "backtesting/engine.py", "backtesting/corrected.py", "validation/pit_data.py",
             "validation/pit_build.py")
    return dict(
        status="frozen_for_possible_prospective_observation",
        frozen_on=dt.date.today().isoformat(), code_commit=commit,
        protocol={"file": "results/independent-audit/frozen/protocol-v3.json",
                  "sha256": sha(RESULTS / "frozen/protocol-v3.json")},
        code_files={f: sha(ROOT / f) for f in files},
        data_seen_until="2026-12-09",
        first_prospective_signal="last session of 2026, executed on the first session of January 2027",
        strategies=data["protocol"]["strategies"], controls=data["protocol"]["controls"],
        rules="corrected_rules of protocol v3, universe U_PIT, fee 0.001; no rule or parameter may change",
        evaluation="verdict rules of protocol v3 applied only to sessions after the first prospective signal; "
                   "not before 3 years of observations; all eleven strategies are recorded, none is dropped",
        scope="Record only. It authorises no deployment, integration, paper trading or order.")


# ---------------------------------------------------------------- report

def num(value, digits=2, signed=False):
    if value is None:
        return "n/d"
    text = f"{value:+.{digits}f}" if signed else f"{value:.{digits}f}"
    if float(text) == 0:
        text = text.lstrip("+-")
    return text.replace(".", ",")


def money(value):
    return f"{value:,.0f}".replace(",", " ")


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def metrics_of(data, universe, key, window="R"):
    return data["corrected"]["universes"][universe][key][window]["metrics"]


def legacy_table(data):
    rows = []
    for key in STRATEGIES + ["EqualWeight", "SPY", "QQQ"]:
        s = data["s09"]["strategy"] if key == "S09" else data["legacy"]["strategies"][key]
        a, b = s["original"], s["reproduced"]
        rows.append([key, f"{num(a['cagr_pct'])} / {num(b['cagr_pct'])}",
                     f"{num(a['max_drawdown_pct'])} / {num(b['max_drawdown_pct'])}",
                     f"{num(a['sharpe'])} / {num(b['sharpe'])}",
                     f"{money(a['final_nav_usd'])} / {money(b['final_nav_usd'])}", LEGACY_PT[s["status"]]])
    return table(["Estratégia", "CAGR %", "Queda máxima %", "Sharpe", "Capital final USD", "Estado"], rows)


def pit_table(data, window):
    rows = []
    for key in STRATEGIES + ["EW-Q", "EW-S", "EW-E4", "S09-EW", "SPY", "QQQ"]:
        m = metrics_of(data, "U_PIT", key, window)
        rows.append([key, num(m["cagr_pct"]), num(m["total_return_pct"], 0), num(m["max_drawdown_pct"], 1),
                     num(m["sharpe"]), num(m["sortino"]), num(m["calmar"]), num(m["one_way_turnover"]),
                     money(m["total_fees"]), money(m["final_nav"]), num(m["mean_positions"], 0),
                     num(m["mean_max_weight_pct"], 1)])
    return table(["Estratégia", "CAGR %", "Total %", "Queda máx. %", "Sharpe", "Sortino", "Calmar",
                  "Rotação/ano", "Custos USD", "Capital final USD", "Nomes", "Peso máx. médio %"], rows)


def recent_table(data):
    rows = []
    for key in STRATEGIES + ["EW-Q", "SPY", "QQQ"]:
        legacy = (data["s09"]["window_results"]["QARP4/N10/3M"] if key == "S09"
                  else data["legacy"]["window_results"]["EqualWeight" if key == "EW-Q" else key])
        rows.append([key, num(legacy["Y26N"]["total_return_pct"], 1)] +
                    [num(metrics_of(data, "U_PIT", key, w)["total_return_pct"], 1) for w in ("Y26N", "Y26R", "Y26C")])
    return table(["Estratégia", "Original reproduzido, jan-nov %", "U_PIT jan-nov %", "U_PIT 2026 reiniciado %",
                  "U_PIT 2026 contínuo %"], rows)


def universe_table(data, window):
    rows = []
    for key in STRATEGIES + ["EW-Q", "SPY", "QQQ"]:
        cells = [key]
        for universe in ("U34", "U150", "U_PIT", "U_UNSEEN", "U_SEEN"):
            m = metrics_of(data, universe, key, window)
            cells.append(f"{num(m['cagr_pct'], 1)} / {num(m['max_drawdown_pct'], 0)}")
        rows.append(cells)
    return table(["Estratégia", "U34", "U150", "U_PIT", "U_UNSEEN", "U_SEEN"], rows)


def subperiod_table(data):
    rows = []
    for key in STRATEGIES + ["EW-Q", "SPY", "QQQ"]:
        rows.append([key] + [num(cagr(data, "U_PIT", key, w), 1)
                             for w in ("2013-2016", "2017-2020", "2021-2025")])
    return table(["Estratégia", "2013-2016", "2017-2020", "2021-2025"], rows)


def interval(data, universe, key, benchmark):
    value = data["bootstrap"]["results"][f"corrected/{universe}"][key]["base"][benchmark]["R"]["63"]
    observed, low, high = value["cagr_difference_pp"]
    return f"{num(observed, 1, True)} [{num(low, 1)}; {num(high, 1)}]"


def benchmark_table(data):
    rows = [[key] + [interval(data, "U_PIT", key, b) for b in ("SPY", "QQQ", "EW")] for key in STRATEGIES]
    return table(["Estratégia", "contra SPY", "contra QQQ", "contra pesos iguais"], rows)


def sector_table(data):
    groups = ("Cnsmr", "HiTec", "Hlth", "Manuf", "Other")
    rows = []
    for key in STRATEGIES + ["EW-Q"]:
        weights = metrics_of(data, "U_PIT", key)["ff5_mean_weight_pct"]
        rows.append([key] + [num(weights.get(g, 0), 0) for g in groups])
    return table(["Estratégia", "Consumo", "Tecnologia", "Saúde", "Indústria", "Outros"], rows)


def attribution_table(data):
    """Cumulative ladder of dataset v3: how much of legacy to corrected each category takes, CAGR points."""
    rows = []
    for key in STRATEGIES:
        r = data["ladder"]["strategies"][key]["R"]
        c = r["categories"]["cumulative"]
        part = {k: v["cagr_pct"] for k, v in c.items()}
        rows.append([key, num(r["legacy"]["cagr_pct"]), num(r["corrected"]["cagr_pct"]),
                     num(r["total"]["cagr_pct"], 2, True), num(part["company_selection"], 2, True),
                     num(part["sector_formula_inputs"], 2, True), num(part["data_coverage"], 2, True),
                     num(part["availability_timing"], 2, True),
                     num(part["rebalancing_eligibility"] + part["costs"] + part["corporate_actions_delisting"],
                         2, True)])
    return table(["Estratégia", "CAGR original %", "CAGR corrigido %", "Diferença pp", "Escolha das empresas",
                  "Setor e CFO", "Dados e identidade", "Momento da informação", "Resto"], rows)


def statistics_table(data):
    rows = []
    for key in STRATEGIES:
        multi = data["multiplicity"]["families"]["corrected/U_PIT"]["strategies"][key]
        alpha = data["regressions"]["results"]["corrected/U_PIT"][key]["R"]
        dsr = data["deflated"]["results"]["corrected/U_PIT"]["strategies"][key]["active_vs_ew"]["trials"]["144"]
        pct = data["summary"]["results"]["corrected/U_PIT"][key]["R"]["random_cagr_percentile"]
        rows.append([key, num(multi["block_21"]["p_raw"], 2), num(multi["block_21"]["p_holm"], 2), num(pct, 2),
                     num(dsr["dsr"], 2),
                     f"{num(alpha['alpha_annualised_pct'], 1, True)} ({num(alpha['alpha_t'], 1)})"])
    return table(["Estratégia", "p bruto", "p Holm", "Percentil aleatório", "DSR (excesso)",
                  "Alfa FF5+Mom %/ano (t)"], rows)


def latest_table(data):
    rows = []
    for key in STRATEGIES:
        composition = data["latest"]["fresh"]["U_PIT"][key]["composition"]
        rows.append([key, ", ".join(f"{t} {num(100 * w, 0)}%" for t, w in composition.items())])
    return table(["Estratégia", "Composição hipotética no fecho de 2026-12-09 (U_PIT)"], rows)


def verdict_table(summary):
    rows = [[k, s["name"], LEGACY_PT[s["legacy_status"]], CORRECTED_PT[s["corrected_status"]],
             s["final_verdict"], ACTION_PT[s["recommendation"]]] for k, s in summary["strategies"].items()]
    return table(["ID", "Regra", "Réplica do original", "Teste corrigido", "Veredito", "Decisão"], rows)


def score_table(summary):
    rows = []
    for key, s in summary["strategies"].items():
        v = s["scores"]
        rows.append([key, num(v["methodological_quality"], 0), num(v["robustness"], 0),
                     num(v["reproducibility"], 0), num(v["risk"], 0), num(v["research_potential"], 0)])
    return table(["Estratégia", "Qualidade metodológica", "Robustez", "Reprodutibilidade", "Risco (maior = melhor)",
                  "Potencial de investigação"], rows)


def score_input_table(summary):
    rows = []
    for key, s in summary["strategies"].items():
        i, r = s["score_inputs"], s["score_inputs"]["robustness"]
        rows.append([key, f"{i['methodological_raw']}",
                     f"{num(100 * r['share_scenarios_positive'], 0)}% de {r['scenarios']}",
                     num(r["random_cagr_percentile"], 2), f"{r['positive_subperiods']}/3",
                     "sim" if r["positive_without_top5"] else "não", num(i["max_drawdown_pct"], 1),
                     num(i["mean_max_weight_pct"], 1), num(i["worst_rolling_12m_excess_spy_pp"], 1),
                     f"{i['economic_rationale']}"])
    return table(["Estratégia", "Metodologia antes do limite 0", "Cenários acima de pesos iguais",
                  "Percentil aleatório", "Subperíodos positivos", "Positivo sem os 5 maiores",
                  "Queda máx. %", "Peso máx. médio %", "Pior 12 meses vs SPY pp", "Racional (juízo)"], rows)


def rationale_table():
    return table(["Estratégia", "Racional 0-100", "Justificação"],
                 [[k, v, why] for k, (v, why) in RATIONALE.items()])


def sensitivity_table(summary):
    rows = [[k, num(s["scores"]["robustness"], 0), num(s["robustness_sensitivity"]["U34"], 0),
             num(s["robustness_sensitivity"]["U_UNSEEN"], 0)] for k, s in summary["strategies"].items()]
    return table(["Estratégia", "Robustez em U_PIT (usada)", "em U34 corrigido", "em U_UNSEEN"], rows)


def strategy_sections(data, summary):
    """Evidence for and against each strategy, from the aggregates only."""
    parts = []
    for key, s in summary["strategies"].items():
        legacy = data["s09"]["strategy"] if key == "S09" else data["legacy"]["strategies"][key]
        m = metrics_of(data, "U_PIT", key)
        control = data["corrected"]["matched_control"][key]
        ew, spy, qqq = (metrics_of(data, "U_PIT", k) for k in (control, "SPY", "QQQ"))
        r = s["score_inputs"]["robustness"]
        excess, unseen = s["excess_ew_pp"]["U_PIT"], s["excess_ew_pp"]["U_UNSEEN"]
        alpha = data["regressions"]["results"]["corrected/U_PIT"][key]["R"]
        pro, con = [], []

        def sort(good, text):
            (pro if good else con).append(text)

        low, high = data["bootstrap"]["results"]["corrected/U_PIT"][key]["base"]["EW"]["R"]["63"][
            "cagr_difference_pp"][1:]
        crosses = " (inclui zero)" if low < 0 < high else ""

        sort(legacy["status"] == "reproduced",
             f"Réplica do original: {LEGACY_PT[legacy['status']]} (CAGR {num(legacy['reproduced']['cagr_pct'])}% "
             f"contra {num(legacy['original']['cagr_pct'])}% reportado).")
        sort(excess > 0, f"U_PIT 2013-2025: {num(excess, 1, True)} pp/ano contra os pesos iguais ({control}); "
                         f"intervalo de 95% {interval(data, 'U_PIT', key, 'EW')}{crosses}.")
        sort(s["economically_relevant"],
             f"Com custo de 0,25%: {num(s['excess_ew_pp']['U_PIT_at_025_fee'], 1, True)} pp "
             f"(limiar de relevância económica: 2 pp).")
        sort(unseen > 0, f"Nomes nunca usados em testes fundamentais (U_UNSEEN): {num(unseen, 1, True)} pp.")
        sort(r["random_cagr_percentile"] >= 0.95,
             f"Percentil {num(r['random_cagr_percentile'], 2)} contra 1000 carteiras aleatórias comparáveis "
             f"(a regra de suporte exige 0,95).")
        sort(r["positive_subperiods"] >= 2, f"Subperíodos acima dos pesos iguais: {r['positive_subperiods']} de 3.")
        sort(r["positive_without_top5"],
             "Sem os cinco maiores contribuidores o excesso "
             + ("continua positivo." if r["positive_without_top5"] else "deixa de ser positivo."))
        sort(m["cagr_pct"] > spy["cagr_pct"], f"CAGR {num(m['cagr_pct'])}% contra SPY {num(spy['cagr_pct'])}%.")
        sort(m["cagr_pct"] > qqq["cagr_pct"], f"CAGR {num(m['cagr_pct'])}% contra QQQ {num(qqq['cagr_pct'])}%.")
        sort(m["sharpe"] > ew["sharpe"], f"Sharpe {num(m['sharpe'])} contra {num(ew['sharpe'])} dos pesos iguais.")
        sort(m["max_drawdown_pct"] > spy["max_drawdown_pct"],
             f"Queda máxima {num(m['max_drawdown_pct'], 1)}% contra {num(spy['max_drawdown_pct'], 1)}% do SPY.")
        sort(alpha["alpha_annualised_pct"] > 0 and alpha["alpha_t"] > 2,
             f"Alfa FF5+momentum {num(alpha['alpha_annualised_pct'], 1, True)}%/ano, t {num(alpha['alpha_t'], 1)}"
             + (" (não significativo)." if abs(alpha["alpha_t"]) <= 2 else "."))
        lines = [f"### {key}: {s['name']}", "",
                 f"**Veredito: {s['final_verdict']}. Decisão: {ACTION_PT[s['recommendation']]}.**", "",
                 "A favor:", ""]
        lines += [f"- {t}" for t in pro] or ["- Nada, nos critérios acima."]
        lines += ["", "Contra:", ""]
        lines += [f"- {t}" for t in con] or ["- Nada, nos critérios acima."]
        lines += ["", f"Leitura: {NOTES[key]}"]
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


NOTES = {
    "S01": "O valor de destaque do original é reproduzível, mas desaparece quando o universo deixa de ser o dos "
           "sobreviventes. Não se conclui que o sinal não tem efeito: o intervalo é largo.",
    "S02": "É a única que fica à frente nos nomes não usados e que se distingue das carteiras aleatórias. Não passa o "
           "teste para múltiplas tentativas, o excesso quase desaparece sem os cinco maiores contribuidores, depende "
           "do calendário janeiro/julho e o ano de 2026 depende de uma única ação (MRNA). Só vale a pena como "
           "hipótese a observar com dados futuros, não como estratégia.",
    "S03": "A mesma regra da S01 com calendário trimestral; no universo completo fica abaixo dos pesos iguais.",
    "S04": "A mistura reduz a dispersão mas não acrescenta excesso: no universo completo é praticamente igual aos "
           "pesos iguais, com muito mais risco.",
    "S05": "O consenso de rankings não melhora o resultado; no universo completo fica abaixo.",
    "S06": "Excesso positivo e percentil alto em U_PIT, mas nulo ou negativo nos nomes não usados, ou seja, vem dos "
           "nomes já estudados. Precisa de uma formulação nova e de dados futuros.",
    "S07": "Mecanismo económico plausível e pouca rotação, mas o excesso fica abaixo do limiar económico e é negativo "
           "nos nomes não usados. A ideia de rentabilidade pode voltar numa hipótese nova, não nesta regra.",
    "S08": "Excesso positivo em U_PIT e nos três subperíodos, mas negativo nos nomes não usados e muito sensível à "
           "regra de dados do CFO e à remoção dos maiores contribuidores.",
    "S09": "A réplica falha o limite de reprodução parcial por pouco e, no universo completo, não supera os pesos "
           "iguais. Tem a menor queda do conjunto, o que é uma propriedade de risco, não de retorno.",
    "S10": "O pior resultado no universo completo, com alfa negativo. O bom resultado original não sobrevive.",
    "S11": "Repartir por calendários mostra que o valor de janeiro/julho era favorável; a média fica abaixo dos "
           "pesos iguais no universo completo.",
}


def facts(data, summary):
    out = {}
    corrected = data["corrected"]["universes"]
    cover = data["coverage"]["replication_window_R"]
    out["coverage_pct"] = num(100 * cover["covered_share"], 1)
    out["eligible_pct"] = num(100 * cover["eligible_v7_share"], 1)
    out["verified_sessions_pct"] = num(100 * data["master"]["verified_member_session_share"], 1)
    out["priced_sessions_pct"] = num(100 * data["master"]["priced_member_session_share"], 2)
    out["labels"] = str(data["coverage"]["names"]["labels"])
    out["never_covered"] = str(data["coverage"]["names"]["never_covered"])
    out["never_eligible"] = str(data["coverage"]["names"]["never_eligible_v7"])
    out["eligible_mean"] = num(data["coverage"]["eligible_v7_per_date"]["mean"], 0)
    for key in STRATEGIES + CONTROLS:
        m = metrics_of(data, "U_PIT", key)
        out[f"pit.{key}.cagr"] = num(m["cagr_pct"], 1)
        out[f"pit.{key}.mdd"] = num(m["max_drawdown_pct"], 0)
    for key in STRATEGIES:
        s = summary["strategies"][key]
        legacy = data["s09"]["strategy"] if key == "S09" else data["legacy"]["strategies"][key]
        out[f"legacy.{key}.cagr"] = num(legacy["reproduced"]["cagr_pct"], 1)
        out[f"{key}.excess"] = num(s["excess_ew_pp"]["U_PIT"], 1, True)
        out[f"{key}.unseen"] = num(s["excess_ew_pp"]["U_UNSEEN"], 1, True)
    for status in ("refuted", "inconclusive", "supported"):
        out[f"count.{status}"] = str(sum(s["corrected_status"] == status for s in summary["strategies"].values()))
    out["count.reproduced"] = str(sum(s["legacy_status"] == "reproduced" for s in summary["strategies"].values()))
    out["parity.within"] = str(data["legacy"]["row_counts"]["within_tolerance"])
    out["s09.gap"] = num(data["s09"]["strategy"]["delta"]["cagr_pp"], 3)
    family = data["multiplicity"]["families"]["corrected/U_PIT"]["strategies"].values()
    out["min_raw_p"] = num(min(f[b]["p_raw"] for f in family for b in ("block_21", "block_63")), 2)
    out["min_holm_p"] = num(min(f[b]["p_holm"] for f in family for b in ("block_21", "block_63")), 2)
    search = [t for u in data["search"]["results"].values() for t in u.values()]
    out["min_search_p"] = num(min(min(t["reality_check"]["p"], t["spa"]["p_consistent"]) for t in search), 2)
    walk = data["walk"]["selection"]
    for universe, tag in (("legacy/U34", "u34"), ("corrected/U_PIT", "pit")):
        block = walk[universe]
        out[f"walk.{tag}"] = num(block["cagr"]["walk_forward"]["2016-2025"]["cagr_pct"], 1)
        out[f"walk.{tag}.insample"] = num(block["cagr"]["in_sample_winner"]["same_span"]["2016-2025"]["cagr_pct"], 1)
        out[f"walk.{tag}.ew"] = num(block["controls"]["EW"]["2016-2025"]["cagr_pct"], 1)
    ic = [data["ranking"]["results"]["corrected/U_PIT"][k]["3M"]["quarterly"]["ic"]
          for k in data["ranking"]["results"]["corrected/U_PIT"]]
    out["ic.min"], out["ic.max"] = num(min(x["mean"] for x in ic), 3), num(max(x["mean"] for x in ic), 3)
    out["ic.max_t"] = num(max(abs(x["t"]) for x in ic), 2)
    n20 = [data["n_sensitivity"]["results"][k]["20"]["R"]["metrics"]["cagr_pct"] for k in STRATEGIES]
    out["n20.min"], out["n20.max"] = num(min(n20), 1), num(max(n20), 1)
    five = [corrected["U_PIT"][k]["R"]["metrics"]["cagr_pct"] for k in STRATEGIES if k not in ("S04", "S09", "S11")]
    out["n5.min"], out["n5.max"] = num(min(five), 1), num(max(five), 1)
    s02 = data["summary"]["results"]["corrected/U_PIT"]["S02"]["R"]
    out["s02.top5"] = num(s02["excess_ew_pp_without_top5"]["original"], 1, True)
    out["s02.y26"] = num(metrics_of(data, "U_PIT", "S02", "Y26R")["total_return_pct"], 1, True)
    without = data["exclusion"]["results"]["corrected/U_PIT"]["S02"]["MRNA"]["original"]["Y26R"]
    out["s02.y26.no_mrna_cagr"] = num(without[0], 1, True)
    out["quality.max"] = num(max(s["scores"]["methodological_quality"] for s in summary["strategies"].values()), 0)
    rules = data["protocol"]["legacy_rules"]
    out["fee_pct"] = num(100 * rules["fee_per_traded_notional"], 2)
    out["relevance_fee_pct"] = num(0.25, 2)
    tolerances = data["protocol"]["tolerances"]
    out["tol.cagr"] = num(tolerances["cagr_pp"], 2)
    out["tol.mdd"] = num(tolerances["max_drawdown_pp"], 2)
    out["tol.sharpe"] = num(tolerances["sharpe"], 2)
    out["tol.nav"] = num(tolerances["final_nav_relative_pct"], 1)
    for benchmark in ("SPY", "QQQ"):
        out[f"count.above_{benchmark}"] = str(sum(
            cagr(data, "U_PIT", k) > cagr(data, "U_PIT", benchmark) for k in STRATEGIES))
    out["count.above_ew"] = str(sum(s["excess_ew_pp"]["U_PIT"] > 0 for s in summary["strategies"].values()))
    out["count.below_ew"] = str(sum(s["excess_ew_pp"]["U_PIT"] <= 0 for s in summary["strategies"].values()))
    selection = [data["ladder"]["strategies"][k]["R"]["categories"]["cumulative"]["company_selection"]["cagr_pct"]
                 for k in STRATEGIES if k != "S09"]
    out["selection.min"] = num(-max(selection), 1)
    out["selection.max"] = num(-min(selection), 1)
    limitation = data["protocol"]["corrected_rules"]["operating_cash_flow"]["known_limitation"]
    fallback, discontinued = re.search(r"(\d+) periods have only the fallback tag and (\d+)", limitation).groups()
    out["cfo.fallback_only"], out["cfo.discontinued"] = fallback, discontinued
    out["reg.months"] = str(data["regressions"]["results"]["corrected/U_PIT"]["S01"]["R"]["months"])
    for action in ACTION_PT:
        out[f"list.{action}"] = ", ".join(
            k for k, s in summary["strategies"].items() if s["recommendation"] == action) or "nenhuma"
    return out


def tables(data, summary):
    return {
        "verdicts": verdict_table(summary), "legacy": legacy_table(data), "attribution": attribution_table(data),
        "pit_r": pit_table(data, "R"), "pit_c": pit_table(data, "C"), "recent": recent_table(data),
        "universes_r": universe_table(data, "R"), "universes_c": universe_table(data, "C"),
        "subperiods": subperiod_table(data), "benchmarks": benchmark_table(data), "sectors": sector_table(data),
        "statistics": statistics_table(data), "latest": latest_table(data), "strategies":
        strategy_sections(data, summary), "scores": score_table(summary), "score_inputs": score_input_table(summary),
        "rationale": rationale_table(), "score_sensitivity": sensitivity_table(summary),
        "traceability": table(["Ficheiro (em results/independent-audit/)", "sha256", "run_id", "run.json sha256"], [
            [r["file"].removeprefix("results/independent-audit/"), r["sha256"], r["run_id"] or "-",
             r["run_sha256"] or "-"] for r in summary["sources"]]),
        "snapshots": table(["Manifesto de fonte (results/independent-audit/sources/)", "sha256"],
                           [[p.name, sha(p)] for p in sorted((RESULTS / "sources").glob("*.json"))]),
    }


def render(data, summary, template=None):
    text = TEMPLATE.read_text(encoding="utf-8") if template is None else template
    values = facts(data, summary)
    values.update({f"table:{k}": v for k, v in tables(data, summary).items()})

    def replace(match):
        if match[1] not in values:
            raise ValueError(f"Unknown placeholder {match[1]}")
        return values[match[1]]

    return re.sub(r"\{\{([^{}]+)\}\}", replace, text)


# Integers of three or more digits that are protocol constants or names, not results.
CONSTANTS = {"100", "144", "150", "252", "500", "1000", "5000"} | {str(y) for y in range(2009, 2028)}


def hand_typed_numbers(template):
    """Decimals and large integers typed into the template instead of coming from an aggregate."""
    text = re.sub(r"\{\{[^{}]+\}\}", " ", template)
    # Section numbers and dated security labels (BBBY-202305) are names, not results.
    text = re.sub(r"(?m)^#{1,6} \d+(?:\.\d+)*", " ", text)
    text = re.sub(r"\b[A-Z]+-\d{6}\b", " ", text)
    decimals = re.findall(r"(?<![\w.])\d+[.,]\d+(?![\w])", text)
    integers = [n for n in re.findall(r"(?<![\w.,])\d{3,}(?![\w])", text) if n not in CONSTANTS]
    return decimals + integers


def encode(value):
    return json.dumps(value, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--rolling", action="store_true")
    args = parser.parse_args(argv)
    if args.rolling:
        ROLLING.write_text(encode(rolling()), encoding="utf-8")
        return
    data = load()
    summary = build_summary(data)
    outputs = {SUMMARY: encode(summary)}
    if TEMPLATE.exists():
        outputs[REPORT] = render(data, summary)
    else:
        print(f"Report not rendered: {TEMPLATE.relative_to(ROOT)} is missing")
    if args.check:
        stale = [str(p) for p, text in outputs.items() if p.read_text(encoding="utf-8") != text]
        if stale:
            raise SystemExit(f"Stale: {stale}")
        return
    for path, text in outputs.items():
        path.write_text(text, encoding="utf-8")
    if not PROSPECTIVE.exists():
        PROSPECTIVE.write_text(encode(prospective(data)), encoding="utf-8")


if __name__ == "__main__":
    main()
