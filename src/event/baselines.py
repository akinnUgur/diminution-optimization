"""Event model baselines: greedy, uniform and locally normalised sampling.

One step = one whole event (a note with its pitch and duration, or a rest with its duration).
A backward reachability table over the DP's extended nodes ("can the melody still be completed
from here?") restricts every left-to-right choice to completable events, so every output is valid.
"""

from __future__ import annotations

import time

import numpy as np

from ..config import SEED
from ..model import NEG_INF, Solution
from .model import NOTE, REST, EventProblem


def _after(prob: EventProblem, c: tuple, da: int, db: int, dc: int):
    A, B, C = prob.dims
    nc = (c[0] + da, c[1] + db, c[2] + dc)
    return nc if nc[0] < A and nc[1] < B and nc[2] < C else None


def _arrive(prob: EventProblem, t: int, d: int, c: tuple):
    """Counters at B(t + d) after an event [t, t + d) that left counters c; None if invalid."""
    if prob.crosses(t, d):
        return (0, 0, 0) if c[0] == prob.a_exit else None
    return c


def reachability(prob: EventProblem):
    """(RB, RU): RB[t][m, r, c] / RU[t][p, c] = completable from that node."""
    T, nP = prob.T, prob.nP
    A, B, C = prob.dims
    RB = [np.zeros((nP, 2, A, B, C), dtype=bool) for _ in range(T + 1)]
    RU = [np.zeros((nP, A, B, C), dtype=bool) for _ in range(T)]
    RB[T][:, :, 0, 0, 0] = True
    cells = [(a, b, c) for a in range(A) for b in range(B) for c in range(C)]
    for t in range(T - 1, -1, -1):
        for p in np.flatnonzero(prob.note_ok[t]):
            for d in np.flatnonzero(np.isfinite(prob.dur_note[t])):
                for cl in cells:
                    nc = _arrive(prob, t, int(d), cl)
                    if nc is not None and RB[t + d][(p, 0, *nc)]:
                        RU[t][(p, *cl)] = True
        if t == 0:
            break
        for m in range(nP):
            for r in (0, 1):
                for cl in cells:
                    ok = False
                    for p in np.flatnonzero(prob.note_ok[t] & np.isfinite(prob.trans[m])):
                        nc = _after(prob, cl, prob.inc_on, int(prob.leap_group[m, p]), 0)
                        if nc is not None and RU[t][(p, *nc)]:
                            ok = True
                            break
                    if not ok and r == 0 and prob.rest_ok[t]:
                        nc = _after(prob, cl, 0, 0, prob.inc_rest)
                        if nc is not None:
                            for d in np.flatnonzero(np.isfinite(prob.dur_rest[t])):
                                na = _arrive(prob, t, int(d), nc)
                                if na is not None and RB[t + d][(m, 1, *na)]:
                                    ok = True
                                    break
                    RB[t][(m, r, *cl)] = ok
    return RB, RU


def _options(prob: EventProblem, R, t: int, m, r: int, c: tuple):
    """Completable events at B(t, m, r, c) (m = None at t = 0): [(event, score, (m', r', c'))]."""
    RB, RU = R
    out = []
    for p in np.flatnonzero(prob.note_ok[t]):
        if t > 0 and not np.isfinite(prob.trans[m, p]):
            continue
        g = int(prob.leap_group[m, p]) if t > 0 else 0
        cu = _after(prob, c, prob.inc_on, g, 0)
        if cu is None or not RU[t][(p, *cu)]:
            continue
        head = prob.kind_note[t, r] + (prob.trans[m, p] if t > 0 else 0.0)
        for d in np.flatnonzero(np.isfinite(prob.dur_note[t])):
            nc = _arrive(prob, t, int(d), cu)
            if nc is not None and RB[t + d][(p, 0, *nc)]:
                out.append(((t, int(d), NOTE, prob.P[p]), head + prob.dur_note[t, d] + prob.E[t, d, p], (p, 0, nc)))
    if t > 0 and r == 0 and prob.rest_ok[t]:
        cr = _after(prob, c, 0, 0, prob.inc_rest)
        if cr is not None:
            for d in np.flatnonzero(np.isfinite(prob.dur_rest[t])):
                nc = _arrive(prob, t, int(d), cr)
                if nc is not None and RB[t + d][(m, 1, *nc)]:
                    out.append(((t, int(d), REST, prob.P[m]), prob.kind_rest[t] + prob.dur_rest[t, d], (m, 1, nc)))
    return out


def _walk(prob: EventProblem, R, choose):
    t, m, r, c = 0, None, 0, (0, 0, 0)
    events, total = [], 0.0
    while t < prob.T:
        opts = _options(prob, R, t, m, r, c)
        if not opts:
            raise RuntimeError(f"reachability violated at t={t}")
        k = choose(np.array([s for _, s, _ in opts]))
        ev, s, (m, r, c) = opts[k]
        events.append(ev)
        total += s
        t += ev[1]
    return events, float(total)


def can_start(prob: EventProblem, R) -> bool:
    return bool(prob.g1_valid()) and bool(_options(prob, R, 0, None, 0, (0, 0, 0)))


def _infeasible(name, t0):
    return Solution(name, "infeasible", None, NEG_INF, time.perf_counter() - t0)


def greedy(prob: EventProblem, R=None) -> Solution:
    t0 = time.perf_counter()
    if not prob.g1_valid():
        return _infeasible("greedy", t0)
    R = R if R is not None else reachability(prob)
    if not can_start(prob, R):
        return _infeasible("greedy", t0)
    events, score = _walk(prob, R, lambda sc: int(np.argmax(sc)))
    return Solution("greedy", "feasible", events, score, time.perf_counter() - t0)


def sample(prob: EventProblem, kind: str, n: int = 100, seed: int = SEED, R=None) -> list[Solution]:
    """kind = "uniform" (every completable event equally likely) or "local_norm" (proportional to
    exp(event score), normalised over the completable events: an approximation of p ~ exp(J))."""
    if kind not in ("uniform", "local_norm"):
        raise ValueError(kind)
    t0 = time.perf_counter()
    if not prob.g1_valid():
        return [_infeasible(kind, t0)]
    R = R if R is not None else reachability(prob)
    if not can_start(prob, R):
        return [_infeasible(kind, t0)]
    rng = np.random.default_rng(seed)

    def choose(sc: np.ndarray) -> int:
        if kind == "uniform":
            return int(rng.integers(len(sc)))
        w = np.exp(sc - sc.max())
        return int(rng.choice(len(sc), p=w / w.sum()))

    out = []
    for _ in range(n):
        ts = time.perf_counter()
        events, score = _walk(prob, R, choose)
        out.append(Solution(kind, "feasible", events, score, time.perf_counter() - ts))
    return out
