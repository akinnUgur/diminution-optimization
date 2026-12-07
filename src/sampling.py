"""Exact constrained sampling on the counter DP's lattice (forward filtering, backward sampling).

The counter DP maximises J over the valid melodies (L1-L6, G1-G3). Sampling draws a valid
melody x with probability

    p_tau(x) = exp(J(x) / tau) / Z_tau,        Z_tau = sum over valid x of exp(J(x) / tau)

using the same extended states (s, c1, c2, c3) and the same transitions as solve_dp:
the forward pass replaces max by log-sum-exp (scores scaled by 1/tau), giving

    alpha[t][s, c] = log of the sum of exp(score / tau) over all valid prefixes ending in (t, s, c),

and the backward pass draws the last state from alpha[T-1] (with c1 = K) and each
predecessor with probability proportional to exp(alpha[t-1][prev] + trans[prev, s] / tau).
Every draw is therefore valid and distributed exactly as p_tau (no rejection).

    tau -> 0   all mass on the optimum: the sample is the DP solution (ties shared equally)
    tau = 1    the model's own distribution: p(x) proportional to exp(J(x)), J = log-probabilities
    tau > 1    flatter than the model

The baseline baselines.sample(kind="local_norm") ("Markov sampling" in the first drafts) instead normalises exp(step score)
over the completable next states at every tick. That ignores how much probability mass
lies behind each choice, so it does not draw from p_1: it is a locally normalised
approximation.

Cost: one forward pass, O(T |S|^2 (K+1)) like the DP, then O(T |S|) per sample.
"""

from __future__ import annotations

import time

import numpy as np

from .config import SEED
from .model import NEG_INF, Problem, Solution


def _lse(a: np.ndarray, axis=None) -> np.ndarray:
    """log(sum(exp(a))) along axis; -inf where every term is -inf."""
    m = np.max(a, axis=axis, keepdims=True)
    m_safe = np.where(np.isfinite(m), m, 0.0)
    with np.errstate(divide="ignore"):
        out = np.log(np.sum(np.exp(a - m_safe), axis=axis, keepdims=True)) + m_safe
    return out.reshape(()) if axis is None else np.squeeze(out, axis=axis)


def _shift(arr: np.ndarray, da: int, db: int, dc: int) -> np.ndarray:
    """out[a, b, c] = arr[a - da, b - db, c - dc] (-inf outside)."""
    out = np.full(arr.shape, NEG_INF)
    A, B, C = arr.shape
    if da < A and db < B and dc < C:
        out[da:, db:, dc:] = arr[: A - da, : B - db, : C - dc]
    return out


