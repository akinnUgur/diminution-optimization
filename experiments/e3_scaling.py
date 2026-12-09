"""E3 - scaling: counter DP vs ILP as the problem grows.

K = 8, lambda = 0, the first --themes themes of the main set that are at least 16
measures long (themes.json keeps up to 16 measures). Two sweeps around the base
case (8 measures, pad 2), each with the constraint sets G1, G1+G2, G1+G2+G3 (defaults: big
leap > 4 semitones, <= 2 per measure, <= 2 rests per measure) and "tight" (G1+G2+G3 with
big leap > 2 semitones, <= 1 per measure, <= 1 rest per measure):
    length   2, 4, 8, 16 measures (pad 2)
    pad      2, 4, 6 (8 measures): pitch range = theme range +- pad scale notes, |P| grows

Per case:
    dp:   median wall / mean CPU time over --repeats runs, extended states |S|(K+1)(..)(..)
    ilp:  the same; a run longer than --slow seconds is not repeated (n_runs says how many
          runs the times are over); a run is stopped after --time-limit seconds
          (status time_limit). Also variables, constraints, branch-and-bound nodes.
    lp:   the LP relaxation (GLOP): bound, integrality gap (J_lp - J_ilp) / |J_ilp| and the
          share of fractional x variables. With only local constraints the LP is
          integral (formulation 5.3); the gap shows how much G1-G3 break that.
DP = ILP is checked in every case.

Timing protocol as in E2 (src/timing.py): one case at a time, nothing else running,
the process opts out of Windows power throttling. Do not run with other jobs.

Outputs
    results/e3_scaling.csv    one row per (theme, sweep, value, constraint set, method)
    results/e3_summary.csv    medians over themes
    results/e3_table.md       the paper table
    figures/e3_scaling.png    time against length and pad (log scale), and against state count

    python -m experiments.e3_scaling [--themes 10] [--repeats 5] [--time-limit 300] [--slow 10]
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
import time
from pathlib import Path

import numpy as np

from src import config
from src.data import Theme, load_themes
from src import backend as B
from src.tables import Tables          # type hints; the event model uses its subclass EventTables
from src.timing import steady_process, timed

K, LAM = 8, 0.0
LENGTHS = (2, 4, 8, 16)
PADS = (2, 4, 6)
SETS = {"G1": {}, "G1+G2": {"G2": True}, "G1+G2+G3": {"G2": True, "G3": True},
        "tight": {"G2": True, "big_leap": 2, "max_big_leaps": 1, "G3": True, "max_rests": 1}}
TOL = 1e-6

C_SET = {"G1": "#257de0", "G1+G2": "#f47230", "G1+G2+G3": "#2a9d63", "tight": "#8a4fc4"}
INK, INK2 = "#191919", "#666666"


def cases() -> list[tuple[str, int, int, str]]:
    """(sweep, measures, pad, constraint set); the base case (8, 2) belongs to both sweeps."""
    out = [("length", L, 2, g) for L in LENGTHS for g in SETS]
    out += [("pad", 8, p, g) for p in PADS if p != 2 for g in SETS]
    return out


def long_themes(n: int) -> list[Theme]:
    return [t for t in load_themes("essen_test", max_measures=None) if t.n_measures >= max(LENGTHS)][:n]


def timed_adaptive(fn, repeats: int, slow: float):
    """Like timed(), but a first run longer than `slow` seconds is not repeated."""
    c0, w0 = time.process_time(), time.perf_counter()
    first = fn()
    wall, cpu = [time.perf_counter() - w0], [time.process_time() - c0]
    if wall[0] < slow:
        for _ in range(repeats - 1):
            c0, w0 = time.process_time(), time.perf_counter()
            fn()
            wall.append(time.perf_counter() - w0)
            cpu.append(time.process_time() - c0)
    return first, (statistics.median(wall), statistics.fmean(cpu), len(wall))


def run_case(theme: Theme, sweep: str, measures: int, pad: int, cset: str, repeats: int,
             time_limit: float, slow: float, tab: Tables) -> list[dict]:
    th = theme.truncate(measures)
    cfg = B.Config(K=K, lam=LAM, pad=pad, **SETS[cset])
    prob = B.Problem(th, tab, cfg)
    base = {"theme": theme.id, "sweep": sweep, "measures": measures, "pad": pad, "constraints": cset,
            "n_pitches": prob.nP, "n_states": prob.S, "T": prob.T}
    if not prob.g1_valid():
        return [{**base, "method": "dp", "status": "skipped: G1 invalid"}]

    dp, (dw, dc) = timed(lambda: B.solve_dp(prob), repeats)
    ilp, (iw, ic, n_runs) = timed_adaptive(lambda: B.solve_ilp(prob, time_limit_s=time_limit), repeats, slow)
    lp = B.solve_ilp(prob, relax=True)

    problems = []
    if dp.feasible != ilp.feasible and ilp.status != "time_limit":
        problems.append("feasibility differs")
    if dp.feasible and ilp.status == "optimal" and abs(dp.score - ilp.score) > TOL:
        problems.append(f"dp != ilp ({dp.score - ilp.score:.3g})")
    gap = (lp.score - dp.score) / abs(dp.score) if dp.feasible and np.isfinite(lp.score) else float("nan")
    rows = [
        {**base, "method": "dp", "status": dp.status, "score": round(dp.score, 6),
         "time_wall_s": round(dw, 5), "time_cpu_s": round(dc, 5), "n_runs": repeats,
         "extended_states": dp.extra.get("extended_states"), "problems": "; ".join(problems)},
        {**base, "method": "ilp", "status": ilp.status, "score": round(ilp.score, 6),
         "time_wall_s": round(iw, 5), "time_cpu_s": round(ic, 5), "n_runs": n_runs,
         "ilp_vars": ilp.extra.get("n_vars"), "ilp_constraints": ilp.extra.get("n_constraints"),
         "nodes": ilp.extra.get("nodes"), "ilp_build_s": round(ilp.extra.get("build_time", float("nan")), 4),
         "lp_bound": round(lp.score, 6), "lp_gap_pct": round(100 * gap, 4),
         "lp_fractional": round(lp.extra.get("fractional", float("nan")), 4),
         "lp_time_s": round(lp.time, 4), "problems": "; ".join(problems)},
    ]
    return rows


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for sweep, measures, pad, cset in cases():
        for m in ("dp", "ilp"):
            sub = [r for r in rows if (r["sweep"], r["measures"], r["pad"], r["constraints"], r["method"])
                   == (sweep, measures, pad, cset, m) and "time_wall_s" in r]
            if not sub:
                continue

            def col(k):
                return np.array([r[k] for r in sub if r.get(k) not in (None, "")], dtype=float)

            s = {"sweep": sweep, "measures": measures, "pad": pad, "constraints": cset, "method": m,
                 "n": len(sub), "wall_median": round(float(np.median(col("time_wall_s"))), 4),
                 "wall_max": round(float(col("time_wall_s").max()), 4),
                 "cpu_median": round(float(np.median(col("time_cpu_s"))), 4),
                 "n_states_mean": round(float(col("n_states").mean()), 1),
                 "n_pitches_mean": round(float(col("n_pitches").mean()), 1),
                 "time_limit_hits": sum(r["status"] == "time_limit" for r in sub)}
            if m == "dp":
                s["extended_states_mean"] = round(float(col("extended_states").mean()), 1)
            else:
                s["lp_fractional_cases"] = sum(1 for r in sub if (r.get("lp_fractional") or 0) > 0)
                for k in ("ilp_vars", "nodes", "lp_gap_pct", "lp_fractional", "ilp_build_s"):
                    v = col(k)
                    s[f"{k}_median"] = round(float(np.median(v)), 4) if len(v) else ""
                    s[f"{k}_max"] = round(float(v.max()), 4) if len(v) else ""
            out.append(s)
    return out


def table_md(summary: list[dict], n_themes: int, repeats: int, time_limit: float, slow: float,
             steady: str) -> str:
    def get(sweep, measures, pad, cset, m, k):
        r = next((s for s in summary if (s["sweep"], s["measures"], s["pad"], s["constraints"], s["method"])
                  == (sweep, measures, pad, cset, m)), None)
        return None if r is None or r.get(k, "") == "" else r[k]

    def fmt(v, d=3):
        return "–" if v is None else (f"{v:.{d}f}" if isinstance(v, float) else str(v))

    lines = [f"# E3 - scaling (K = {K}, λ = {LAM:g}, {n_themes} themes of ≥ 16 measures)", "",
             f"Medians over themes. Times: median wall of {repeats} runs (ILP: runs over {slow:g} s are not "
             f"repeated), ILP time limit {time_limit:g} s. ext. states = counter DP state space; "
             "LP gap = (J_LP − J_ILP)/|J_ILP| of the LP relaxation; fractional = share of fractional x in the LP "
             "optimum; nodes = SCIP branch-and-bound nodes; model build = Python time to create the ILP before "
             "SCIP starts.", ""]
    if B.current() == "event":
        lines += ["Event model: G3 counts rest events (a rest of any length counts once), not rest ticks, so "
                  "\"tight\" is looser than in the grid model's table; ext. states = event-lattice boundary "
                  "nodes × counters.", ""]
    head = ("| constraints | " + "{} | DP time s | ILP time s | of which model build s | ILP / DP | ext. states | "
            "ILP vars | nodes (max) | LP gap % (max) | themes with fractional LP | ILP time-limit hits |")
    sep = "|---|---|---|---|---|---|---|---|---|---|---|---|"
    for sweep, label, values in (("length", "measures", LENGTHS), ("pad", r"pad (\|P\|)", PADS)):
        lines += [f"## {'Length (pad 2)' if sweep == 'length' else 'Pitch range (8 measures)'}", "",
                  head.format(label), sep]
        for cset in SETS:
            for v in values:
                measures, pad = (v, 2) if sweep == "length" else (8, v)
                sw = sweep if not (measures == 8 and pad == 2) else "length"
                dpt, ilt = get(sw, measures, pad, cset, "dp", "wall_median"), get(sw, measures, pad, cset, "ilp", "wall_median")
                ratio = None if not dpt or ilt is None else ilt / dpt
                vlabel = str(v) if sweep == "length" else f"{v} ({fmt(get(sw, measures, pad, cset, 'dp', 'n_pitches_mean'), 1)})"
                n = get(sw, measures, pad, cset, "ilp", "n")
                lines.append(f"| {cset} | {vlabel} | {fmt(dpt)} | {fmt(ilt)} | "
                             f"{fmt(get(sw, measures, pad, cset, 'ilp', 'ilp_build_s_median'))} | {fmt(ratio, 1)} | "
                             f"{fmt(get(sw, measures, pad, cset, 'dp', 'extended_states_mean'), 0)} | "
                             f"{fmt(get(sw, measures, pad, cset, 'ilp', 'ilp_vars_median'), 0)} | "
                             f"{fmt(get(sw, measures, pad, cset, 'ilp', 'nodes_max'), 0)} | "
                             f"{fmt(get(sw, measures, pad, cset, 'ilp', 'lp_gap_pct_max'), 3)} | "
                             f"{fmt(get(sw, measures, pad, cset, 'ilp', 'lp_fractional_cases'))}/{fmt(n)} | "
                             f"{fmt(get(sw, measures, pad, cset, 'ilp', 'time_limit_hits'))} |")
        lines.append("")
    lines += ["## Load check", "", f"Process: {steady}.", ""]
    return "\n".join(lines)


def figure(summary: list[dict], rows: list[dict], path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(13, 3.9))
    for ax, (sweep, values, xlabel) in zip(axes[:2], (("length", LENGTHS, "measures (pad 2)"),
                                                      ("pad", PADS, "pad (8 measures)"))):
        for cset in SETS:
            for m, ls, mk in (("dp", "-", "o"), ("ilp", "--", "s")):
                ys = []
                for v in values:
                    measures, pad = (v, 2) if sweep == "length" else (8, v)
                    sw = "length" if (measures == 8 and pad == 2) else sweep
                    r = next((s for s in summary if (s["sweep"], s["measures"], s["pad"], s["constraints"],
                                                     s["method"]) == (sw, measures, pad, cset, m)), None)
                    ys.append(np.nan if r is None else r["wall_median"])
                ax.plot(values, ys, ls=ls, marker=mk, ms=4, lw=1.8, color=C_SET[cset],
                        label=f"{'DP' if m == 'dp' else 'ILP'} {cset}")
        ax.set_yscale("log")
        ax.set_xticks(values, [str(v) for v in values])
        ax.set_xlabel(xlabel, fontsize=9)
        ax.set_ylabel("wall time, s (median over themes)", fontsize=8.5)
    # time against problem size, every case
    for cset in SETS:
        d = [r for r in rows if r["constraints"] == cset and r["method"] == "dp" and "time_wall_s" in r
             and r.get("extended_states")]
        axes[2].scatter([r["extended_states"] * r["T"] for r in d], [r["time_wall_s"] for r in d], s=10,
                        color=C_SET[cset], alpha=0.6, label=f"DP {cset}")
        i = [r for r in rows if r["constraints"] == cset and r["method"] == "ilp" and "time_wall_s" in r
             and r.get("ilp_vars")]
        axes[2].scatter([r["ilp_vars"] for r in i], [r["time_wall_s"] for r in i], s=10, marker="s",
                        facecolors="none", edgecolors=C_SET[cset], alpha=0.6, label=f"ILP {cset}")
    axes[2].set_xscale("log")
    axes[2].set_yscale("log")
    axes[2].set_xlabel("size: DP T·ext. states, ILP variables", fontsize=9)
    axes[2].set_ylabel("wall time, s", fontsize=8.5)
    for ax, title in zip(axes, ("length", "pitch range", "every case")):
        ax.set_title(title, fontsize=9.5, loc="left")
        ax.grid(color="#e6e6e6", lw=0.6, zorder=0, which="both")
        ax.tick_params(colors=INK2, labelsize=8)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, loc="lower center", ncol=6, fontsize=7.5, frameon=False)
    fig.suptitle(f"E3: scaling of the counter DP and the ILP (K={K}, λ={LAM:g})", fontsize=9.5, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    B.add_argument(ap)
    ap.add_argument("--themes", type=int, default=10)
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--time-limit", type=float, default=300.0)
    ap.add_argument("--slow", type=float, default=10.0, help="ILP runs longer than this are not repeated")
    args = ap.parse_args()
    B.use(args.model)

    steady = steady_process()
    print(steady, flush=True)
    themes = long_themes(args.themes)
    tab = B.load_tables()
    todo = [(th, *c) for c in cases() for th in themes]
    rows: list[dict] = []
    t0 = time.perf_counter()
    for i, (th, sweep, measures, pad, cset) in enumerate(todo, 1):
        rows += run_case(th, sweep, measures, pad, cset, args.repeats, args.time_limit, args.slow, tab)
        last = rows[-1]
        print(f"[{i}/{len(todo)}] {time.perf_counter() - t0:.0f}s  {sweep} L={measures} pad={pad} {cset} "
              f"{th.id}: ilp {last.get('time_wall_s')}s {last.get('status')}", flush=True)
    summary = summarize(rows)
    R = B.results_dir()
    write_csv(R / "e3_scaling.csv", rows)
    write_csv(R / "e3_summary.csv", summary)
    md = table_md(summary, len(themes), args.repeats, args.time_limit, args.slow, steady)
    (R / "e3_table.md").write_text(md, encoding="utf-8", newline="\n")
    figure(summary, rows, B.figures_dir() / "e3_scaling.png")
    print(md)
    bad = [r for r in rows if r.get("problems")]
    for r in bad:
        print("ERR", r["theme"], r["sweep"], r["measures"], r["pad"], r["constraints"], r["problems"])
    print(f"{len(rows) - len(bad)}/{len(rows)} rows OK ({time.perf_counter() - t0:.0f}s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
