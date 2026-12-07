"""Graphical abstract: the problem, the method and the main result in one picture.

Three cards, left to right:
    1 the theme (Twinkle Twinkle, first 4 measures); the strong-beat notes are fixed
    2 the optimization model and the exact methods
    3 the counter DP optimum and one exact sample (tau = 1) for the same theme, with the
      mean number of distinct note durations over the 40 test themes
      (results/e6_summary.csv, run E6 first)

Output  figures/graphical_abstract.png

    python -m experiments.graphical_abstract
"""

from __future__ import annotations

import csv
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

from src import config  # noqa: E402
from src.dp import solve_dp  # noqa: E402
from src.model import Config, Problem  # noqa: E402
from src.render import melody_events, theme_events  # noqa: E402
from src.sampling import ExactSampler  # noqa: E402
from src.showcase import twinkle  # noqa: E402
from src.tables import Tables  # noqa: E402

Q = 16
SHOW = 4                                   # measures drawn
K, LAM, TAU, SEED = 8, 0.0, 1.0, 3
INK, MUTED, FAINT = "#191919", "#666666", "#e3e3e3"
CARD, CARD_EDGE = "#f7f7f8", "#e2e2e6"
SKEL, THEME_REST = "#191919", "#bdbdbd"
DP_C, EX_C = "#257de0", "#f47230"          # reference palette, slots 1 and 2
OUT = config.FIGURES_DIR / "graphical_abstract.png"


