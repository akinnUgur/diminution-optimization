"""E1 - lambda sweep: fidelity to the theme vs musicality.

Counter DP (G1, K = 8) on every theme of the main set for each lambda.
Per solution (spec section 7):
    melody_sim    Melody(variation, theme) on full melodies (onset pitches)
    musicality    mean log-probability per pitch transition
    match_rate    E / max E: share of the ticks E counts on which the variation sounds the theme's pitch
Diagnostics (not in the spec, to explain the curves):
    melody_sim_merged  Melody after merging consecutive repeated pitches in both melodies
Variety (metrics.variety; the summary's "theme" row gives the themes' own values):
    n_durations        distinct note durations
    rhythm_patterns    distinct onset patterns per measure (1/8 = one rhythm for all 8 measures)
    big_leap_share     share of intervals > 4 semitones
    mean_interval      mean |interval|, semitones
    repeat_share       share of pitch transitions that repeat the previous pitch

Two definitions of E (spec 3.3), chosen with --match:
    onset     (default, v2) theme notes starting on weak beats
    sounding  (v1, ablation) every weak-beat tick where the theme sounds

Outputs (--match onset)                     (--match sounding)
    results/e1_lambda.csv                   results/e1_v1/e1_lambda.csv     one row per (theme, lambda)
    results/e1_summary.csv                  results/e1_v1/e1_summary.csv    mean and std per lambda + themes
    figures/e1_tradeoff.png                 figures/e1_v1_tradeoff.png      musicality vs Melody (main figure)
    figures/e1_metrics.png                  figures/e1_v1_metrics.png       every metric against lambda
    out/e1/*.mid                            out/e1_v1/*.mid                 with --midi (git-ignored)
    results/e1_v1_vs_v2.csv   both summaries side by side, written whenever both exist

    python -m experiments.e1_lambda [--match onset|sounding] [--K 8] [--workers N] [--midi] [--example ID]
"""

from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from src import config, metrics
from src.data import Theme, load_themes
from src import backend as B
from src.tables import Tables          # type hints; the event model uses its subclass EventTables

LAMBDAS = (-3, -2, -1, -0.5, 0, 0.5, 1, 2, 3)
TOL = 1e-6
METRICS = ("melody_sim", "melody_sim_merged", "musicality", "match_rate") + metrics.VARIETY

C_MAIN, C_ALT, C_REF = "#257de0", "#f47230", "#8c8c8c"
INK, INK2 = "#191919", "#666666"


def merge_repeats(pitches: list[int]) -> list[int]:
    return [p for i, p in enumerate(pitches) if i == 0 or p != pitches[i - 1]]


def repeat_share(pitches: list[int]) -> float:
    if len(pitches) < 2:
        return float("nan")
    return sum(a == b for a, b in zip(pitches, pitches[1:])) / (len(pitches) - 1)


def evaluate(mel, theme: Theme, tab: Tables, match: str = "onset") -> dict:
    var, th = metrics.onset_pitches(mel), theme.pitches()
    return {"melody_sim": metrics.melody_similarity(var, th),
            "melody_sim_merged": metrics.melody_similarity(merge_repeats(var), merge_repeats(th)),
            "musicality": metrics.musicality(mel, tab, theme.mode),
            "match_rate": metrics.match_rate(mel, theme, match=match),
            **metrics.variety(mel)}


def theme_reference(theme: Theme, tab: Tables) -> dict:
    """The theme's own values: musicality under the same tables and the variety metrics."""
    mel = metrics.theme_melody(theme)
    return {"musicality": metrics.musicality(mel, tab, theme.mode), **metrics.variety(mel)}


