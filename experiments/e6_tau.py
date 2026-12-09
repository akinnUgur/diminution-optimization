"""E6 - temperature sweep of the exact constrained sampler: score vs variety.

Counter DP lattice, G1 with K = 8, lambda = 0, every theme of the main set. For each
tau in {0.1, 0.25, 0.5, 1, 2}, 100 exact samples from p_tau(x) ~ exp(J(x) / tau) over the
valid melodies (src/sampling.py). Reference rows:
    dp          the optimum (tau -> 0)
    localnorm   100 samples of the locally normalised sampler (approximate, "Markov sampling"
                in the first drafts)
    theme       the theme's own values

Per (theme, method), over the 100 samples (mean) and for the best one (best):
    score, gap_pct = (J_dp - J) / |J_dp| * 100, gap_abs = (J_dp - J) / measures
    musicality, Melody(variation, theme), the variety metrics (metrics.variety)
    rest_share   share of REST ticks (diagnostic: after a note, HOLD and REST score the
                 same in the model, so every sampler rests about as often as it holds)

Outputs
    results/e6_tau.csv       one row per (theme, method)
    results/e6_summary.csv   mean and std over themes per method
    results/e6_table.md      the paper table
    figures/e6_tau.png       every metric against tau, the themes' values as reference

    python -m experiments.e6_tau [--workers N] [--themes N]
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from src import config, metrics
from src import backend as B
from src.tables import Tables          # type hints; the event model uses its subclass EventTables
from src.data import Theme, load_themes

K, LAM = 8, 0.0
TAUS = (0.1, 0.25, 0.5, 1.0, 2.0)
N_SAMPLES = 100
TOL = 1e-6
QUALITY = ("musicality", "melody_sim") + metrics.VARIETY + ("rest_share",)
METHODS = ("dp", *[f"tau{t:g}" for t in TAUS], "localnorm", "theme")
LABELS = {"dp": "Counter DP (τ → 0)", "localnorm": "Locally normalised sampling (approx.)", "theme": "Theme",
          **{f"tau{t:g}": f"Exact sampling τ = {t:g}" for t in TAUS}}
HEAD = {"gap_abs": "gap / measure", "gap_pct": "gap %", "musicality": "musicality", "melody_sim": "Melody",
        "n_durations": "durations", "rhythm_patterns": "rhythms / measure", "big_leap_share": "leaps > 4",
        "mean_interval": "mean abs. interval", "repeat_share": "repeats", "rest_share": "rests"}

C_MAIN, C_ALT, C_REF = "#257de0", "#f47230", "#8c8c8c"
INK, INK2 = "#191919", "#666666"


def quality(mel, theme: Theme, tab: Tables) -> dict:
    return {"musicality": metrics.musicality(mel, tab, theme.mode),
            "melody_sim": metrics.melody_similarity(metrics.onset_pitches(mel), theme.pitches()),
            **metrics.variety(mel),
            "rest_share": sum(k == "REST" for _, k in mel) / len(mel)}


def _row(theme: Theme, method: str, dp_score: float, sols, prob: B.Problem, tab: Tables) -> dict:
    """Mean over the samples and values of the best one."""
    mels = [prob.decode(s.states) for s in sols]
    scores = np.array([s.score for s in sols])
    qs = [quality(m, theme, tab) for m in mels]
    b = int(np.argmax(scores))
    row = {"theme": theme.id, "measures": theme.n_measures, "method": method, "n": len(sols),
           "score_mean": scores.mean(), "score_best": scores[b],
           "gap_pct_mean": 100 * (dp_score - scores.mean()) / abs(dp_score),
           "gap_pct_best": 100 * (dp_score - scores[b]) / abs(dp_score),
           "gap_abs_mean": (dp_score - scores.mean()) / theme.n_measures,
           "gap_abs_best": (dp_score - scores[b]) / theme.n_measures,
           "distinct": len({tuple(s.states) for s in sols})}
    for q in QUALITY:
        row[f"{q}_mean"] = float(np.nanmean([x[q] for x in qs]))
        row[f"{q}_best"] = qs[b][q]
    return row


def run_theme(theme: Theme, tab: Tables | None = None, taus=TAUS, n: int = N_SAMPLES) -> list[dict]:
    tab = tab or B.load_tables()
    cfg = B.Config(K=K, lam=LAM)
    prob = B.Problem(theme, tab, cfg)
    if not prob.g1_valid():
        return [{"theme": theme.id, "method": m, "problems": "G1 invalid"} for m in METHODS]
    dp = B.solve_dp(prob)
    batches = {"dp": [dp]}
    for tau in taus:
        batches[f"tau{tau:g}"] = B.ExactSampler(prob, tau).sample(n)
    batches["localnorm"] = B.sample(prob, "local_norm", n, R=B.reachability(prob))

    problems = []
    for name, sols in batches.items():
        for s in sols:
            mel = prob.decode(s.states)
            if err := metrics.check_constraints(mel, theme, cfg):
                problems.append(f"{name}: {err[0]}")
            elif abs(metrics.objective(mel, theme, tab, cfg)["J"] - s.score) > TOL:
                problems.append(f"{name}: score mismatch")
            elif s.score > dp.score + TOL:
                problems.append(f"{name}: beats the DP")
    problems = "; ".join(dict.fromkeys(problems))

    rows = [{**_row(theme, name, dp.score, sols, prob, tab), "problems": problems} for name, sols in batches.items()]
    th = quality(metrics.theme_melody(theme), theme, tab)
    rows.append({"theme": theme.id, "measures": theme.n_measures, "method": "theme", "n": 1,
                 **{f"{q}_mean": v for q, v in th.items()}, **{f"{q}_best": v for q, v in th.items()},
                 "problems": ""})
    return [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]


def _job(i: int) -> list[dict]:
    return run_theme(load_themes("essen_test")[i])


def _sd(v: np.ndarray):
    v = v[~np.isnan(v)]
    return round(float(v.std(ddof=1)), 4) if len(v) > 1 else ""


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    keys = [k for k in dict.fromkeys(k for r in rows for k in r) if k.endswith(("_mean", "_best"))] + ["distinct"]
    for m in METHODS:
        sub = [r for r in rows if r["method"] == m and not r.get("problems", "").startswith("G1")]
        if not sub:
            continue
        s = {"method": m, "n_themes": len(sub)}
        for k in keys:
            v = np.array([r.get(k, np.nan) for r in sub], dtype=float)
            if np.all(np.isnan(v)):
                continue
            s[k], s[f"{k}__std"] = round(float(np.nanmean(v)), 4), _sd(v)
        out.append(s)
    return out


def table_md(summary: list[dict], n_themes: int) -> str:
    by = {s["method"]: s for s in summary}
    cols = ("gap_abs", "gap_pct", "musicality", "melody_sim", "n_durations", "rhythm_patterns",
            "big_leap_share", "mean_interval", "repeat_share", "rest_share")

    def val(m, c, stat):
        s = by.get(m, {})
        v = s.get(f"{c}_{stat}")
        return "–" if v is None or v == "" else f"{v:.2f}"

    def table(stat):
        lines = ["| Method | " + " | ".join(HEAD[c] for c in cols) + " | distinct melodies |",
                 "|---|" + "---|" * (len(cols) + 1)]
        for m in METHODS:
            label = f"**{LABELS[m]}**" if m == "theme" else LABELS[m]
            d = by.get(m, {}).get("distinct")
            dist = "–" if m in ("theme",) or d is None else f"{d:.1f}"
            lines.append(f"| {label} | " + " | ".join(val(m, c, stat) for c in cols) + f" | {dist} |")
        return lines

    return "\n".join([
        f"# E6 - temperature sweep of the exact sampler (K = {K}, λ = {LAM:g}, {n_themes} themes)", "",
        "p_τ(x) ∝ exp(J(x)/τ) over the valid melodies, sampled exactly on the counter DP lattice. "
        "gap = J_dp − J (per measure, log-probability units) and % of |J_dp|; Melody = Melody(variation, theme); "
        "durations = distinct note durations; rhythms / measure = distinct onset patterns / measures; "
        "leaps > 4 = share of intervals > 4 semitones; repeats = share of repeated pitches; "
        "rests = share of REST ticks (diagnostic). distinct melodies = different melodies among the 100 samples.",
        "",
        f"## Mean over the {N_SAMPLES} samples (what the sampler typically produces), mean over themes", "",
        *table("mean"), "",
        f"## Best of the {N_SAMPLES} samples (highest J), mean over themes", "",
        *table("best"), ""])


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def figure(summary: list[dict], path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    by = {s["method"]: s for s in summary}
    tau = np.array(TAUS)
    panels = [("gap_abs", "gap to the optimum per measure"), ("musicality", "musicality (log-prob / transition)"),
              ("melody_sim", "Melody(variation, theme)"), ("n_durations", "distinct note durations"),
              ("rhythm_patterns", "distinct rhythms per measure"), ("big_leap_share", "leaps > 4 semitones (share)"),
              ("mean_interval", "mean |interval|, semitones"), ("repeat_share", "repeated pitches (share)")]
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.2))
    for ax, (key, title) in zip(axes.flat, panels):
        m = np.array([by[f"tau{t:g}"][f"{key}_mean"] for t in TAUS])
        sd = np.array([by[f"tau{t:g}"].get(f"{key}_mean__std", 0) or 0 for t in TAUS], dtype=float)
        ax.fill_between(tau, m - sd, m + sd, color=C_MAIN, alpha=0.15, lw=0, zorder=2)
        ax.plot(tau, m, color=C_MAIN, lw=2, marker="o", ms=4, label="exact sampler, mean of 100", zorder=3)
        if f"{key}_mean" in by["dp"]:
            ax.axhline(by["dp"][f"{key}_mean"], color=INK, lw=1, ls=":", label="DP optimum (τ → 0)", zorder=1)
        if f"{key}_mean" in by["localnorm"]:
            ax.axhline(by["localnorm"][f"{key}_mean"], color=C_ALT, lw=1, ls="-.", label="locally normalised",
                       zorder=1)
        if f"{key}_mean" in by["theme"]:
            ax.axhline(by["theme"][f"{key}_mean"], color=C_REF, lw=1.2, ls="--", label="themes", zorder=1)
        ax.set_xscale("log")
        ax.set_xticks(tau, [f"{t:g}" for t in TAUS], fontsize=7)
        ax.minorticks_off()
        ax.set_xlabel("τ", fontsize=9)
        ax.set_title(title, fontsize=9, loc="left")
        ax.grid(color="#e6e6e6", lw=0.6, zorder=0)
        ax.tick_params(colors=INK2, labelsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#b0b0b0")
    h, lab = axes.flat[0].get_legend_handles_labels()
    h2, lab2 = axes.flat[2].get_legend_handles_labels()
    for hh, ll in zip(h2, lab2):
        if ll not in lab:
            h.append(hh)
            lab.append(ll)
    fig.legend(h, lab, loc="lower center", ncol=4, fontsize=8, frameon=False)
    fig.suptitle(f"E6: exact sampling temperature τ (K={K}, λ={LAM:g}), mean ± std over themes",
                 fontsize=9.5, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    B.add_argument(ap)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--themes", type=int, default=None, help="only the first N themes")
    args = ap.parse_args()
    B.use(args.model)
    n = len(load_themes("essen_test")) if args.themes is None else args.themes
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows = [r for rs in ex.map(_job, range(n)) for r in rs]
    summary = summarize(rows)
    R = B.results_dir()
    write_csv(R / "e6_tau.csv", rows)
    write_csv(R / "e6_summary.csv", summary)
    md = table_md(summary, n)
    (R / "e6_table.md").write_text(md, encoding="utf-8", newline="\n")
    figure(summary, B.figures_dir() / "e6_tau.png")
    print(md)
    bad = {r["theme"]: r["problems"] for r in rows if r.get("problems")}
    for th, p in bad.items():
        print("ERR", th, p)
    print(f"{n - len(bad)}/{n} themes OK -> {R / 'e6_tau.csv'} ({time.perf_counter() - t0:.0f}s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
