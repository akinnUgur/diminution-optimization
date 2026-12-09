"""E4 - style test: the Essen tables on Bach chorale sopranos.

The tables are counted from Essen folk songs. Here the same model (counter DP, G1,
K = 8, the E1 lambdas) runs on the 10 Bach soprano themes (first 8 measures) and the
E1 metrics are compared with the Essen main set (results/e1_summary.csv). Also the
exact sampler (tau = 1, lambda = 0, 100 samples) for the variety metrics.

    melody_sim, musicality, match_rate, variety (metrics.variety)
    theme rows: the themes' own values (musicality under the Essen tables: how typical
    a Bach soprano is for the folk-song model)

Outputs
    results/e4_style.csv      one row per (theme, method, lambda)
    results/e4_summary.csv    mean and std per lambda for Bach, next to Essen (E1)
    results/e4_table.md       the paper table

    python -m experiments.e4_style [--workers N]
"""

from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from experiments.e1_lambda import LAMBDAS, METRICS, evaluate, run_theme, theme_reference
from src import config, metrics
from src.data import Theme, load_themes
from src import backend as B
from src.tables import Tables          # type hints; the event model uses its subclass EventTables

K = 8
N_SAMPLES = 100
TABLE_LAMBDAS = (-1, 0, 1, 3)


def run_bach_theme(theme: Theme, tab: Tables | None = None, lambdas=LAMBDAS, n: int = N_SAMPLES) -> list[dict]:
    tab = tab or B.load_tables()
    rows = [{**r, "set": "bach", "method": "dp"} for r in run_theme(theme, K, lambdas, tab)]
    prob = B.Problem(theme, tab, B.Config(K=K, lam=0.0))
    if prob.g1_valid():
        sols = B.ExactSampler(prob, 1.0).sample(n)
        evs = [evaluate(prob.decode(s.states), theme, tab) for s in sols]
        bad = [s for s in sols if metrics.check_constraints(prob.decode(s.states), theme, prob.cfg)]
        rows.append({"theme": theme.id, "mode": theme.mode, "measures": theme.n_measures, "lam": 0.0,
                     "set": "bach", "method": "exact_tau1",
                     **{k: round(float(np.nanmean([e[k] for e in evs])), 6) for k in evs[0]},
                     "problems": f"{len(bad)} invalid samples" if bad else ""})
    return rows


def _job(i: int) -> list[dict]:
    return run_bach_theme(load_themes("bach")[i])


def _std(v):
    v = v[~np.isnan(v)]
    return round(float(np.std(v, ddof=1)), 4) if len(v) > 1 else ""


def summarize(rows: list[dict], refs: list[dict], essen: list[dict]) -> list[dict]:
    keys = METRICS
    out = []
    groups = [(f"dp lam={lam:g}", [r for r in rows if r["method"] == "dp" and r["lam"] == lam and "melody_sim" in r],
               str(f"{lam:g}")) for lam in LAMBDAS]
    groups.append(("exact tau=1 lam=0", [r for r in rows if r["method"] == "exact_tau1"], None))
    groups.append(("theme", refs, "theme"))
    by_lam = {r["lam"]: r for r in essen}
    for name, sub, ekey in groups:
        s = {"group": name, "n_bach": len(sub)}
        for k in keys:
            v = np.array([r.get(k, np.nan) for r in sub], dtype=float)
            s[f"{k}_bach"] = round(float(np.nanmean(v)), 4) if not np.all(np.isnan(v)) else ""
            s[f"{k}_bach_std"] = _std(v) if not np.all(np.isnan(v)) else ""
            e = by_lam.get(ekey, {}) if ekey else {}
            s[f"{k}_essen"] = e.get(f"{k}_mean", "")
        out.append(s)
    return out


def table_md(summary: list[dict], n: int) -> str:
    cols = ("melody_sim", "musicality", "match_rate", "n_durations", "rhythm_patterns", "big_leap_share",
            "mean_interval", "repeat_share")
    head = {"melody_sim": "Melody", "musicality": "musicality", "match_rate": "match", "n_durations": "durations",
            "rhythm_patterns": "rhythms / measure", "big_leap_share": "leaps > 4", "mean_interval": "mean abs. interval",
            "repeat_share": "repeats"}

    def f(v):
        try:
            return f"{float(v):.2f}"
        except (TypeError, ValueError):
            return "–"

    lines = [f"# E4 - style test: Essen tables on {n} Bach chorale sopranos (counter DP, K = {K})", "",
             "Each cell: Bach / Essen (Essen = E1 main set, 40 themes). Mean over themes.", "",
             "| | " + " | ".join(head[c] for c in cols) + " |", "|---|" + "---|" * len(cols)]
    wanted = [f"dp lam={lam:g}" for lam in TABLE_LAMBDAS] + ["exact tau=1 lam=0", "theme"]
    label = {**{f"dp lam={lam:g}": f"DP, λ = {lam:g}" for lam in TABLE_LAMBDAS},
             "exact tau=1 lam=0": "Exact sampling τ = 1, λ = 0 (mean of 100)", "theme": "**Themes**"}
    for s in summary:
        if s["group"] not in wanted:
            continue
        lines.append(f"| {label[s['group']]} | " + " | ".join(
            f"{f(s[f'{c}_bach'])} / {f(s[f'{c}_essen'])}" for c in cols) + " |")
    lines += ["", "Essen has no exact-sampler row in E1; its values are in results/e6_table.md (τ = 1).", ""]
    return "\n".join(lines)


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        if r["lam"] != "theme":
            r["lam"] = f"{float(r['lam']):g}"
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    B.add_argument(ap)
    ap.add_argument("--workers", type=int, default=None)
    args = ap.parse_args()
    B.use(args.model)
    themes = load_themes("bach")
    tab = B.load_tables()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows = [r for rs in ex.map(_job, range(len(themes))) for r in rs]
    refs = [theme_reference(t, tab) for t in themes]
    essen = _read_csv(B.results_dir() / "e1_summary.csv")
    summary = summarize(rows, refs, essen)
    R = B.results_dir()
    write_csv(R / "e4_style.csv", rows)
    write_csv(R / "e4_summary.csv", summary)
    md = table_md(summary, len(themes))
    (R / "e4_table.md").write_text(md, encoding="utf-8", newline="\n")
    print(md)
    bad = [r for r in rows if r.get("problems")]
    for r in bad:
        print("ERR", r["theme"], r.get("lam"), r["problems"])
    print(f"{len(rows) - len(bad)}/{len(rows)} rows OK -> {R / 'e4_style.csv'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
