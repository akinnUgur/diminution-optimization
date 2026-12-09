"""Event model ILP (OR-Tools pywraplp, SCIP backend): a path flow on the event DAG.

Nodes: the source (before tick 0), B(t, m, r) for 1 <= t < T, U(t, p) for 0 <= t < T, the sink (t = T).
Edge variables (binary; in [0, 1] for the LP relaxation):

    s[p]            source -> U(0, p)                 kind_note[0, 0]
    a[t, m, r, p]   B(t, m, r) -> U(t, p)             trans[m, p] + kind_note[t, r]
    u[t, p, d]      U(t, p) -> B(t + d, p, 0)         dur_note[t, d] + E[t, d, p]
    z[t, m, d]      B(t, m, 0) -> B(t + d, m, 1)      kind_rest[t] + dur_rest[t, d]

Constraints: one unit of flow leaves the source; flow conservation at every U and B node;
per measure b (events belong to the measure they start in): G1 sum of note starts = K,
G2 big-leap a-edges <= max_big_leaps, G3 rest edges <= max_rests. Edges that break a local rule
(skeleton, span, leap) are not created. Without G1-G3 the model is a shortest-path flow and its
LP relaxation is integral.
"""

from __future__ import annotations

import time

import numpy as np
from ortools.linear_solver import pywraplp

from ..ilp import NO_PROBING
from ..model import NEG_INF, Solution
from .model import NOTE, REST, EventProblem


def solve_ilp(prob: EventProblem, time_limit_s: float | None = None, probing: bool = False,
              relax: bool = False) -> Solution:
    t0 = time.perf_counter()
    cfg = prob.cfg
    if not prob.g1_valid():
        return Solution("lp" if relax else "ilp", "infeasible", None, NEG_INF, 0.0,
                        {"reason": "K outside [skeleton, Q]"})
    solver = pywraplp.Solver.CreateSolver("GLOP" if relax else "SCIP")
    if solver is None:
        raise RuntimeError("OR-Tools backend not available")
    if not relax and not probing and not solver.SetSolverSpecificParametersAsString(NO_PROBING):
        raise RuntimeError("could not set SCIP parameters")
    if time_limit_s is not None:
        solver.SetTimeLimit(int(time_limit_s * 1000))
    var = (lambda name: solver.NumVar(0.0, 1.0, name)) if relax else solver.BoolVar

    T, Q, nP = prob.T, prob.Q, prob.nP
    obj_terms: list[tuple] = []
    into_B: dict[tuple, list] = {}            # (t, m, r) -> incoming edge vars
    out_B: dict[tuple, list] = {}
    into_U: dict[tuple, list] = {}
    out_U: dict[tuple, list] = {}
    notes_in: dict[int, list] = {}            # measure -> note-start edges
    leaps_in: dict[int, list] = {}
    rests_in: dict[int, list] = {}
    sink: list = []
    edges: dict = {}                          # var -> edge description, for decoding

    def add(name, score, info):
        v = var(name)
        obj_terms.append((v, float(score)))
        edges[v.name()] = (v, info)
        return v

    source = []
    for p in np.flatnonzero(prob.note_ok[0]):
        v = add(f"s_{p}", prob.kind_note[0, 0], ("s", 0, None, None, p))
        source.append(v)
        into_U.setdefault((0, p), []).append(v)
        notes_in.setdefault(0, []).append(v)

    for t in range(T):
        b = t // Q
        # pitch choice at t >= 1
        if t > 0:
            for p in np.flatnonzero(prob.note_ok[t]):
                for m in np.flatnonzero(np.isfinite(prob.trans[:, p])):
                    for r in (0, 1):
                        v = add(f"a_{t}_{m}_{r}_{p}", prob.trans[m, p] + prob.kind_note[t, r], ("a", t, m, r, p))
                        out_B.setdefault((t, m, r), []).append(v)
                        into_U.setdefault((t, p), []).append(v)
                        notes_in.setdefault(b, []).append(v)
                        if prob.big[m, p]:
                            leaps_in.setdefault(b, []).append(v)
        # durations
        for p in np.flatnonzero(prob.note_ok[t]):
            for d in np.flatnonzero(np.isfinite(prob.dur_note[t])):
                v = add(f"u_{t}_{p}_{d}", prob.dur_note[t, d] + prob.E[t, d, p], ("u", t, int(d), None, p))
                out_U.setdefault((t, p), []).append(v)
                (sink if t + d == T else into_B.setdefault((t + d, p, 0), [])).append(v)
        # rests
        if t > 0 and prob.rest_ok[t]:
            for m in range(nP):
                for d in np.flatnonzero(np.isfinite(prob.dur_rest[t])):
                    v = add(f"z_{t}_{m}_{d}", prob.kind_rest[t] + prob.dur_rest[t, d], ("z", t, int(d), m, None))
                    out_B.setdefault((t, m, 0), []).append(v)
                    (sink if t + d == T else into_B.setdefault((t + d, m, 1), [])).append(v)
                    rests_in.setdefault(b, []).append(v)

    solver.Add(solver.Sum(source) == 1)
    for key in set(into_U) | set(out_U):
        solver.Add(solver.Sum(into_U.get(key, [])) == solver.Sum(out_U.get(key, [])))
    for key in set(into_B) | set(out_B):
        solver.Add(solver.Sum(into_B.get(key, [])) == solver.Sum(out_B.get(key, [])))
    solver.Add(solver.Sum(sink) == 1)
    for b in range(prob.n_measures):
        if cfg.G1:
            solver.Add(solver.Sum(notes_in.get(b, [])) == cfg.K)
        if cfg.G2:
            solver.Add(solver.Sum(leaps_in.get(b, [])) <= cfg.max_big_leaps)
        if cfg.G3:
            solver.Add(solver.Sum(rests_in.get(b, [])) <= cfg.max_rests)

    obj = solver.Objective()
    for v, c in obj_terms:
        obj.SetCoefficient(v, c)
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
        except Exception:
            pass
    if status not in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
        label = "infeasible" if status == pywraplp.Solver.INFEASIBLE else f"status_{status}"
        return Solution("lp" if relax else "ilp", label, None, NEG_INF, elapsed, extra)
    if relax:
        vals = [v.solution_value() for v, _ in obj_terms]
        extra["fractional"] = sum(1e-6 < x < 1 - 1e-6 for x in vals) / len(vals)
        return Solution("lp", "optimal", None, obj.Value(), elapsed, extra)

    # the chosen edges form one source-sink path: at each event start there is one u or one z edge
    step = {(kind, t): (x, y, p) for v, (kind, t, x, y, p) in edges.values()
            if kind in ("u", "z") and v.solution_value() > 0.5}
    events, t = [], 0
    while t < T:
        if ("u", t) in step:
            d, _, p = step[("u", t)]
            events.append((t, d, NOTE, prob.P[p]))
        else:
            d, m, _ = step[("z", t)]
            events.append((t, d, REST, prob.P[m]))
        t += events[-1][1]
    label = "optimal" if status == pywraplp.Solver.OPTIMAL else "time_limit"
    return Solution("ilp", label, events, obj.Value(), elapsed, extra)
