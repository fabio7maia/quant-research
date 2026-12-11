"""Numeric markdown blocks of the factor-discovery reports, filled from the result JSON.

    python -m validation.fd_report --write   # replace every <!-- fd:NAME -->...<!-- /fd:NAME --> block
    python -m validation.fd_report --check   # fail if a committed block differs from the JSON

Blocks live in research/factor-discovery/*.md. Table headings are pt-PT, like the reports.
"""
import argparse
import json
from pathlib import Path
import re

DOCS = Path("research/factor-discovery")
RESULTS = Path("results/factor-discovery/factors")
BLOCK = re.compile(r"(<!-- fd:([a-z0-9_]+) -->\n)(.*?)(<!-- /fd:\2 -->)", re.S)
MARK = re.compile(r"<!-- /?fd:[a-z0-9_]+ -->")


def num(value, digits=3):
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "sim" if value else "não"
    return f"{value:.{digits}f}".replace(".", ",")


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows])


def block_decision(read):
    d = read("decision")
    rows = [["Decisão", d["decision"] or "sem decisão (emenda post hoc)"],
            ["Promovidos", ", ".join(d["promoted"]) or "nenhum"],
            ["Promovidos que resistem às sensibilidades", ", ".join(d["robust_promoted"]) or "nenhum"],
            ["Fatores com indício", ", ".join(d["indications"]) or "nenhum"],
            ["Famílias com indício", ", ".join(d["indication_families"]) or "nenhuma"]]
    return table(["Item", "Valor"], rows)


def block_primary(read):
    factors, cells = read("primary")["factors"], read("cells")["cells"]
    rows = []
    for k, f in factors.items():
        c = cells[f"{k}|{f['universe']}|6"]
        ci = c["ic"]["ci95"] or [None, None]
        rows.append([k, f["universe"], f["direction"], num(f["ic"]), f"[{num(ci[0])}; {num(ci[1])}]",
                     num(c["ic"]["hac"]["t"], 2),
                     "HH" if c["ic"]["hac"]["estimator"] == "hansen_hodrick" else "NW", num(f["p"], 4), num(f["holm"]), num(f["bh"]),
                     num(f["q1_excess_pp_year"], 2), num(f["unseen_ic"]), num(f["hist_ic"]), num(f["promoted"])])
    return table(["Fator", "Universo", "Sinal", "IC 6M", "IC 95%", "t HAC", "Estimador", "p", "Holm", "BH",
                  "Q1 − U (pp/ano)", "IC não visto", "IC HIST", "Promovido"], rows)


def block_gates(read):
    factors = read("primary")["factors"]
    names = list(next(iter(factors.values()))["gates"])
    return table(["Fator"] + names + ["Indício"],
                 [[k] + [num(f["gates"][g]) for g in names] + [num(f["indication"])] for k, f in factors.items()])


def block_secondary(read):
    return table(["Fator", "IC 6M", "p", "Holm", "BH"],
                 [[k, num(f["ic"]), num(f["p"], 4), num(f["holm"]), num(f["bh"])]
                  for k, f in read("secondary")["factors"].items()])


def block_sensitivities(read):
    d = read("decision")
    rows = []
    for name, values in d["sensitivities"].items():
        promoted = [k for k, f in values.items() if f["promoted"]]
        indications = [k for k, f in values.items() if f["indication"]]
        rows.append([name, d["sensitivity_changes"][name], ", ".join(promoted) or "nenhum",
                     ", ".join(indications) or "nenhum"])
    return table(["Sensibilidade", "Alterações (eventos, títulos ou datas-membro)", "Promovidos", "Com indício"], rows)


def block_cfo_momentum(read):
    c = read("redundancy")["cfo_momentum"]
    rows = [[k, num(b["ic"]["mean"]), num((b["ic_minus_momentum"] or {}).get("mean")),
             num(((b["ic_minus_momentum"] or {}).get("hac") or {}).get("t"), 2)] for k, b in c["blends"].items()]
    slopes = [[k, num(s["mean_pp"], 2), num(s["t"], 2), num(s["p_two_sided"], 4)]
              for k, s in c["fama_macbeth"]["slopes"].items()]
    return (table(["Blend", "IC 6M", "IC − momentum", "t HAC da diferença"], rows) + "\n\n"
            + table(["Fama-MacBeth", "Declive (pp)", "t HAC", "p"], slopes))


def block_redundancy(read):
    pairs = [p for p in read("redundancy")["pairs"] if p["mean_spearman"] is not None]
    pairs.sort(key=lambda p: (-abs(p["mean_spearman"]), p["a"], p["b"]))
    return table(["Par", "Spearman médio", "Correlação dos IC"],
                 [[f"{p['a']}–{p['b']}", num(p["mean_spearman"], 2), num(p["ic_series_correlation"], 2)]
                  for p in pairs[:15]])


BLOCKS = {name[len("block_"):]: f for name, f in dict(globals()).items() if name.startswith("block_")}


def render(text, read):
    """The document with every block regenerated; unknown or unbalanced marks are errors."""
    if len(MARK.findall(text)) != 2 * len(BLOCK.findall(text)):
        raise ValueError("Unbalanced fd report marks")

    def replace(match):
        if match.group(2) not in BLOCKS:
            raise ValueError("Unknown fd report block: " + match.group(2))
        return match.group(1) + BLOCKS[match.group(2)](read) + "\n" + match.group(4)

    return BLOCK.sub(replace, text)


def run(root=".", write=False):
    """Documents whose blocks differ from the results (rewritten when write)."""
    root = Path(root)

    def read(name):
        return json.loads((root / RESULTS / (name + ".json")).read_text())

    changed = []
    for path in sorted((root / DOCS).glob("*.md")):
        text = path.read_text()
        if not MARK.search(text):
            continue
        new = render(text, read)
        if new != text:
            changed.append(str(path.relative_to(root)))
            if write:
                path.write_text(new)
    return changed


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    a = p.parse_args()
    changed = run(".", a.write)
    print("\n".join(changed) if changed else "fd report blocks up to date")
    if a.check and changed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
