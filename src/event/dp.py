"""Event model DP: longest path in the event DAG with measure counters.

Extended nodes (counters c = (c1, c2, c3) of the measure the tick belongs to, events counted in
the measure they start in, as in the grid DP):

    B(t, m, r, c)   events tile [0, t); memory m; r = last event was a rest
    U(t, p, c)      a note of pitch p starts at t (c already counts it)

t runs from 0 to T. B(t) is final once every t' < t is processed, because every event has
d >= 1. For each t: U(t) = best B(t) predecessor (+ trans + kind_note), then every U(t) and
every B(t, ., r = 0) pushes its events forward to B(t + d). An event that ends at or runs over
the end of its measure needs c1 = K (G1) there, and the counters restart at 0.

Cost per tick: O(|P|^2 * 2 * cells) for the pitch choice and O(|P| * d_max * cells) for the
durations, cells = (K + 1)(max_big_leaps + 1)(max_rests + 1) with the active constraints.
"""

from __future__ import annotations

import time

import numpy as np

from ..dp import _shift, _shift_idx
from ..model import NEG_INF, Solution
from .model import NOTE, REST, EventProblem


def _groups(prob: EventProblem, p: int):
    """(leap group g, memory indices m with a legal move m -> p in that group)."""
    legal = np.isfinite(prob.trans[:, p])
    for g in ((0, 1) if prob.cfg.G2 else (0,)):
        ms = np.flatnonzero(legal & (prob.leap_group[:, p] == g))
        if ms.size:
            yield g, ms


def solve_dp(prob: EventProblem, method: str | None = None) -> Solution:
    cfg = prob.cfg
    name = method or ("dp_counter" if (cfg.G1 or cfg.G2 or cfg.G3) else "dp_local")
    t0 = time.perf_counter()
    if not prob.g1_valid():
        return Solution(name, "infeasible", None, NEG_INF, 0.0, {"reason": "K outside [skeleton, Q]"})

    T, nP = prob.T, prob.nP
    A, B, C = prob.dims
    cell = (A, B, C)
    bshape, ushape = (nP, 2, A, B, C), (nP, A, B, C)
    a_exit, ion, irest = prob.a_exit, prob.inc_on, prob.inc_rest

    VB = [np.full(bshape, NEG_INF) for _ in range(T + 1)]
    bpB = [np.full(bshape, -1, dtype=np.int64) for _ in range(T + 1)]     # flat index of the source
    bpB_t = [np.full(bshape, -1, dtype=np.int64) for _ in range(T + 1)]   # tick of the source
    VU = [None] * T
    bpU = [None] * T
    b_ids = np.arange(np.prod(bshape)).reshape(bshape)
    u_ids = np.arange(np.prod(ushape)).reshape(ushape)

    def push(t2: int, m: int, r: int, cand: np.ndarray, cand_src: np.ndarray, t: int, crossing: bool):
        """Offer values cand (cells of measure(t), src ids) to B(t2, m, r)."""
        tgt, tbp, tbt = VB[t2][m, r], bpB[t2][m, r], bpB_t[t2][m, r]
        if crossing:
            exit_vals = cand[a_exit]
            k = int(np.argmax(exit_vals))
            v = exit_vals.flat[k]
            if np.isfinite(v) and v > tgt[0, 0, 0]:
                tgt[0, 0, 0] = v
                tbp[0, 0, 0] = cand_src[a_exit].flat[k]
                tbt[0, 0, 0] = t
        else:
            better = cand > tgt
            tgt[better] = cand[better]
            tbp[better] = cand_src[better]
            tbt[better] = t

    for t in range(T):
        # -- pitch choice: B(t) -> U(t) -------------------------------------------------
        U = np.full(ushape, NEG_INF)
        bU = np.full(ushape, -1, dtype=np.int64)
        for p in np.flatnonzero(prob.note_ok[t]):
            if t == 0:
                if ion < A:
                    U[p, ion, 0, 0] = prob.kind_note[0, 0]
                continue
            for g, ms in _groups(prob, p):
                sub = VB[t][ms] + (prob.trans[ms, p][:, None] + prob.kind_note[t][None, :])[:, :, None, None, None]
                flat = sub.reshape(-1, *cell)
                j = flat.argmax(axis=0)
                best = np.take_along_axis(flat, j[None], axis=0)[0]
                src = b_ids[ms].reshape(-1, *cell)
                src = np.take_along_axis(src, j[None], axis=0)[0]
                cand, cand_idx = _shift(best, ion, g, 0), _shift_idx(src, ion, g, 0)
                better = cand > U[p]
                U[p][better] = cand[better]
                bU[p][better] = cand_idx[better]
        VU[t], bpU[t] = U, bU

        # -- durations: U(t) -> B(t + d, p, 0) ------------------------------------------
        for p in np.flatnonzero(np.isfinite(U).reshape(nP, -1).any(axis=1)):
            for d in np.flatnonzero(np.isfinite(prob.dur_note[t])):
                w = prob.dur_note[t, d] + prob.E[t, d, p]
                push(t + d, p, 0, U[p] + w, u_ids[p], t, prob.crosses(t, d))

        # -- rests: B(t, m, 0) -> B(t + d, m, 1) ------------------------------------------
        if t > 0 and prob.rest_ok[t]:
            for m in np.flatnonzero(np.isfinite(VB[t][:, 0]).reshape(nP, -1).any(axis=1)):
                shifted = _shift(VB[t][m, 0], 0, 0, irest)
                shifted_idx = _shift_idx(b_ids[m, 0], 0, 0, irest)
                for d in np.flatnonzero(np.isfinite(prob.dur_rest[t])):
                    w = prob.kind_rest[t] + prob.dur_rest[t, d]
                    push(t + d, m, 1, shifted + w, shifted_idx, t, prob.crosses(t, d))

    final = VB[T][:, :, 0, 0, 0]
    k = int(np.argmax(final))
    score = float(final.flat[k])
    elapsed = time.perf_counter() - t0
    if not np.isfinite(score):
        return Solution(name, "infeasible", None, NEG_INF, elapsed)

    # -- backtrack ---------------------------------------------------------------------------
    m, r = np.unravel_index(k, final.shape)
    t2, cur = T, int(b_ids[m, r, 0, 0, 0])
    events = []
    while t2 > 0:
        m, r, *_ = np.unravel_index(cur, bshape)
        t = int(bpB_t[t2].flat[cur])
        src = int(bpB[t2].flat[cur])
        if r == 0:                                  # a note from U(t, m)
            events.append((t, t2 - t, NOTE, prob.P[m]))
            cur = int(bpU[t].flat[src]) if t > 0 else -1
        else:                                       # a rest from B(t, m, 0)
            events.append((t, t2 - t, REST, prob.P[m]))
            cur = src
        t2 = t
    events.reverse()
    return Solution(name, "optimal", events, score, time.perf_counter() - t0,
                    {"extended_states": int(np.prod(bshape) + np.prod(ushape))})


def solve_local(prob: EventProblem) -> Solution:
    """DP without global constraints (the grid model's DP-local / Viterbi)."""
    local = EventProblem(prob.theme, prob.tables, prob.cfg.local_only(), P=prob.P)
    return solve_dp(local, "dp_local")