class ExactSampler:
    """Forward pass once per (problem, tau); then any number of exact samples."""

    def __init__(self, prob: Problem, tau: float = 1.0):
        if not tau > 0:
            raise ValueError("tau must be > 0 (tau -> 0 is the DP optimum: use solve_dp)")
        self.prob, self.tau = prob, float(tau)
        t0 = time.perf_counter()
        self.feasible = prob.g1_valid()
        self.log_Z = NEG_INF
        if self.feasible:
            self._forward()
            self.log_Z = float(_lse(self.alpha[-1][:, self.a_exit]))
            self.feasible = bool(np.isfinite(self.log_Z))
        self.forward_time = time.perf_counter() - t0

    def _forward(self) -> None:
        prob, inv = self.prob, 1.0 / self.tau
        cfg = prob.cfg
        S, T = prob.S, prob.T
        A, B, C = prob.dims
        self.a_exit = cfg.K if cfg.G1 else 0
        on, rest, leap = prob.inc_on, prob.inc_rest, prob.inc_leap
        groups = (0, 1) if cfg.G2 else (0,)
        node = np.where(prob.node_ok, prob.node_score * inv, NEG_INF)
        self.trans = np.where(prob.trans_ok, prob.trans_score * inv, NEG_INF)
        # predecessors of s2 per leap group (b-counter increment)
        self.src = {(s2, g): np.flatnonzero(prob.trans_ok[:, s2] & (leap[:, s2] == g))
                    for s2 in range(S) for g in groups}

        alpha = np.full((T, S, A, B, C), NEG_INF)
        for s in np.flatnonzero(prob.node_ok[0]):
            alpha[0, s, on[s], 0, rest[s]] = node[0, s]
        for t in range(1, T):
            prev = alpha[t - 1]
            boundary = prob.is_measure_start(t)
            if boundary:
                exit_lse = _lse(prev[:, self.a_exit].reshape(S, -1), axis=1)       # (S,)
            for s2 in np.flatnonzero(prob.node_ok[t]):
                col = self.trans[:, s2]
                acc = np.full((A, B, C), NEG_INF)
                for g in groups:
                    src = self.src[(s2, g)]
                    if src.size == 0:
                        continue
                    if boundary:
                        v = float(_lse(exit_lse[src] + col[src]))
                        cell = (on[s2], g, rest[s2])
                        if on[s2] < A and g < B and rest[s2] < C:
                            acc[cell] = np.logaddexp(acc[cell], v)
                    else:
                        sub = _lse(prev[src] + col[src][:, None, None, None], axis=0)   # (A, B, C)
                        acc = np.logaddexp(acc, _shift(sub, on[s2], g, rest[s2]))
                alpha[t, s2] = acc + node[t, s2]
        self.alpha = alpha

    # -- sampling ----------------------------------------------------------------
    def _draw(self, logw: np.ndarray, rng: np.random.Generator) -> int:
        cum = np.cumsum(np.exp(logw - np.max(logw)))
        return min(int(np.searchsorted(cum, rng.random() * cum[-1], side="right")), len(cum) - 1)

    def sample_states(self, rng: np.random.Generator) -> list[int]:
        prob = self.prob
        S, T = prob.S, prob.T
        A, B, C = prob.dims
        on, rest, leap = prob.inc_on, prob.inc_rest, prob.inc_leap

        last = self.alpha[-1][:, self.a_exit]                                    # (S, B, C)
        k = self._draw(last.ravel(), rng)
        s, b, c = np.unravel_index(k, last.shape)
        a = self.a_exit
        states = [0] * T
        states[-1] = int(s)
        for t in range(T - 1, 0, -1):
            s2 = states[t]
            prev = self.alpha[t - 1]
            if prob.is_measure_start(t):
                # the measure before ended with c1 = K; b, c of the new measure are this tick's own increments
                srcs = self.src[(s2, int(b))]
                logw = prev[srcs, self.a_exit] + self.trans[srcs, s2][:, None, None]   # (n, B, C)
                k = self._draw(logw.ravel(), rng)
                i, b, c = np.unravel_index(k, logw.shape)
                s, a = srcs[i], self.a_exit
            else:
                pa, pc = a - on[s2], c - rest[s2]
                cand, logw = [], []
                for g in ((0, 1) if prob.cfg.G2 else (0,)):
                    pb = b - g
                    if pa < 0 or pb < 0 or pc < 0:
                        continue
                    srcs = self.src[(s2, g)]
                    cand += [(int(x), pb) for x in srcs]
                    logw.append(prev[srcs, pa, pb, pc] + self.trans[srcs, s2])
                k = self._draw(np.concatenate(logw), rng)
                s, b = cand[k]
                a, c = pa, pc
            states[t - 1] = int(s)
        return states

    def sample(self, n: int = 100, seed: int = SEED) -> list[Solution]:
        name = f"exact_tau{self.tau:g}"
        if not self.feasible:
            return [Solution(name, "infeasible", None, NEG_INF, self.forward_time)]
        rng = np.random.default_rng(seed)
        out = []
        for _ in range(n):
            ts = time.perf_counter()
            states = self.sample_states(rng)
            out.append(Solution(name, "feasible", states, self.prob.score(states), time.perf_counter() - ts,
                                {"log_Z": self.log_Z, "tau": self.tau}))
        return out

    def log_prob(self, states: list[int]) -> float:
        """log p_tau(states) of a valid melody."""
        return self.prob.score(states) / self.tau - self.log_Z


def sample_exact(prob: Problem, tau: float = 1.0, n: int = 100, seed: int = SEED) -> list[Solution]:
    return ExactSampler(prob, tau).sample(n, seed)
