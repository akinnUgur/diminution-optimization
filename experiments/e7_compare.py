"""E7: grid model vs event model on the same 40 test themes (Section VII of the paper).

lambda = 0. Two settings: "K8" (G1 with K = 8, as in E6 / E8) and "free" (no global constraint, so
the model itself decides how many notes a measure gets). For each model and setting: the DP optimum
and 100 exact samples at tau = 1. The theme row is the reference.

Columns: notes per measure, rest share (ticks), mean rest length (ticks), rest share in the phrase's
4th measure, distinct note durations, rhythms per measure, Melody (similarity to the theme), musicality,
and three distances to the themes (total variation of pooled histograms, 0 = same, 1 = disjoint):
note durations, rest lengths, onset positions in the measure.

Every output is checked: independent constraint checker, J recomputed from the definitions.

    python -m experiments.e7_compare        # ~2-4 min; results/event/e7_*.csv, e7_table.md, figures/event/e7_compare.png
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from src import config, metrics
from src.data import Theme, load_themes
from src.dp import solve_dp as grid_dp
from src.event.dp import solve_dp as event_dp
from src.event.model import EventConfig, EventProblem
from src.event.sampling import ExactSampler as EventSampler
from src.event.tables import EventTables
from src.model import Config, Problem
from src.sampling import ExactSampler as GridSampler

N_SAMPLES = 100
TOL = 1e-6
Q = 16
SETTINGS = {"K8": dict(K=8), "free": dict(G1=False)}
MODELS = ("grid", "event")
METHODS = [f"{m}/{s}/{k}" for s in SETTINGS for m in MODELS for k in ("dp", "tau1")]
KEYS = ("density", "rest_share", "rest_mean_len", "rest_phrase_end", "n_durations", "rhythm_patterns",
        "melody_sim", "musicality")
HEAD = {"density": "notes / measure", "rest_share": "rest share", "rest_mean_len": "rest length",
        "rest_phrase_end": "rest, phrase end", "n_durations": "durations", "rhythm_patterns": "rhythms / measure",
        "melody_sim": "Melody", "musicality": "musicality",
        "tv_dur": "TV durations", "tv_rest": "TV rest lengths", "tv_pos": "TV onset positions"}
OUT_R = config.RESULTS_DIR / "event"
OUT_F = config.FIGURES_DIR / "event"


def describe(mel) -> dict:
    v = metrics.variety(mel)
    r = metrics.rest_regions(mel)
    return {"density": metrics.density(mel), "rest_share": r["rest_share"], "rest_mean_len": r["rest_mean_len"],
            "rest_phrase_end": r["rest_phrase_end"], "n_durations": v["n_durations"],
            "rhythm_patterns": v["rhythm_patterns"]}


def histograms(mel) -> dict[str, Counter]:
    runs, n = Counter(), 0
    for _, k in mel + [(0, "ON")]:
        if k == "REST":
            n += 1
        elif n:
            runs[n] += 1
            n = 0
    return {"dur": Counter(metrics.note_durations(mel)), "rest": runs,
            "pos": Counter(t % Q for t, (_, k) in enumerate(mel) if k == "ON")}


def evaluate(mel, theme: Theme, tab) -> dict:
    return {**describe(mel), "melody_sim": metrics.melody_similarity(metrics.onset_pitches(mel), theme.pitches()),
            "musicality": metrics.musicality(mel, tab, theme.mode)}


def _check(prob, mel, score) -> str:
    err = metrics.check_constraints(mel, prob.theme, prob.cfg, Q=prob.Q)
    J = metrics.objective(mel, prob.theme, prob.tables, prob.cfg, Q=prob.Q)["J"]
    return "; ".join(err[:1] + (["score mismatch"] if abs(J - score) > TOL else []))


def run_theme(theme: Theme, n: int = N_SAMPLES) -> tuple[list[dict], dict]:
    tab = EventTables.load()
    rows, hist = [], {}
    tm = metrics.theme_melody(theme)
    rows.append({"theme": theme.id, "method": "theme", **evaluate(tm, theme, tab), "problems": ""})
    hist["theme"] = histograms(tm)
    for sname, kw in SETTINGS.items():
        for model in MODELS:
            if model == "grid":
                prob = Problem(theme, tab, Config(**kw))
                dp, sampler = grid_dp(prob), GridSampler(prob, 1.0)
            else:
                prob = EventProblem(theme, tab, EventConfig(**kw))
                dp, sampler = event_dp(prob), EventSampler(prob, 1.0)
            if not dp.feasible:
                continue
            mel = prob.decode(dp.states)
            key = f"{model}/{sname}/dp"
            rows.append({"theme": theme.id, "method": key, **evaluate(mel, theme, tab), "problems": _check(prob, mel, dp.score)})
            hist[key] = histograms(mel)
            key = f"{model}/{sname}/tau1"
            evs, probs, h = [], [], {"dur": Counter(), "rest": Counter(), "pos": Counter()}
            for s in sampler.sample(n):
                m = prob.decode(s.states)
                evs.append(evaluate(m, theme, tab))
                if p := _check(prob, m, s.score):
                    probs.append(p)
                for k, c in histograms(m).items():
                    h[k].update(c)
            rows.append({"theme": theme.id, "method": key,
                         **{k: float(np.nanmean([e[k] for e in evs])) if not all(np.isnan(e[k]) for e in evs) else float("nan")
                            for k in evs[0]},
                         "problems": "; ".join(probs[:1])})
            hist[key] = h
    return rows, hist


def tv(a: Counter, b: Counter) -> float:
    na, nb = sum(a.values()), sum(b.values())
    if not na or not nb:
        return float("nan")
    return 0.5 * sum(abs(a[k] / na - b[k] / nb) for k in set(a) | set(b))


def summarize(rows: list[dict], hists: list[dict]) -> list[dict]:
    pooled: dict[str, dict[str, Counter]] = {}
    for h in hists:
        for method, hh in h.items():
            for k, c in hh.items():
                pooled.setdefault(method, {}).setdefault(k, Counter()).update(c)
    out = []
    for m in ["theme"] + METHODS:
        rs = [r for r in rows if r["method"] == m]
        if not rs:
            continue
        row = {"method": m, "n_themes": len(rs)}
        for k in KEYS:
            v = np.array([r[k] for r in rs], dtype=float)
            row[k] = round(float(np.nanmean(v)), 4) if (~np.isnan(v)).any() else float("nan")
        for k in ("dur", "rest", "pos"):
            row[f"tv_{k}"] = round(tv(pooled[m][k], pooled["theme"][k]), 4)
        row["rest_len_hist"] = " ".join(f"{d}:{c}" for d, c in sorted(pooled[m]["rest"].items()))
        row["problems"] = sum(bool(r["problems"]) for r in rs)
        out.append(row)
    return out


def table_md(summary: list[dict]) -> str:
    cols = list(HEAD)
    lines = ["| method | " + " | ".join(HEAD[c] for c in cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for r in summary:
        cells = []
        for c in cols:
            v = r[c]
            cells.append("–" if isinstance(v, float) and np.isnan(v) else f"{v:.3f}" if isinstance(v, float) else str(v))
        lines.append(f"| {r['method']} | " + " | ".join(cells) + " |")
    lines += ["", "λ = 0, 40 Essen test themes, 8 measures; dp = optimum, tau1 = mean over 100 exact samples "
              "(τ = 1). K8 = exactly 8 notes per measure; free = no global constraint. rest length = mean run of "
              "rest ticks; rest, phrase end = rest share in measures 3 mod 4; TV = total variation distance of the "
              "pooled histogram to the themes' (0 = same distribution)."]
    return "\n".join(lines) + "\n"


def figure(summary: list[dict], hists: list[dict], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pooled: dict[str, dict[str, Counter]] = {}
    for h in hists:
        for method, hh in h.items():
            for k, c in hh.items():
                pooled.setdefault(method, {}).setdefault(k, Counter()).update(c)
    series = [("theme", "Themes", "#8c8c8c"), ("grid/free/tau1", "Grid model", "#257de0"),
              ("event/free/tau1", "Event model", "#f47230")]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4))
    panels = [("dur", "(a) Note durations (ticks)", range(1, 17)), ("rest", "(b) Rest lengths (ticks)", range(1, 17)),
              ("pos", "(c) Onset position in the measure", range(16))]
    width = 0.27
    for ax, (k, title, xs) in zip(axes, panels):
        xs = list(xs)
        for i, (m, label, color) in enumerate(series):
            c = pooled[m][k]
            tot = sum(c.values()) or 1
            ax.bar(np.arange(len(xs)) + (i - 1) * width, [c[x] / tot for x in xs], width, label=label, color=color,
                   edgecolor="white", linewidth=0.6)
        ax.set_title(title, fontsize=10, loc="left")
        ax.set_xticks(range(0, len(xs), 2 if k != "pos" else 4))
        ax.set_xticklabels([xs[j] for j in range(0, len(xs), 2 if k != "pos" else 4)])
        ax.set_ylabel("share")
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(frameon=False, fontsize=9)
    fig.text(0.01, -0.04, "No global constraint (free), λ = 0, 100 exact samples at τ = 1 per theme, 40 themes.",
             fontsize=8, color="#555555")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def paper_figure(hists: list[dict], path: Path) -> None:
    """Single-column figure for the paper: (a) note durations, (b) rest lengths; no G1, tau = 1."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pooled: dict[str, dict[str, Counter]] = {}
    for h in hists:
        for method, hh in h.items():
            for k, c in hh.items():
                pooled.setdefault(method, {}).setdefault(k, Counter()).update(c)
    series = [("theme", "Themes", "#8c8c8c"), ("grid/free/tau1", "Grid model", "#257de0"),
              ("event/free/tau1", "Event model", "#f47230")]
    xs = list(range(1, 13))
    fig, axes = plt.subplots(2, 1, figsize=(3.5, 3.6), sharex=True)
    width = 0.28
    for ax, (k, title) in zip(axes, [("dur", "(a) Note durations"), ("rest", "(b) Rest lengths")]):
        for i, (m, label, color) in enumerate(series):
            c = pooled[m][k]
            tot = sum(c.values()) or 1
            ax.bar(np.arange(len(xs)) + (i - 1) * width, [c[x] / tot for x in xs], width, label=label, color=color,
                   edgecolor="white", linewidth=0.4)
        ax.set_title(title, fontsize=8, loc="left")
        ax.set_ylabel("share", fontsize=7)
        ax.tick_params(labelsize=7)
        ax.spines[["top", "right"]].set_visible(False)
    axes[1].set_xticks(range(len(xs)))
    axes[1].set_xticklabels(xs)
    axes[1].set_xlabel("length in sixteenths", fontsize=7)
    axes[0].legend(frameon=False, fontsize=7)
    fig.tight_layout(h_pad=0.6)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--themes", type=int, default=None, help="only the first N themes")
    args = ap.parse_args()
    themes = load_themes("essen_test")[: args.themes]
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        results = list(ex.map(run_theme, themes))
    rows = [r for rs, _ in results for r in rs]
    hists = [h for _, h in results]
    summary = summarize(rows, hists)
    write_csv(OUT_R / "e7_compare.csv", rows)
    write_csv(OUT_R / "e7_summary.csv", summary)
    md = table_md(summary)
    (OUT_R / "e7_table.md").write_text(md, encoding="utf-8", newline="\n")
    figure(summary, hists, OUT_F / "e7_compare.png")
    paper_figure(hists, OUT_F / "e7_rhythm.png")
    print(md)
    for s in summary:
        print(s["method"], "rest lengths:", s["rest_len_hist"])
    bad = [r for r in rows if r["problems"]]
    for r in bad[:10]:
        print("ERR", r["theme"], r["method"], r["problems"])
    print(f"{len(rows) - len(bad)}/{len(rows)} rows OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
