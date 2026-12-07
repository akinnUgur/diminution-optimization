"""ILP model (OR-Tools pywraplp, SCIP backend).

Variables:  x[t, s]       state s at tick t
            y[t, s, s']   transition s -> s' between t and t+1 (only L5/L6-legal pairs)
Constraints: one state per tick, flow conservation, L2 skeleton, G1/G2/G3 per measure.
Objective:   sum node * x + sum trans * y.

With only local constraints the model is a shortest path / network flow problem
and its LP relaxation is integral. G1-G3 remove that guarantee, but in practice
the LP optimum is still integral almost always (E3: 238 of 240 instances, at
most 2 branch-and-bound nodes), so the ILP's time goes into the LP size and
model construction, not branching. Variables of states forbidden at a tick
(skeleton, first tick) are not created at all.

Solver setting: SCIP's presolve probing spends almost all of the time on this
model (up to minutes on a single measure) while the optimum is then found at
the root node. It is switched off by default (``probing=False``); the model
and the optimum are unchanged. Pass ``probing=True`` for stock SCIP.
"""

from __future__ import annotations

import time

from ortools.linear_solver import pywraplp

from .model import NEG_INF, ON, REST, Problem, Solution

NO_PROBING = "propagating/probing/maxprerounds = 0\n"


def solve_ilp(prob: Problem, time_limit_s: float | None = None, probing: bool = False,
              relax: bool = False) -> Solution:
    """relax=True solves the LP relaxation (variables in [0, 1], GLOP) instead: its optimum is an
    upper bound on J; extra["fractional"] is the share of x variables with a fractional value."""
    t0 = time.perf_counter()
    cfg = prob.cfg
    if not prob.g1_valid():
        return Solution("ilp", "infeasible", None, NEG_INF, 0.0, {"reason": "K outside [skeleton, Q]"})

    solver = pywraplp.Solver.CreateSolver("GLOP" if relax else "SCIP")
    if solver is None:
        raise RuntimeError("OR-Tools backend not available")
    if not relax and not probing and not solver.SetSolverSpecificParametersAsString(NO_PROBING):
        raise RuntimeError("could not set SCIP parameters")
    if time_limit_s is not None:
        solver.SetTimeLimit(int(time_limit_s * 1000))

    T, Q = prob.T, prob.Q
    allowed = [[int(s) for s in range(prob.S) if prob.node_ok[t, s]] for t in range(T)]
    var = (lambda name: solver.NumVar(0.0, 1.0, name)) if relax else solver.BoolVar
    x = {(t, s): var(f"x_{t}_{s}") for t in range(T) for s in allowed[t]}
    y = {}
    leaps_in: dict[int, list] = {}
    out_of: dict[tuple[int, int], list] = {}
    into: dict[tuple[int, int], list] = {}
    for t in range(T - 1):
        nxt = set(allowed[t + 1])
        for s in allowed[t]:
            for s2 in map(int, prob.trans_ok[s].nonzero()[0]):
                if s2 in nxt:
                    v = var(f"y_{t}_{s}_{s2}")
                    y[t, s, s2] = v
                    out_of.setdefault((t, s), []).append(v)
                    into.setdefault((t + 1, s2), []).append(v)
                    if prob.big_leap[s, s2]:
                        leaps_in.setdefault((t + 1) // Q, []).append(v)

    for t in range(T):
        solver.Add(solver.Sum([x[t, s] for s in allowed[t]]) == 1)
    for t in range(T - 1):
        for s in allowed[t]:
            solver.Add(solver.Sum(out_of.get((t, s), [])) == x[t, s])
        for s2 in allowed[t + 1]:
            solver.Add(solver.Sum(into.get((t + 1, s2), [])) == x[t + 1, s2])
    for t, p in prob.skeleton.items():                                    # L2
        solver.Add(x[t, prob.state(p, ON)] == 1)

    for b in range(prob.n_measures):
        ticks = range(b * Q, (b + 1) * Q)
        if cfg.G1:
            solver.Add(solver.Sum([x[t, s] for t in ticks for s in allowed[t] if prob.kind_of[s] == ON]) == cfg.K)
        if cfg.G2:
            solver.Add(solver.Sum(leaps_in.get(b, [])) <= cfg.max_big_leaps)
        if cfg.G3:
            solver.Add(
                solver.Sum([x[t, s] for t in ticks for s in allowed[t] if prob.kind_of[s] == REST]) <= cfg.max_rests
            )

    obj = solver.Objective()
    for (t, s), v in x.items():
        obj.SetCoefficient(v, float(prob.node_score[t, s]))
    for (t, s, s2), v in y.items():
        obj.SetCoefficient(v, float(prob.trans_score[s, s2]))
    obj.SetMaximization()

    params = pywraplp.MPSolverParameters()
    if not relax:
        params.SetDoubleParam(pywraplp.MPSolverParameters.RELATIVE_MIP_GAP, 0.0)
    build_time = time.perf_counter() - t0
    status = solver.Solve(params)
    elapsed = time.perf_counter() - t0
    extra = {"n_vars": solver.NumVariables(), "n_constraints": solver.NumConstraints(),
             "build_time": build_time, "solve_time": elapsed - build_time}

    if not relax:
        try:
            extra["nodes"] = int(solver.nodes())
        except Exception:                       # not every backend reports nodes
            pass
    if status not in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
        name = "infeasible" if status == pywraplp.Solver.INFEASIBLE else f"status_{status}"
        return Solution("lp" if relax else "ilp", name, None, NEG_INF, elapsed, extra)
    if relax:
        vals = [v.solution_value() for v in x.values()]
        extra["fractional"] = sum(1e-6 < v < 1 - 1e-6 for v in vals) / len(vals)
        return Solution("lp", "optimal", None, obj.Value(), elapsed, extra)
    states = [max(allowed[t], key=lambda s: x[t, s].solution_value()) for t in range(T)]
    label = "optimal" if status == pywraplp.Solver.OPTIMAL else "time_limit"
    return Solution("ilp", label, states, obj.Value(), elapsed, extra)