def run_theme(theme: Theme, K: int, lambdas=LAMBDAS, tab: Tables | None = None,
              match: str = "onset") -> list[dict]:
    tab = tab or B.load_tables()
    rows = []
    for lam in lambdas:
        cfg = B.Config(K=K, lam=lam, match=match)
        prob = B.Problem(theme, tab, cfg)
        row = {"theme": theme.id, "mode": theme.mode, "measures": theme.n_measures, "lam": lam}
        if not prob.g1_valid():
            rows.append({**row, "problems": "G1 invalid for this K"})
            continue
        sol = B.solve_dp(prob)
        mel = prob.decode(sol.states)
        obj = metrics.objective(mel, theme, tab, cfg)
        problems = []
        if err := metrics.check_constraints(mel, theme, cfg):
            problems.append(err[0])
        if abs(obj["J"] - sol.score) > TOL:
            problems.append("score mismatch")
        rows.append({**row, **{k: round(v, 6) for k, v in evaluate(mel, theme, tab, match).items()},
                     **{k: round(v, 6) for k, v in obj.items()},
                     "time": round(sol.time, 4), "problems": "; ".join(problems)})
    return rows


def _job(i: int, K: int, match: str) -> list[dict]:
    return run_theme(load_themes("essen_test")[i], K, match=match)


def _std(v: np.ndarray) -> float:
    v = v[~np.isnan(v)]
    return float(np.std(v, ddof=1)) if len(v) > 1 else float("nan")


def summarize(rows: list[dict], refs: list[dict], lambdas=LAMBDAS) -> list[dict]:
    out = []
    for lam in lambdas:
        sub = [r for r in rows if r["lam"] == lam and "melody_sim" in r]
        s = {"lam": lam, "n": len(sub)}
        for m in METRICS + ("E",):
            v = np.array([r[m] for r in sub], dtype=float)
            s[f"{m}_mean"], s[f"{m}_std"] = round(np.nanmean(v), 4), round(_std(v), 4)
        out.append(s)
    ref = {"lam": "theme", "n": len(refs)}
    for m in METRICS + ("E",):
        v = np.array([r.get(m, np.nan) for r in refs], dtype=float)
        ok = not np.all(np.isnan(v))
        ref[f"{m}_mean"] = round(np.nanmean(v), 4) if ok else ""
        ref[f"{m}_std"] = round(_std(v), 4) if ok else ""
    out.append(ref)
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def midi_dir(v1: bool) -> Path:
    base = config.ROOT / "out" if B.current() == "grid" else config.ROOT / "out" / "event"
    return base / ("e1_v1" if v1 else "e1")


def v1_dir() -> Path:
    return B.results_dir() / "e1_v1"


def compare_versions(v1: list[dict], v2: list[dict]) -> list[dict]:
    """Side-by-side mean and std per lambda: v1 = first definition of E, v2 = current one."""
    by_lam = {str(r["lam"]): r for r in v1}
    out = []
    for r2 in v2:
        r1 = by_lam.get(str(r2["lam"]), {})
        row = {"lam": r2["lam"]}
        for m in ("melody_sim", "melody_sim_merged", "repeat_share", "musicality", "match_rate"):
            for stat in ("mean", "std"):
                row[f"{m}_{stat}_v1"] = r1.get(f"{m}_{stat}", "")
                row[f"{m}_{stat}_v2"] = r2.get(f"{m}_{stat}", "")
        out.append(row)
    return out


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        if r["lam"] != "theme":
            r["lam"] = f"{float(r['lam']):g}"
    return rows


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------


