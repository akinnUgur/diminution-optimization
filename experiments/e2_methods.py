"""E2 - method comparison: objective value, optimality gap, variety and time.

Every method on every theme of the main set, K in {4, 8, 12, 16}, lambda in {0, -1}
(G1 only, current definition of E = theme onsets on weak beats; every row records it):
    dp                   counter DP (exact optimum)
    ilp                  OR-Tools / SCIP (exact optimum)
    greedy               best step score among completable states, left to right
    uniform_mean/best    100 uniform random completable melodies: mean and best
    localnorm_mean/best  100 melodies from the locally normalised sampler (approximate;
                         "Markov sampling" in the first drafts): at every tick
                         probability ~ exp(step score) among the completable states
    exact_mean/best      100 exact samples from p(x) ~ exp(J(x)) over the valid melodies
                         (src/sampling.py, tau = 1)
The baselines use the backward reachability table, so every output is valid; its
time is included in theirs. The exact sampler's time includes its forward pass. Every
output (all 100 samples too) goes through the independent constraint and score checkers.

Optimality gap
    gap_pct      (J_dp - J_method) / |J_dp| * 100           (0 = optimal; J is negative)
    gap_abs      (J_dp - J_method) / number of measures     (log-probability units per measure)

Variety (metrics.variety) and Melody(variation, theme) per method: of its melody, of the
best sample (*_best) or the mean over the 100 samples (*_mean). Rows with method "theme"
hold the themes' own values.

Time, over --repeats runs (spec: 5) of the whole method, one case at a time (src/timing.py):
    time_wall_s  median wall-clock time
    time_cpu_s   mean CPU time of this process
Run E2 with nothing else running. The process opts out of Windows power throttling.
As a load check, the cases where greedy (whose work does not depend on how hard the
case is) took > 2x its median wall time are timed again at the end; the table lists
both passes. With --workers > 1 the cases run in parallel: faster, but the times are
then not comparable and must not go into the paper.

Problem size per case (grid model): n_states = |S| = 3|P|; extended_states = |S|(K+1), the counter
DP's state space (counter c1 = 0..K); ilp_vars = number of ILP variables.

Outputs
    results/e2_methods.csv   one row per (theme, K, lambda, method)
    results/e2_summary.csv   gap, time, size and variety statistics per (K, lambda, method)
    results/e2_table.md      the paper tables

    python -m experiments.e2_methods [--repeats 5] [--workers 1] [--themes N]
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
from src.timing import steady_process, timed

KS = (4, 8, 12, 16)
LAMBDAS = (0.0, -1.0)
N_SAMPLES = 100
TOL = 1e-6
METHODS = ("dp", "ilp", "greedy", "uniform_best", "uniform_mean", "localnorm_best", "localnorm_mean",
           "exact_best", "exact_mean")
LABELS = {"dp": "Counter DP", "ilp": "ILP (SCIP)", "greedy": "Greedy",
          "uniform_best": "Uniform random, best of 100", "uniform_mean": "Uniform random, mean of 100",
          "localnorm_best": "Locally normalised sampling (approx.), best of 100",
          "localnorm_mean": "Locally normalised sampling (approx.), mean of 100",
          "exact_best": "Exact sampling τ = 1, best of 100", "exact_mean": "Exact sampling τ = 1, mean of 100",
          "theme": "Theme"}
QUALITY = ("melody_sim",) + metrics.VARIETY
QUALITY_HEAD = {"melody_sim": "Melody", "n_durations": "durations", "rhythm_patterns": "rhythms / measure",
                "big_leap_share": "leaps > 4", "mean_interval": "mean abs. interval", "repeat_share": "repeats"}


def _check(prob: B.Problem, sol, cfg: B.Config) -> str:
    mel = prob.decode(sol.states)
    if err := metrics.check_constraints(mel, prob.theme, cfg):
        return f"{sol.method}: {err[0]}"
    if abs(metrics.objective(mel, prob.theme, prob.tables, cfg)["J"] - sol.score) > TOL:
        return f"{sol.method}: score mismatch"
    return ""


def quality(mel, theme: Theme) -> dict:
    return {"melody_sim": metrics.melody_similarity(metrics.onset_pitches(mel), theme.pitches()),
            **metrics.variety(mel)}


def mean_quality(mels, theme: Theme) -> dict:
    qs = [quality(m, theme) for m in mels]
    return {k: float(np.nanmean([q[k] for q in qs])) for k in QUALITY}


def theme_row(theme: Theme, K: int, lam: float) -> dict:
    q = quality(metrics.theme_melody(theme), theme)
    return {"theme": theme.id, "measures": theme.n_measures, "K": K, "lam": lam, "match": "onset",
            "method": "theme", **{k: round(v, 4) for k, v in q.items()}}


def run_case(theme: Theme, K: int, lam: float, repeats: int, tab: Tables | None = None) -> list[dict]:
    tab = tab or B.load_tables()
    cfg = B.Config(K=K, lam=lam)
    assert cfg.match == "onset"
    prob = B.Problem(theme, tab, cfg)
    base = {"theme": theme.id, "measures": theme.n_measures, "K": K, "lam": lam, "match": cfg.match}
    if not prob.g1_valid():
        return [{**base, "method": m, "status": "skipped: G1 invalid"} for m in METHODS]

    dp, t_dp = timed(lambda: B.solve_dp(prob), repeats)
    ilp, t_ilp = timed(lambda: B.solve_ilp(prob), repeats)
    gr, t_gr = timed(lambda: B.greedy(prob, B.reachability(prob)), repeats)

    def batch(kind):
        return lambda: B.sample(prob, kind, N_SAMPLES, R=B.reachability(prob))

    uni, t_uni = timed(batch("uniform"), repeats)
    loc, t_loc = timed(batch("local_norm"), repeats)
    exa, t_exa = timed(lambda: B.ExactSampler(prob, 1.0).sample(N_SAMPLES), repeats)

    problems = []
    for sol in [dp, ilp, gr, *uni, *loc, *exa]:
        if not sol.feasible:
            problems.append(f"{sol.method}: {sol.status}")
        elif p := _check(prob, sol, cfg):
            problems.append(p)
    if dp.feasible and ilp.feasible and abs(dp.score - ilp.score) > TOL:
        problems.append(f"dp != ilp ({dp.score - ilp.score:.3g})")
    if any(s.feasible and s.score > dp.score + TOL for s in [gr, *uni, *loc, *exa]):
        problems.append("a baseline beats the DP")
    problems = "; ".join(dict.fromkeys(problems))   # deduplicate, keep order

    def best(sols):
        return max(sols, key=lambda s: s.score)

    sols = {"dp": dp, "ilp": ilp, "greedy": gr, "uniform_best": best(uni), "localnorm_best": best(loc),
            "exact_best": best(exa)}
    batches = {"uniform_mean": uni, "localnorm_mean": loc, "exact_mean": exa}
    J = {m: s.score for m, s in sols.items()} | {m: float(np.mean([s.score for s in b])) for m, b in batches.items()}
    Q = {m: quality(prob.decode(s.states), theme) for m, s in sols.items()} | {
        m: mean_quality([prob.decode(s.states) for s in b], theme) for m, b in batches.items()}
    T = {"dp": t_dp, "ilp": t_ilp, "greedy": t_gr, "uniform_best": t_uni, "uniform_mean": t_uni,
         "localnorm_best": t_loc, "localnorm_mean": t_loc, "exact_best": t_exa, "exact_mean": t_exa}
    status = {"dp": dp.status, "ilp": ilp.status, "greedy": gr.status}
    size = {"n_states": prob.S, "extended_states": dp.extra.get("extended_states"),
            "ilp_vars": ilp.extra.get("n_vars")}
    rows = []
    for m in METHODS:
        rows.append({**base, "method": m, "status": status.get(m, "feasible"),
                     "score": round(J[m], 6),
                     "gap_pct": round(100 * (dp.score - J[m]) / abs(dp.score), 4),
                     "gap_abs": round((dp.score - J[m]) / theme.n_measures, 4),
                     **{k: round(v, 4) for k, v in Q[m].items()},
                     "time_wall_s": round(T[m][0], 5), "time_cpu_s": round(T[m][1], 5),
                     **size, "problems": problems})
    return rows


def _job(ti: int, K: int, lam: float, repeats: int) -> list[dict]:
    return run_case(load_themes("essen_test")[ti], K, lam, repeats)


def _sd(v):
    return round(float(v.std(ddof=1)), 3) if len(v) > 1 else ""


def summarize(rows: list[dict]) -> list[dict]:
    out = []
    for lam in LAMBDAS:
        for K in KS:
            for m in (*METHODS, "theme"):
                sub = [r for r in rows if r["K"] == K and r["lam"] == lam and r["method"] == m
                       and ("score" in r or m == "theme")]
                if not sub:
                    continue

                def col(key):
                    return np.array([r[key] for r in sub], dtype=float)

                s = {"lam": lam, "K": K, "method": m, "n": len(sub)}
                if m != "theme":
                    gap, ab, wall, cpu = col("gap_pct"), col("gap_abs"), col("time_wall_s"), col("time_cpu_s")
                    s |= {"gap_mean": round(gap.mean(), 3), "gap_std": _sd(gap), "gap_max": round(gap.max(), 3),
                          "gap_abs_mean": round(ab.mean(), 3), "gap_abs_std": _sd(ab),
                          "wall_median": round(float(np.median(wall)), 4), "wall_max": round(wall.max(), 4),
                          "cpu_median": round(float(np.median(cpu)), 4), "cpu_max": round(cpu.max(), 4),
                          "n_states_mean": round(col("n_states").mean(), 1),
                          "extended_states_mean": round(col("extended_states").mean(), 1),
                          "ilp_vars_mean": round(col("ilp_vars").mean(), 1)}
                for q in QUALITY:
                    v = col(q)
                    s[f"{q}_mean"], s[f"{q}_std"] = round(float(np.nanmean(v)), 3), _sd(v[~np.isnan(v)])
                out.append(s)
    return out


def load_outliers(rows: list[dict], factor: float = 2.0) -> list[tuple]:
    """Cases where greedy took > factor x its median wall time: a sign of machine load."""
    g = [r for r in rows if r["method"] == "greedy" and "time_wall_s" in r]
    if not g:
        return []
    med = float(np.median([r["time_wall_s"] for r in g]))
    return [(r["theme"], r["K"], r["lam"], round(r["time_wall_s"] / med, 1))
            for r in g if r["time_wall_s"] > factor * med]


def table_md(summary: list[dict], repeats: int, n_themes: int, outliers: list[tuple] | None = None,
             retimed: list[tuple] | None = None, steady: str = "") -> str:
    def cell(lam, K, m, key):
        r = next((s for s in summary if s["lam"] == lam and s["K"] == K and s["method"] == m), None)
        return None if r is None or r.get(key, "") == "" else r[key]

    head = ["| Method | " + " | ".join(f"K = {K}" for K in KS) + " |", "|---|" + "---|" * len(KS)]

    def gap_rows(lam, mean_key, std_key):
        out = []
        for m in METHODS:
            cells = []
            for K in KS:
                g, sd = cell(lam, K, m, mean_key), cell(lam, K, m, std_key)
                cells.append("–" if g is None else f"{g:.2f}" + ("" if sd is None else f" ± {sd:.2f}"))
            out.append(f"| {LABELS[m]} | " + " | ".join(cells) + " |")
        return out

    def time_rows(lam, key):
        out = []
        for m in ("dp", "ilp", "greedy", "uniform_best", "localnorm_best", "exact_best"):
            label = LABELS[m].replace(", best of 100", ", 100 samples")
            cells = ["–" if cell(lam, K, m, key) is None else f"{cell(lam, K, m, key):.3f}" for K in KS]
            out.append(f"| {label} | " + " | ".join(cells) + " |")
        return out

    def quality_rows(lam, K):
        out = ["| Method | " + " | ".join(QUALITY_HEAD[q] for q in QUALITY) + " |",
               "|---|" + "---|" * len(QUALITY)]
        for m in (*[x for x in METHODS if x != "ilp"], "theme"):
            vals = [cell(lam, K, m, f"{q}_mean") for q in QUALITY]
            label = f"**{LABELS[m]}**" if m == "theme" else LABELS[m]
            out.append(f"| {label} | " + " | ".join("–" if v is None else f"{v:.2f}" for v in vals) + " |")
        return out

    lines = [f"# E2 - method comparison ({n_themes} themes, G1, E = theme onsets on weak beats)", ""]
    for lam in LAMBDAS:
        lines += [f"## λ = {lam:g}", "",
                  "Optimality gap, % of |J_dp| (mean ± std over themes; 0 = optimal)", "", *head,
                  *gap_rows(lam, "gap_mean", "gap_std"), "",
                  "Absolute gap, (J_dp − J_method) per measure, log-probability units (mean ± std)", "",
                  *head, *gap_rows(lam, "gap_abs_mean", "gap_abs_std"), "",
                  "Variety and Melody(variation, theme) at K = 8 (mean over themes; ILP = DP up to ties). "
                  "durations = distinct note durations; rhythms / measure = distinct onset patterns / measures; "
                  "leaps > 4 = share of intervals > 4 semitones; repeats = share of repeated pitches", "",
                  *quality_rows(lam, 8), "",
                  f"Wall time per theme, s (median over themes of the median of {repeats} runs; "
                  "samplers: the whole batch of 100)", "", *head, *time_rows(lam, "wall_median"), "",
                  f"CPU time per theme, s (median over themes of the mean of {repeats} runs)", "",
                  *head, *time_rows(lam, "cpu_median"), ""]
    lines += ["## Problem size (mean over themes; the same for both λ)", "", *head]
    sizes = ((r"States \|S\| = 3·\|P\|", r"Counter DP extended states \|S\|·(K+1)") if B.current() == "grid" else
             (r"Event model: note starts \|P\| + boundaries \|P\|",
              r"Event DP extended states (boundary nodes × counters)"))
    for key, label in (("n_states_mean", sizes[0]),
                       ("extended_states_mean", sizes[1]),
                       ("ilp_vars_mean", "ILP variables")):
        vals = [cell(LAMBDAS[0], K, "dp", key) for K in KS]
        lines.append(f"| {label} | " + " | ".join("–" if v is None else f"{v:.0f}" for v in vals) + " |")
    lines.append("")
    if outliers is not None:
        def fmt(cases):
            return ", ".join(f"{t} K={K} λ={lam:g} ({x}x)" for t, K, lam, x in cases)

        lines += ["## Load check", ""]
        if steady:
            lines += [f"Process: {steady}.", ""]
        lines.append(f"Cases where greedy took more than 2x its median wall time: {len(outliers)}"
                     + (f" — {fmt(outliers)}" if outliers else ""))
        if retimed is not None and outliers:
            lines += ["", f"Timed again at the end of the run (these times are in the tables): "
                          f"{len(retimed)} still above 2x" + (f" — {fmt(retimed)}" if retimed else "")]
        lines.append("")
    return "\n".join(lines)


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
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--workers", type=int, default=1, help=">1: parallel, times not comparable")
    ap.add_argument("--themes", type=int, default=None, help="only the first N themes (quick run)")
    args = ap.parse_args()
    B.use(args.model)

    steady = steady_process()
    print(steady, flush=True)
    themes = load_themes("essen_test")
    n = len(themes) if args.themes is None else args.themes
    cases = [(ti, K, lam) for lam in LAMBDAS for K in KS for ti in range(n)]
    rows: list[dict] = []
    t0 = time.perf_counter()
    tab = B.load_tables()
    if args.workers == 1:
        for i, (ti, K, lam) in enumerate(cases, 1):
            rows += run_case(themes[ti], K, lam, args.repeats, tab)
            if i % 20 == 0 or i == len(cases):
                print(f"[{i}/{len(cases)}] {time.perf_counter() - t0:.0f}s", flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            futs = [ex.submit(_job, ti, K, lam, args.repeats) for ti, K, lam in cases]
            for i, f in enumerate(futs, 1):
                rows += f.result()
                if i % 20 == 0 or i == len(cases):
                    print(f"[{i}/{len(cases)}] {time.perf_counter() - t0:.0f}s", flush=True)

    # load check: time the flagged cases again, now that the run is over
    outliers = load_outliers(rows)
    retimed = None
    if outliers and args.workers == 1:
        by_id = {t.id: t for t in themes}
        for th, K, lam, _ in outliers:
            new = {r["method"]: r for r in run_case(by_id[th], K, lam, args.repeats, tab)}
            for r in rows:
                if r["theme"] == th and r["K"] == K and r["lam"] == lam and "time_wall_s" in r:
                    r["time_wall_s_first"], r["time_cpu_s_first"] = r["time_wall_s"], r["time_cpu_s"]
                    r["time_wall_s"], r["time_cpu_s"] = new[r["method"]]["time_wall_s"], new[r["method"]]["time_cpu_s"]
        retimed = load_outliers(rows)
        print(f"re-timed {len(outliers)} flagged cases, {len(retimed)} still flagged", flush=True)

    rows += [theme_row(themes[ti], K, lam) for lam in LAMBDAS for K in KS for ti in range(n)]
    summary = summarize(rows)
    R = B.results_dir()
    write_csv(R / "e2_methods.csv", rows)
    write_csv(R / "e2_summary.csv", summary)
    md = table_md(summary, args.repeats, n, outliers, retimed, steady)
    if args.workers > 1:
        md += "\n> Times measured with parallel workers: not comparable.\n"
    (R / "e2_table.md").write_text(md, encoding="utf-8", newline="\n")
    print(md)

    bad = {(r["theme"], r["K"], r["lam"]): r["problems"] for r in rows if r.get("problems")}
    for (th, K, lam), p in bad.items():
        print("ERR", th, K, lam, p)
    print(f"{len(cases) - len(bad)}/{len(cases)} cases OK -> {R / 'e2_methods.csv'} ({time.perf_counter() - t0:.0f}s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
