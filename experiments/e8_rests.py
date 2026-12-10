"""E8 - rest model ablation: does a corpus rest probability fix the HOLD / REST tie?

In the paper's model HOLD and REST score the same after a note, so the counter DP never rests
(the tie goes to HOLD) and the exact sampler rests on about a quarter of the ticks (E6), against
5.5 % in the themes. The rest model adds log(1 - q) to HOLD and log q to REST, with
q = P(rest | no onset) counted in the corpus (src/tables.py):
    none      the paper's model
    measure   q per metric position (16 values)
    phrase    q per (measure index mod 4, metric position) (64 values)

Counter DP lattice, G1 with K = 8, lambda = 0, every theme of the main set. Per rest model:
the DP optimum and 100 exact samples at tau = 1; the themes as reference. Rest shares are
reported overall and per region (metrics.rest_regions): beat 3 (positions 8-11), phrase end
(measures 3 mod 4) and the other ticks.

Outputs
    results/e8_rests.csv     one row per (theme, method)
    results/e8_summary.csv   mean and std over themes per method
    results/e8_table.md      the table
    figures/e8_rests.png     rest shares per region, durations and Melody(variation, theme)

    python -m experiments.e8_rests [--workers N] [--themes N]
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from src import config, metrics
from src.data import Theme, load_themes
from src.dp import solve_dp
from src.model import Config, Problem
from src.sampling import ExactSampler
from src.tables import Tables

from .e6_tau import C_ALT, C_MAIN, C_REF, INK, INK2, TOL, _row, _sd, quality, write_csv

K, LAM, TAU, N_SAMPLES = 8, 0.0, 1.0, 100
RESTS = ("none", "measure", "phrase")
METHODS = tuple(f"{r}/{m}" for r in RESTS for m in ("dp", "tau1")) + ("theme",)
REGIONS = ("rest_share", "rest_beat3", "rest_phrase_end", "rest_other")
REST_KEYS = REGIONS + ("rest_mean_len",)
LABELS = {"none": "No rest model (paper)", "measure": "q(position)", "phrase": "q(position, measure in phrase)"}
COLORS = {"none": C_REF, "measure": C_ALT, "phrase": C_MAIN, "theme": INK}


def _label(method: str) -> str:
    if method == "theme":
        return "Theme"
    rest, kind = method.split("/")
    return f"{LABELS[rest]}, " + ("counter DP" if kind == "dp" else f"exact sampling τ = {TAU:g}")


def _regions(mels) -> dict:
    """Mean of the region shares over the melodies (nanmean: a 2-measure theme has no phrase end)."""
    regs = [metrics.rest_regions(m) for m in mels]
    out = {}
    for k in REST_KEYS:
        v = np.array([r[k] for r in regs], dtype=float)
        out[k] = float(np.nanmean(v)) if not np.all(np.isnan(v)) else float("nan")
    return out


def run_theme(theme: Theme, tab: Tables | None = None, n: int = N_SAMPLES) -> list[dict]:
    tab = tab or Tables.load()
    rows = []
    for rest in RESTS:
        cfg = Config(K=K, lam=LAM, rest=rest)
        prob = Problem(theme, tab, cfg)
        if not prob.g1_valid():
            return [{"theme": theme.id, "method": m, "problems": "G1 invalid"} for m in METHODS]
        dp = solve_dp(prob)
        batches = {"dp": [dp], "tau1": ExactSampler(prob, TAU).sample(n)}
        problems = []
        for name, sols in batches.items():
            for s in sols:
                mel = prob.decode(s.states)
                if err := metrics.check_constraints(mel, theme, cfg):
                    problems.append(f"{rest}/{name}: {err[0]}")
                elif abs(metrics.objective(mel, theme, tab, cfg)["J"] - s.score) > TOL:
                    problems.append(f"{rest}/{name}: score mismatch")
                elif s.score > dp.score + TOL:
                    problems.append(f"{rest}/{name}: beats the DP")
        problems = "; ".join(dict.fromkeys(problems))
        for name, sols in batches.items():
            row = _row(theme, f"{rest}/{name}", dp.score, sols, prob, tab)
            mels = [prob.decode(s.states) for s in sols]
            regs = _regions(mels)
            best = metrics.rest_regions(mels[int(np.argmax([s.score for s in sols]))])
            row.update({f"{k}_mean": v for k, v in regs.items()})
            row.update({f"{k}_best": v for k, v in best.items()})
            rows.append({**row, "problems": problems})
    th_mel = metrics.theme_melody(theme)
    th = {**quality(th_mel, theme, tab), **metrics.rest_regions(th_mel)}
    rows.append({"theme": theme.id, "measures": theme.n_measures, "method": "theme", "n": 1,
                 **{f"{q}_mean": v for q, v in th.items()}, **{f"{q}_best": v for q, v in th.items()},
                 "problems": ""})
    return [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()} for r in rows]


def _job(i: int) -> list[dict]:
    return run_theme(load_themes("essen_test")[i])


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


COLS = (("rest_share", "rests"), ("rest_beat3", "rests, beat 3"), ("rest_phrase_end", "rests, phrase end"),
        ("rest_other", "rests, elsewhere"), ("rest_mean_len", "rest length (ticks)"),
        ("gap_abs", "gap / measure"), ("n_durations", "durations"),
        ("rhythm_patterns", "rhythms / measure"), ("melody_sim", "Melody"), ("musicality", "musicality"))


def table_md(summary: list[dict], n_themes: int) -> str:
    by = {s["method"]: s for s in summary}

    def val(m, c):
        v = by.get(m, {}).get(f"{c}_mean")
        return "–" if v is None or v == "" else f"{v:.3f}" if c in REGIONS else f"{v:.2f}"

    lines = ["| Method | " + " | ".join(h for _, h in COLS) + " |", "|---|" + "---|" * len(COLS)]
    for m in METHODS:
        label = "**Theme**" if m == "theme" else _label(m)
        lines.append(f"| {label} | " + " | ".join(val(m, c) for c, _ in COLS) + " |")
    return "\n".join([
        f"# E8 - rest model ablation (K = {K}, λ = {LAM:g}, {n_themes} themes)", "",
        "HOLD scores log(1 − q) and REST log q on top of R, q = P(rest | no onset) from the corpus. "
        f"Samplers: mean over {N_SAMPLES} exact samples at τ = {TAU:g}; mean over themes. rests = share of REST "
        "ticks; beat 3 = positions 8–11; phrase end = measures 3 mod 4; rest length = mean run of REST ticks; gap = J_dp − J per measure under the "
        "row's own model; Melody = Melody(variation, theme).", "",
        *lines, ""])


def figure(summary: list[dict], path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    by = {s["method"]: s for s in summary}
    series = [(f"{r}/tau1", LABELS[r] + f", τ = {TAU:g}", COLORS[r]) for r in RESTS] + [("theme", "Themes", INK)]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), gridspec_kw={"width_ratios": [2.4, 1, 1]})

    ax = axes[0]
    x = np.arange(len(REGIONS))
    w = 0.8 / len(series)
    for i, (m, lab, col) in enumerate(series):
        v = [by[m].get(f"{k}_mean", np.nan) for k in REGIONS]
        ax.bar(x + (i - (len(series) - 1) / 2) * w, v, w * 0.92, color=col, label=lab, zorder=2)
    ax.set_xticks(x, ["all ticks", "beat 3", "phrase end", "elsewhere"], fontsize=8.5)
    ax.set_ylabel("share of REST ticks", fontsize=9)
    ax.set_title("(a) where the melody rests", fontsize=9, loc="left")

    for ax, (key, title) in zip(axes[1:], (("n_durations", "(b) distinct note durations"),
                                            ("melody_sim", "(c) Melody(variation, theme)"))):
        for i, (m, lab, col) in enumerate(series):
            ax.bar(i, by[m].get(f"{key}_mean", np.nan), 0.7, color=col, zorder=2)
        for r in RESTS:
            ax.axhline(by[f"{r}/dp"].get(f"{key}_mean", np.nan), color=COLORS[r], lw=1, ls=":", zorder=3)
        ax.set_xticks([])
        ax.set_title(title, fontsize=9, loc="left")

    for ax in axes:
        ax.grid(axis="y", color="#e6e6e6", lw=0.6, zorder=0)
        ax.tick_params(colors=INK2, labelsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#b0b0b0")
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=4, fontsize=8, frameon=False)
    fig.text(0.99, 0.01, "dotted: counter DP optimum", fontsize=7, color=INK2, ha="right")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--themes", type=int, default=None, help="only the first N themes")
    args = ap.parse_args()
    n = len(load_themes("essen_test")) if args.themes is None else args.themes
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        rows = [r for rs in ex.map(_job, range(n)) for r in rs]
    summary = summarize(rows)
    R = config.RESULTS_DIR
    write_csv(R / "e8_rests.csv", rows)
    write_csv(R / "e8_summary.csv", summary)
    md = table_md(summary, n)
    (R / "e8_table.md").write_text(md, encoding="utf-8", newline="\n")
    figure(summary, config.FIGURES_DIR / "e8_rests.png")
    print(md)
    bad = {r["theme"]: r["problems"] for r in rows if r.get("problems")}
    for th, p in bad.items():
        print("ERR", th, p)
    print(f"{n - len(bad)}/{n} themes OK -> {R / 'e8_rests.csv'} ({time.perf_counter() - t0:.0f}s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