def _style(ax):
    ax.grid(color="#e6e6e6", lw=0.6, zorder=0)
    ax.tick_params(colors=INK2, labelsize=8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#b0b0b0")


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def tradeoff_figure(summary: list[dict], K: int, path: Path) -> Path:
    plt = _plt()
    lam_rows = [s for s in summary if s["lam"] != "theme"]
    ref = next(s for s in summary if s["lam"] == "theme")
    x = np.array([s["musicality_mean"] for s in lam_rows])
    y = np.array([s["melody_sim_mean"] for s in lam_rows])
    xe = np.array([s["musicality_std"] for s in lam_rows])
    ye = np.array([s["melody_sim_std"] for s in lam_rows])

    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    ax.errorbar(x, y, xerr=xe, yerr=ye, fmt="none", ecolor="#c9c9c9", elinewidth=1, zorder=2)
    ax.plot(x, y, color=C_MAIN, lw=2, zorder=3)
    ax.scatter(x, y, s=40, color=C_MAIN, edgecolors="white", linewidths=1.5, zorder=4)
    # neighbouring points closer than 8% of the axis spans share one label
    sx, sy = (np.ptp(x) or 1.0), (np.ptp(y) or 1.0)
    groups: list[list[int]] = []
    for i in range(len(lam_rows)):
        j = groups[-1][-1] if groups else None
        if j is not None and np.hypot((x[i] - x[j]) / sx, (y[i] - y[j]) / sy) < 0.08:
            groups[-1].append(i)
        else:
            groups.append([i])
    for g in groups:
        lams = [f"{lam_rows[i]['lam']:g}" for i in g]
        text = "λ = " + (lams[0] if len(g) == 1 else f"{lams[0]} … {lams[-1]}")
        xi, yi = np.mean(x[g]), np.mean(y[g])
        below = lam_rows[g[0]]["lam"] < 0
        ax.annotate(text, (xi, yi), xytext=(0, -16) if below else (6, 6), textcoords="offset points",
                    fontsize=8, color=INK, ha="center" if below else "left")
    ax.axvline(ref["musicality_mean"], color=C_REF, lw=1, ls="--", zorder=1)
    ax.text(ref["musicality_mean"], ax.get_ylim()[1], " themes' own musicality", fontsize=7.5,
            color=INK2, va="top", ha="left")
    ax.set_xlabel("musicality: mean log-probability per transition (higher = more typical)", fontsize=8.5)
    ax.set_ylabel("Melody(variation, theme)", fontsize=9)
    ax.set_title(f"E1: λ trade-off, counter DP (K={K}), 40 themes, mean ± std", fontsize=9.5, loc="left")
    _style(ax)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


MATCH_TITLE = {"onset": "match rate (theme onsets on weak beats)",
               "sounding": "match rate (weak-beat ticks, v1)"}


def metrics_figure(summary: list[dict], K: int, path: Path, match: str = "onset") -> Path:
    plt = _plt()
    lam_rows = [s for s in summary if s["lam"] != "theme"]
    ref = next(s for s in summary if s["lam"] == "theme")
    lam = np.array([s["lam"] for s in lam_rows], dtype=float)

    panels = [
        ("Melody(variation, theme)", [("melody_sim", "as specified", C_MAIN),
                                      ("melody_sim_merged", "repeats merged (diagnostic)", C_ALT)], None),
        ("musicality (log-prob / transition)", [("musicality", "variation", C_MAIN)], "musicality"),
        (MATCH_TITLE[match], [("match_rate", "variation", C_MAIN)], None),
        ("repeated-pitch transitions", [("repeat_share", "variation", C_MAIN)], "repeat_share"),
        ("distinct note durations", [("n_durations", "variation", C_MAIN)], "n_durations"),
        ("distinct rhythms per measure", [("rhythm_patterns", "variation", C_MAIN)], "rhythm_patterns"),
        ("leaps > 4 semitones (share)", [("big_leap_share", "variation", C_MAIN)], "big_leap_share"),
        ("mean |interval|, semitones", [("mean_interval", "variation", C_MAIN)], "mean_interval"),
    ]
    fig, axes = plt.subplots(2, 4, figsize=(13, 6.2))
    for ax, (title, series, ref_key) in zip(axes.flat, panels):
        for key, label, color in series:
            m = np.array([s[f"{key}_mean"] for s in lam_rows])
            sd = np.array([s[f"{key}_std"] for s in lam_rows])
            ax.fill_between(lam, m - sd, m + sd, color=color, alpha=0.15, lw=0, zorder=2)
            ax.plot(lam, m, color=color, lw=2, marker="o", ms=4, label=label, zorder=3)
        if ref_key:
            ax.axhline(ref[f"{ref_key}_mean"], color=C_REF, lw=1, ls="--", label="themes", zorder=1)
        if len(series) > 1 or ref_key:
            ax.legend(fontsize=7, frameon=False, loc="best")
        ax.set_title(title, fontsize=9, loc="left")
        ax.set_xlabel("λ", fontsize=9)
        ax.set_xticks(LAMBDAS if len(lam) == len(LAMBDAS) else lam, [f"{v:g}" for v in lam], fontsize=7)
        _style(ax)
    fig.suptitle(f"E1: metrics against λ, counter DP (K={K}), mean ± std over 40 themes",
                 fontsize=9.5, x=0.01, ha="left")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def write_example_midis(theme: Theme, K: int, out_dir: Path, match: str = "onset") -> None:
    from src.render import write_midi, write_theme_midi

    tab = B.load_tables()
    safe = theme.id.replace("/", "_")
    write_theme_midi(theme, out_dir / f"{safe}_theme.mid")
    for lam in LAMBDAS:
        prob = B.Problem(theme, tab, B.Config(K=K, lam=lam, match=match))
        mel = prob.decode(B.solve_dp(prob).states)
        write_midi(mel, theme, out_dir / f"{safe}_lam{lam:g}.mid", accompaniment=True)


# ---------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    B.add_argument(ap)
    ap.add_argument("--K", type=int, default=8)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--match", choices=("onset", "sounding"), default="onset",
                    help="definition of E: onset (current) or sounding (v1, ablation)")
    ap.add_argument("--midi", action="store_true", help="write example MIDIs to out/e1[_v1]/")
    ap.add_argument("--example", default=None, help="theme id for --midi (default: first test theme)")
    args = ap.parse_args()
    B.use(args.model)
    K, match = args.K, args.match

    themes = load_themes("essen_test")
    tab = B.load_tables()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        n = len(themes)
        rows = [r for rs in ex.map(_job, range(n), [K] * n, [match] * n) for r in rs]
    refs = [theme_reference(t, tab) for t in themes]
    summary = summarize(rows, refs)

    v1 = match == "sounding"
    R = v1_dir() if v1 else B.results_dir()
    F, fig = B.figures_dir(), "e1_v1_" if v1 else "e1_"
    write_csv(R / "e1_lambda.csv", rows)
    write_csv(R / "e1_summary.csv", summary)
    v1_sum, v2_sum = v1_dir() / "e1_summary.csv", B.results_dir() / "e1_summary.csv"
    if v1_sum.exists() and v2_sum.exists():
        write_csv(B.results_dir() / "e1_v1_vs_v2.csv", compare_versions(_read_csv(v1_sum), _read_csv(v2_sum)))
    tradeoff_figure(summary, K, F / f"{fig}tradeoff.png")
    metrics_figure(summary, K, F / f"{fig}metrics.png", match)
    if args.midi:
        ex_theme = next(t for t in themes if t.id == args.example) if args.example else themes[0]
        write_example_midis(ex_theme, K, midi_dir(v1), match)

    print(f"{'lam':>6} " + " ".join(f"{m:>18}" for m in METRICS))
    for s in summary:
        print(f"{s['lam']!s:>6} " + " ".join(
            f"{s[f'{m}_mean']:>9} ±{s[f'{m}_std']:<7}" if s[f"{m}_mean"] != "" else f"{'':>18}" for m in METRICS))
    bad = [r for r in rows if r["problems"]]
    for r in bad:
        print("ERR", r["theme"], r["lam"], r["problems"])
    print(f"{len(rows) - len(bad)}/{len(rows)} solutions OK -> {R / 'e1_lambda.csv'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
