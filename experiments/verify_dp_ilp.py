"""Spec 6.1 in full: counter DP and ILP reach the same optimum on every test theme.

Runs every (theme, K) pair in parallel, checks both solutions with the
independent constraint and score checkers, and writes
results/verify_dp_ilp_lam<lam>[_probing].csv. Exit code 1 if any case fails.

    python -m experiments.verify_dp_ilp [--workers 8] [--lam 0] [--time-limit 600] [--probing]
"""

from __future__ import annotations

import argparse
import csv
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

from src import config, metrics
from src.data import load_themes
from src.dp import solve_dp
from src.ilp import solve_ilp
from src.model import Config, Problem
from src.tables import Tables

TOL = 1e-6
KS = (4, 8, 12, 16)


def run_case(ti: int, K: int, lam: float, time_limit: float | None, probing: bool) -> dict:
    theme = load_themes("essen_test")[ti]
    tab = Tables.load()
    cfg = Config(K=K, lam=lam)
    prob = Problem(theme, tab, cfg)
    dp, ilp = solve_dp(prob), solve_ilp(prob, time_limit, probing)
    row = {"theme": theme.id, "measures": theme.n_measures, "K": K, "lam": lam,
           "n_states": prob.S, "dp_status": dp.status, "ilp_status": ilp.status,
           "dp_score": dp.score, "ilp_score": ilp.score,
           "dp_time": round(dp.time, 3), "ilp_time": round(ilp.time, 3),
           "ilp_vars": ilp.extra.get("n_vars"), "problems": ""}
    problems = []
    if dp.feasible != ilp.feasible:
        problems.append("feasibility differs")
    if ilp.status == "time_limit":
        problems.append("ilp hit time limit")
    if dp.feasible and ilp.feasible and abs(dp.score - ilp.score) > TOL:
        problems.append(f"score diff {dp.score - ilp.score:.3g}")
    for sol in (dp, ilp):
        if sol.feasible:
            mel = prob.decode(sol.states)
            if metrics.check_constraints(mel, theme, cfg):
                problems.append(f"{sol.method} violates constraints")
            if abs(metrics.objective(mel, theme, tab, cfg)["J"] - sol.score) > TOL:
                problems.append(f"{sol.method} score mismatch")
    row["problems"] = "; ".join(problems)
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--lam", type=float, default=0.0)
    ap.add_argument("--time-limit", type=float, default=None, help="ILP time limit per case (s)")
    ap.add_argument("--probing", action="store_true", help="stock SCIP (presolve probing on, much slower)")
    args = ap.parse_args()

    n = len(load_themes("essen_test"))
    cases = [(ti, K) for ti in range(n) for K in KS]
    rows = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(run_case, ti, K, args.lam, args.time_limit, args.probing): (ti, K) for ti, K in cases}
        for i, f in enumerate(as_completed(futs), 1):
            r = f.result()
            rows.append(r)
            flag = "OK " if not r["problems"] else "ERR"
            print(f"[{i:3d}/{len(cases)}] {flag} {r['theme']} K={r['K']} "
                  f"dp={r['dp_time']}s ilp={r['ilp_time']}s {r['problems']}", flush=True)

    rows.sort(key=lambda r: (r["theme"], r["K"]))
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    suffix = "_probing" if args.probing else ""
    out = config.RESULTS_DIR / f"verify_dp_ilp_lam{args.lam:g}{suffix}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    bad = [r for r in rows if r["problems"]]
    print(f"{len(rows) - len(bad)}/{len(rows)} cases OK -> {out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
