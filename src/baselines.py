"""Baselines: greedy, uniform random and locally normalised (approximate) sampling.

All baselines obey the same constraints as the exact methods. A backward
reachability table R[t][s, c1, c2, c3] ("can the melody be completed from
here?") restricts every left-to-right choice to options that can still be
completed, so the baselines always produce valid melodies.
"""

from __future__ import annotations

import time

import numpy as np

from .config import SEED
from .model import NEG_INF, Problem, Solution


def reachability(prob: Problem) -> list[np.ndarray]:
    """R[t] (bool, shape (S, A, B, C)): completable from (t, s, counters)."""
    cfg = prob.cfg
    S, T = prob.S, prob.T
    A, B, C = prob.dims
    a_exit = cfg.K if cfg.G1 else 0
    on, rest, leap = prob.inc_on, prob.inc_rest, prob.inc_leap

    R = [np.zeros((S, A, B, C), dtype=bool) for _ in range(T)]
    R[T - 1][prob.node_ok[T - 1], a_exit] = True
    for t in range(T - 2, -1, -1):
        nxt = R[t + 1]
        cur = R[t]
        boundary = prob.is_measure_start(t + 1)
        src_ok = prob.node_ok[t]
        for s2 in np.flatnonzero(prob.node_ok[t + 1]):
            if not nxt[s2].any():
                continue
            for g in (0, 1):
                src = src_ok & prob.trans_ok[:, s2] & (leap[:, s2] == g)
                if not src.any():
                    continue
                if boundary:
                    if on[s2] < A and g < B and rest[s2] < C and nxt[s2, on[s2], g, rest[s2]]:
                        cur[src, a_exit] = True
                else:
                    ok = np.zeros((A, B, C), dtype=bool)
                    da, dc = on[s2], rest[s2]
                    if da < A and g < B and dc < C:
                        ok[: A - da, : B - g, : C - dc] = nxt[s2, da:, g:, dc:]
                    cur[src] |= ok
    return R


def _counters_after(prob: Problem, t: int, c: tuple[int, int, int] | None, s_prev: int | None, s: int):
    """Counter tuple after choosing s at tick t (None if out of bounds)."""
    A, B, C = prob.dims
    da, dc = int(prob.inc_on[s]), int(prob.inc_rest[s])
    db = int(prob.inc_leap[s_prev, s]) if s_prev is not None else 0
    if c is None or prob.is_measure_start(t):
        nc = (da, db, dc)
    else:
        nc = (c[0] + da, c[1] + db, c[2] + dc)
    if nc[0] >= A or nc[1] >= B or nc[2] >= C:
        return None
    return nc


def _walk(prob: Problem, R: list[np.ndarray], choose) -> tuple[list[int], float]:
    states: list[int] = []
    c = None
    s_prev = None
    total = 0.0
    for t in range(prob.T):
        options, scores, counters = [], [], []
        cand = np.flatnonzero(prob.node_ok[t]) if s_prev is None else np.flatnonzero(
            prob.node_ok[t] & prob.trans_ok[s_prev])
        for s in cand:
            nc = _counters_after(prob, t, c, s_prev, int(s))
            if nc is not None and R[t][s, nc[0], nc[1], nc[2]]:
                options.append(int(s))
                scores.append(prob.step_score(t, s_prev, int(s)))
                counters.append(nc)
        if not options:
            raise RuntimeError(f"reachability violated at t={t}")  # cannot happen if R is correct
        k = choose(np.array(scores))
        s_prev, c = options[k], counters[k]
        states.append(s_prev)
        total += scores[k]
    return states, total


def can_start(prob: Problem, R: list[np.ndarray]) -> bool:
    """True if some first state, with its actual counters, can be completed."""
    return any(
        R[0][s, prob.inc_on[s], 0, prob.inc_rest[s]] for s in np.flatnonzero(prob.node_ok[0])
    )


def _infeasible(name: str, t0: float) -> Solution:
    return Solution(name, "infeasible", None, NEG_INF, time.perf_counter() - t0)


def greedy(prob: Problem, R: list[np.ndarray] | None = None) -> Solution:
    t0 = time.perf_counter()
    if not prob.g1_valid():
        return _infeasible("greedy", t0)
    R = R if R is not None else reachability(prob)
    if not can_start(prob, R):
        return _infeasible("greedy", t0)
    states, score = _walk(prob, R, lambda sc: int(np.argmax(sc)))
    return Solution("greedy", "feasible", states, score, time.perf_counter() - t0)


def sample(prob: Problem, kind: str, n: int = 100, seed: int = SEED,
           R: list[np.ndarray] | None = None) -> list[Solution]:
    """kind = "uniform" (equal probability) or "local_norm" (proportional to exp(step score)).

    "local_norm" is the locally normalised sampler, called "Markov sampling" in the first
    drafts: at every tick it normalises exp(step score) over the completable next states.
    It ignores how much probability lies behind each choice, so it does not draw from
    p(x) ~ exp(J(x)); it is an approximation. src/sampling.py draws from it exactly.
    """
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
        states, score = _walk(prob, R, choose)
        out.append(Solution(kind, "feasible", states, score, time.perf_counter() - ts))
    return out
