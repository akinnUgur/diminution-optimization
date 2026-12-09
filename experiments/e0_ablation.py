"""E0 - ablation without G1: what does the model produce without a density constraint?

DP-local (Viterbi, only L1-L6, lambda = 0) on every theme of the main set,
next to the counter DP with G1 (K = 8) for contrast. Measures note density
(onsets per measure) and where in the measure the onsets fall.

Outputs
    results/e0_ablation.csv   one row per theme
    results/e0_positions.csv  onset share per position (0-15) + rhythm log-odds
    results/e0_summary.csv    mean, std, min, max of every density column
    figures/e0_density.png    density per theme + onset positions (motivation figure)
    figures/e0_example.png    piano roll: theme / DP-local / counter DP (K = 8)

    python -m experiments.e0_ablation [--K 8] [--example THEME_ID] [--example-measures 4]
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np

from src import config, metrics
from src.data import Theme, load_themes
from src import backend as B
from src.tables import Tables          # type hints; the event model uses its subclass EventTables

Q = config.TICKS_PER_MEASURE
TOL = 1e-6

# Colors (validated reference palette, light mode): the theme is the grey reference.
C_THEME = "#8c8c8c"
C_LOCAL = "#257de0"
C_K = "#f47230"
INK, INK2 = "#191919", "#666666"


def onset_positions(onsets: list[int]) -> np.ndarray:
    c = np.zeros(Q, dtype=int)
    for t in onsets:
        c[t % Q] += 1
    return c


def run_theme(theme: Theme, tab: Tables, K: int) -> tuple[dict, dict]:
    """Solve one theme with DP-local and counter DP; return the CSV row and the melodies."""
    cfg = B.Config(K=K, lam=0.0)
    prob = B.Problem(theme, tab, cfg)
    local, counter = B.solve_local(prob), B.solve_dp(prob)
    mels = {"local": prob.decode(local.states), "counter": prob.decode(counter.states)}

    problems = []
    for name, sol, c in (("dp_local", local, cfg.local_only()), ("dp", counter, cfg)):
        mel = prob.decode(sol.states)
        if err := metrics.check_constraints(mel, theme, c):
            problems.append(f"{name}: {err[0]}")
        if abs(metrics.objective(mel, theme, tab, c)["J"] - sol.score) > TOL:
            problems.append(f"{name}: score mismatch")

    ml = mels["local"]
    pos = onset_positions([t for t, (_, k) in enumerate(ml) if k == "ON"])
    row = {
        "theme": theme.id,
        "mode": theme.mode,
        "measures": theme.n_measures,
        "theme_density": len(theme.notes) / theme.n_measures,
        "skeleton_density": float(np.mean(prob.skeleton_per_measure())),
        "dp_local_density": metrics.density(ml),
        f"dp_K{K}_density": metrics.density(mels["counter"]),
        "dp_local_extra_onsets": int(pos.sum()) - sum(prob.skeleton_per_measure()),
        "dp_local_rest_ticks": sum(k == "REST" for _, k in ml),
        "dp_local_onsets_off_quarter": int(pos[[p for p in range(Q) if p % 4]].sum()),
        "dp_local_score": round(local.score, 6),
        f"dp_K{K}_score": round(counter.score, 6),
        "dp_local_time": round(local.time, 4),
        "problems": "; ".join(problems),
    }
    return row, mels


def position_table(themes: list[Theme], all_mels: list[dict], tab: Tables, K: int) -> list[dict]:
    th = sum(onset_positions([n.start for n in t.notes]) for t in themes)
    lo = sum(onset_positions([i for i, (_, k) in enumerate(m["local"]) if k == "ON"]) for m in all_mels)
    kk = sum(onset_positions([i for i, (_, k) in enumerate(m["counter"]) if k == "ON"]) for m in all_mels)
    rows = []
    for p in range(Q):
        r = tab.r(p)
        row = {"pos": p, "r": round(r, 4)}
        if B.current() == "grid":   # rhythm gain of an onset over a non-onset (the grid model's r(p))
            row["log_odds"] = round(math.log(r) - math.log(1 - r), 4)
        rows.append({**row,
                     "theme_share": round(th[p] / th.sum(), 4),
                     "dp_local_share": round(lo[p] / lo.sum(), 4),
                     f"dp_K{K}_share": round(kk[p] / kk.sum(), 4)})
    return rows


def summarize(rows: list[dict], K: int) -> list[dict]:
    out = []
    for col in ("theme_density", "skeleton_density", "dp_local_density", f"dp_K{K}_density",
                "dp_local_rest_ticks", "dp_local_onsets_off_quarter"):
        v = np.array([r[col] for r in rows], dtype=float)
        out.append({"metric": col, "mean": round(v.mean(), 4), "std": round(v.std(ddof=1), 4),
                    "min": round(v.min(), 4), "max": round(v.max(), 4), "n": len(v)})
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------


def density_figure(rows: list[dict], pos_rows: list[dict], K: int, path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 3.4), gridspec_kw={"width_ratios": [1, 1.7]})
    rng = np.random.default_rng(config.SEED)

    # (a) onsets per measure, one dot per theme, mean as a short bar
    cols = [("skeleton_density", "Skeleton\nonly", C_THEME, False),
            ("dp_local_density", "DP-local\n(no G1)", C_LOCAL, True),
            ("theme_density", "Theme", C_THEME, True),
            (f"dp_K{K}_density", f"Counter DP\n(G1, K={K})", C_K, True)]
    for i, (col, _, color, filled) in enumerate(cols):
        v = np.array([r[col] for r in rows])
        x = i + rng.uniform(-0.18, 0.18, len(v))
        a.scatter(x, v, s=16, facecolors=color if filled else "none", edgecolors=color,
                  linewidths=1, alpha=0.75, zorder=3)
        a.plot([i - 0.3, i + 0.3], [v.mean()] * 2, color=INK, lw=2, zorder=4)
        a.text(i + 0.33, v.mean(), f"{v.mean():.2f}", va="center", fontsize=8, color=INK)
    a.set_xticks(range(len(cols)), [c[1] for c in cols], fontsize=8)
    a.set_ylabel("onsets per measure", fontsize=9)
    a.set_ylim(0, max(K, max(r["theme_density"] for r in rows)) + 1)
    a.set_xlim(-0.6, len(cols) - 0.2)
    a.set_title("(a) Note density, 40 themes (bar = mean)", fontsize=9, loc="left")

    # (b) where the onsets fall
    w = 0.27
    pos = np.arange(Q)
    series = [("theme_share", "Theme", C_THEME), ("dp_local_share", "DP-local (no G1)", C_LOCAL),
              (f"dp_K{K}_share", f"Counter DP (K={K})", C_K)]
    for j, (col, label, color) in enumerate(series):
        b.bar(pos + (j - 1) * w, [100 * r[col] for r in pos_rows], width=w - 0.04,
              color=color, label=label, zorder=3)
    beat = ["1", "e", "&", "a", "2", "e", "&", "a", "3", "e", "&", "a", "4", "e", "&", "a"]
    b.set_xticks(pos, [f"{p}\n{beat[p]}" for p in pos], fontsize=7)
    b.set_xlabel("position in measure (sixteenth)", fontsize=8)
    b.set_ylabel("% of all onsets", fontsize=9)
    b.set_title("(b) Onset positions", fontsize=9, loc="left")
    b.set_ylim(0, 45)
    b.legend(fontsize=8, frameon=False, loc="upper center", ncol=3)

    for ax in (a, b):
        ax.grid(axis="y", color="#e6e6e6", lw=0.6, zorder=0)
        ax.tick_params(colors=INK2, labelsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color("#b0b0b0")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def pick_example(rows: list[dict], themes: list[Theme], wanted: str | None) -> int:
    ids = [t.id for t in themes]
    if wanted:
        return ids.index(wanted)
    # the full-length theme whose DP-local density is closest to the mean (ties: id order)
    mean = np.mean([r["dp_local_density"] for r in rows])
    cands = [i for i, t in enumerate(themes) if t.n_measures == config.TEST_MAX_MEASURES]
    return min(cands, key=lambda i: (abs(rows[i]["dp_local_density"] - mean), ids[i]))


# ---------------------------------------------------------------------------


def run(themes: list[Theme], tab: Tables, K: int) -> tuple[list[dict], list[dict]]:
    rows, mels = [], []
    for th in themes:
        r, m = run_theme(th, tab, K)
        rows.append(r)
        mels.append(m)
    return rows, mels


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    B.add_argument(ap)
    ap.add_argument("--K", type=int, default=8, help="K of the counter DP shown for contrast")
    ap.add_argument("--example", default=None, help="theme id for the piano roll (default: typical theme)")
    ap.add_argument("--example-measures", type=int, default=4)
    args = ap.parse_args()
    B.use(args.model)
    K = args.K

    from src.render import piano_roll_panels

    tab = B.load_tables()
    themes = load_themes("essen_test")
    rows, mels = run(themes, tab, K)
    pos_rows = position_table(themes, mels, tab, K)
    summary = summarize(rows, K)

    R, F = B.results_dir(), B.figures_dir()
    write_csv(R / "e0_ablation.csv", rows)
    write_csv(R / "e0_positions.csv", pos_rows)
    write_csv(R / "e0_summary.csv", summary)
    density_figure(rows, pos_rows, K, F / "e0_density.png")

    i = pick_example(rows, themes, args.example)
    n_bars = args.example_measures
    th = themes[i].truncate(n_bars)
    T = th.T
    piano_roll_panels(th, [("DP-local (no G1)", mels[i]["local"][:T], C_LOCAL),
                           (f"Counter DP (G1, K={K})", mels[i]["counter"][:T], C_K)],
                      F / "e0_example.png", title=f"{themes[i].id}, first {n_bars} measures, lambda = 0")

    for s in summary:
        print(f"{s['metric']:30s} {s['mean']:7.3f} +- {s['std']:.3f}  [{s['min']:.3f}, {s['max']:.3f}]")
    print("onset share by position (DP-local):",
          {r["pos"]: float(r["dp_local_share"]) for r in pos_rows if r["dp_local_share"] > 0})
    print(f"example theme: {themes[i].id}")
    bad = [r for r in rows if r["problems"]]
    for r in bad:
        print("ERR", r["theme"], r["problems"])
    print(f"{len(rows) - len(bad)}/{len(rows)} themes OK -> {R / 'e0_ablation.csv'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