def _roll(fig, rect, evs, color, theme=None, skeleton_color=None):
    ax = fig.add_axes(rect)
    ax.set_zorder(5)                       # above the card backgrounds
    T = SHOW * Q
    for start, dur, p in theme or []:
        if p is not None and start < T:
            ax.add_patch(Rectangle((start, p - 0.42), min(dur, T - start) - 0.15, 0.84, color=FAINT, lw=0))
    for start, dur, p in evs:
        if p is None or start >= T:
            continue
        c = skeleton_color if skeleton_color and start % (Q // 2) == 0 else color
        ax.add_patch(Rectangle((start, p - 0.42), min(dur, T - start) - 0.15, 0.84, color=c, lw=0))
    for b in range(0, T + 1, Q):
        ax.axvline(b, color="#c8c8c8", lw=0.8)
    ax.set_xlim(-0.5, T + 0.5)
    ax.set_ylim(57, 73)
    ax.axis("off")
    return ax


def _card(fig, x, w, title):
    fig.add_artist(FancyBboxPatch((x, 0.05), w, 0.75, boxstyle="round,pad=0,rounding_size=0.012",
                                  transform=fig.transFigure, facecolor=CARD, edgecolor=CARD_EDGE, lw=1))
    fig.text(x + 0.018, 0.755, title, fontsize=13, weight="bold", color=INK, va="top")


def _arrow(fig, x0, x1, y=0.43):
    fig.add_artist(FancyArrowPatch((x0, y), (x1, y), transform=fig.transFigure, arrowstyle="-|>",
                                   mutation_scale=18, lw=2, color="#9a9a9a"))


def _summary() -> dict[str, dict]:
    with open(config.RESULTS_DIR / "e6_summary.csv", encoding="utf-8") as fh:
        return {r["method"]: r for r in csv.DictReader(fh)}


def main() -> int:
    theme = twinkle()
    prob = Problem(theme, Tables.load(), Config(K=K, lam=LAM))
    dp = prob.decode(solve_dp(prob).states)
    ex = prob.decode(ExactSampler(prob, TAU).sample(1, seed=SEED)[0].states)
    th = theme_events(theme)
    s = _summary()
    dur = {k: float(s[k]["n_durations_mean"]) for k in ("dp", "tau1", "theme")}

    fig = plt.figure(figsize=(14, 6))
    fig.text(0.02, 0.94, "Melodic variation as exact optimization", fontsize=19, weight="bold", color=INK, va="top")
    fig.text(0.02, 0.875, "The best-scoring variation is found exactly, but it is monotonous; "
             "sampling on the same model brings the variety back.", fontsize=11.5, color=MUTED, va="top")

    # 1 theme
    x1, w1 = 0.02, 0.27
    _card(fig, x1, w1, "1  The theme")
    _roll(fig, [x1 + 0.02, 0.27, w1 - 0.04, 0.40], th, THEME_REST, skeleton_color=SKEL)
    fig.text(x1 + 0.018, 0.2, "Twinkle Twinkle (Mozart K. 265),\nfirst 4 of 12 measures", fontsize=9.5,
             color=MUTED, va="top", linespacing=1.4)
    fig.text(x1 + 0.018, 0.12, "■", fontsize=11, color=SKEL, va="top")
    fig.text(x1 + 0.04, 0.12, "beats 1 and 3: kept", fontsize=9.5, color=INK, va="top")
    fig.text(x1 + 0.155, 0.12, "■", fontsize=11, color=THEME_REST, va="top")
    fig.text(x1 + 0.177, 0.12, "the rest: decided", fontsize=9.5, color=INK, va="top")

    # 2 optimization
    x2, w2 = 0.34, 0.26
    _arrow(fig, x1 + w1 + 0.006, x2 - 0.006)
    _card(fig, x2, w2, "2  The optimization")
    cx = x2 + w2 / 2
    fig.text(cx, 0.645, r"$\max\;\; M + R + \lambda E$", fontsize=21, color=INK, ha="center", va="top")
    fig.text(cx, 0.535, "melodic + rhythmic typicality + fidelity", fontsize=9.5, color=MUTED, ha="center",
             va="top")
    fig.text(cx, 0.49, "subject to", fontsize=8.5, color=MUTED, ha="center", va="top")
    chips = ["skeleton fixed", "K notes / measure", "max. leap"]
    cw, gap = 0.079, 0.005
    x = cx - (3 * cw + 2 * gap) / 2
    for c in chips:
        fig.add_artist(FancyBboxPatch((x, 0.395), cw, 0.05, boxstyle="round,pad=0,rounding_size=0.02",
                                      transform=fig.transFigure, facecolor="#ffffff", edgecolor="#cfcfd4", lw=1))
        fig.text(x + cw / 2, 0.42, c, fontsize=8, color=INK, ha="center", va="center")
        x += cw + gap
    fig.text(cx, 0.31, "Counter DP  =  ILP", fontsize=13, weight="bold", color=INK, ha="center", va="top")
    fig.text(cx, 0.25, "same optimum in all 560 test cases", fontsize=9.5, color=MUTED, ha="center", va="top")
    fig.text(cx, 0.185, "12×", fontsize=19, weight="bold", color=DP_C, ha="center", va="top")
    fig.text(cx, 0.115, "faster: dynamic programming\nvs. the ILP solver", fontsize=9, color=MUTED,
             ha="center", va="top", linespacing=1.3)

    # 3 result
    x3, w3 = 0.65, 0.33
    _arrow(fig, x2 + w2 + 0.006, x3 - 0.006)
    _card(fig, x3, w3, "3  The result")
    rw = 0.205
    for y, label, mel, color, value, unit in (
            (0.46, "Optimum (counter DP)", dp, DP_C, dur["dp"], "note value"),
            (0.15, "Exact sample (τ = 1)", ex, EX_C, dur["tau1"], "note values")):
        fig.text(x3 + 0.018, y + 0.215, label, fontsize=10.5, weight="bold", color=INK, va="bottom")
        _roll(fig, [x3 + 0.015, y, rw, 0.2], melody_events(mel), color, theme=th)
        fig.text(x3 + rw + 0.03, y + 0.105, f"{value:.1f}", fontsize=24, weight="bold", color=color, va="bottom")
        fig.text(x3 + rw + 0.03, y + 0.09, f"{unit}\nper melody\n(mean, 40 themes)", fontsize=8.5, color=MUTED,
                 va="top", linespacing=1.3)
    fig.text(x3 + 0.018, 0.1, f"The themes themselves: {dur['theme']:.2f} note values on average",
             fontsize=9, color=MUTED, va="top")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=220, facecolor="#ffffff")
    plt.close(fig)
    print(f"-> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
