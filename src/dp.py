"""Dynamic programming: DP-local (Viterbi) and counter DP.

Both are the same algorithm over the extended state (s, c1, c2, c3):
    c1 = ON count in the current measure        (only with G1, 0..K)
    c2 = big leaps in the current measure       (only with G2, 0..max_big_leaps)
    c3 = REST ticks in the current measure      (only with G3, 0..max_rests)
Without global constraints every counter has a single value and the recursion
is plain Viterbi, O(T |S|^2). With counters it is O(T |S|^2 (K+1) 3 3).

Counters reset at every bar line; a measure may only be left with c1 = K.
"""

from __future__ import annotations

import time

import numpy as np

from .model import NEG_INF, Problem, Solution


def _shift(arr: np.ndarray, da: int, db: int, dc: int) -> np.ndarray:
    """out[a, b, c] = arr[a - da, b - db, c - dc] (-inf outside)."""
    out = np.full(arr.shape, NEG_INF)
    A, B, C = arr.shape
    if da < A and db < B and dc < C:
        out[da:, db:, dc:] = arr[: A - da, : B - db, : C - dc]
    return out


def _shift_idx(arr: np.ndarray, da: int, db: int, dc: int) -> np.ndarray:
    out = np.full(arr.shape, -1, dtype=np.int64)
    A, B, C = arr.shape
    if da < A and db < B and dc < C:
        out[da:, db:, dc:] = arr[: A - da, : B - db, : C - dc]
    return out


def solve_dp(prob: Problem, method: str | None = None) -> Solution:
    cfg = prob.cfg
    name = method or ("dp_counter" if (cfg.G1 or cfg.G2 or cfg.G3) else "dp_local")
    t0 = time.perf_counter()
    if not prob.g1_valid():
        return Solution(name, "infeasible", None, NEG_INF, 0.0, {"reason": "K outside [skeleton, Q]"})

    S, T = prob.S, prob.T
    A, B, C = prob.dims
    shape = (S, A, B, C)
    a_exit = cfg.K if cfg.G1 else 0          # c1 required when leaving a measure
    on, rest, leap = prob.inc_on, prob.inc_rest, prob.inc_leap
    groups = (0, 1) if cfg.G2 else (0,)

    V = np.full(shape, NEG_INF)
    for s in range(S):
        if prob.node_ok[0, s]:
            V[s, on[s], 0, rest[s]] = prob.node_score[0, s]
    bp = np.full((T, *shape), -1, dtype=np.int64)
    flat_ids = np.arange(np.prod(shape)).reshape(shape)

    for t in range(1, T):
        boundary = prob.is_measure_start(t)
        Vn = np.full(shape, NEG_INF)
        bpn = bp[t]
        if boundary:
            exit_vals = V[:, a_exit].reshape(S, -1)            # (S, B*C)
            exit_best = exit_vals.max(axis=1)
            exit_arg = flat_ids[:, a_exit].reshape(S, -1)[np.arange(S), exit_vals.argmax(axis=1)]
        for s2 in np.flatnonzero(prob.node_ok[t]):
            col = prob.trans_score[:, s2]
            for g in groups:
                src = np.flatnonzero(np.isfinite(col) & (leap[:, s2] == g))
                if src.size == 0:
                    continue
                if boundary:
                    if on[s2] >= A or g >= B or rest[s2] >= C:   # the first tick alone exceeds a bound
                        continue
                    vals = exit_best[src] + col[src]
                    j = int(np.argmax(vals))
                    if not np.isfinite(vals[j]):
                        continue
                    cell = (s2, on[s2], g, rest[s2])
                    if vals[j] > Vn[cell]:
                        Vn[cell] = vals[j]
                        bpn[cell] = exit_arg[src[j]]
                else:
                    sub = V[src] + col[src][:, None, None, None]   # (n, A, B, C)
                    j = sub.argmax(axis=0)
                    best = np.take_along_axis(sub, j[None], axis=0)[0]
                    prev = flat_ids[(src[j], *np.indices((A, B, C)))]
                    cand = _shift(best, on[s2], g, rest[s2])
                    cand_idx = _shift_idx(prev, on[s2], g, rest[s2])
                    better = cand > Vn[s2]
                    Vn[s2][better] = cand[better]
                    bpn[s2][better] = cand_idx[better]
            Vn[s2] += prob.node_score[t, s2]
        V = Vn

    final = V[:, a_exit]
    best_flat = int(np.argmax(np.where(np.isfinite(final), final, NEG_INF)))
    best_cell = np.unravel_index(best_flat, final.shape)
    score = float(final[best_cell])
    elapsed = time.perf_counter() - t0
    if not np.isfinite(score):
        return Solution(name, "infeasible", None, NEG_INF, elapsed)

    cur = int(flat_ids[best_cell[0], a_exit, best_cell[1], best_cell[2]])
    states = [0] * T
    for t in range(T - 1, -1, -1):
        states[t] = int(np.unravel_index(cur, shape)[0])
        if t > 0:
            cur = int(bp[t].flat[cur])
    return Solution(name, "optimal", states, score, time.perf_counter() - t0,
                    {"extended_states": int(np.prod(shape))})


def solve_local(prob: Problem) -> Solution:
    """DP-local (Viterbi) under L1-L6 only: rebuild the problem without G constraints."""
    local = Problem(prob.theme, prob.tables, prob.cfg.local_only(), P=prob.P)
    return solve_dp(local, "dp_local")
