"""Exact constrained sampling on the event DAG (forward filtering, backward sampling).

Same extended nodes B(t, m, r, c) and U(t, p, c) and the same edges as src/event/dp.py; the
forward pass replaces max by log-sum-exp with every score divided by tau:

    alphaU[t][p, c]     log of the summed exp(J / tau) over all valid prefixes that start a note p at t
    alphaB[t][m, r, c]  the same for prefixes that tile [0, t)

The backward pass draws the end node B(T) from alphaB[T] and then each predecessor with
probability proportional to exp(alpha[predecessor] + edge / tau). Every draw is valid and
distributed exactly as p_tau(x) = exp(J(x) / tau) / Z_tau.
"""

from __future__ import annotations

import time

import numpy as np

from ..config import SEED
from ..model import NEG_INF, Solution
from ..sampling import _lse, _shift
from .dp import _groups
from .model import NOTE, REST, EventProblem


class ExactSampler:
    def __init__(self, prob: EventProblem, tau: float = 1.0):
        if not tau > 0:
            raise ValueError("tau must be > 0 (tau -> 0 is the DP optimum: use solve_dp)")
        self.prob, self.tau = prob, float(tau)
        t0 = time.perf_counter()
        self.feasible = prob.g1_valid()
        self.log_Z = NEG_INF
        if self.feasible:
            self._forward()
            self.log_Z = float(_lse(self.alphaB[prob.T][:, :, 0, 0, 0]))
            self.feasible = bool(np.isfinite(self.log_Z))
        self.forward_time = time.perf_counter() - t0

    def _forward(self) -> None:
        prob, inv = self.prob, 1.0 / self.tau
        T, nP = prob.T, prob.nP
        A, B, C = prob.dims
        ion, irest, a_exit = prob.inc_on, prob.inc_rest, prob.a_exit
        self.trans = prob.trans * inv
        self.kind_note = prob.kind_note * inv
        self.kind_rest = prob.kind_rest * inv
        self.dur_note = prob.dur_note * inv
        self.dur_rest = prob.dur_rest * inv
        self.E = prob.E * inv

        aB = [np.full((nP, 2, A, B, C), NEG_INF) for _ in range(T + 1)]
        aU = [np.full((nP, A, B, C), NEG_INF) for _ in range(T)]

        def push(t2, m, r, vals, crossing):
            tgt = aB[t2][m, r]
            if crossing:
                tgt[0, 0, 0] = np.logaddexp(tgt[0, 0, 0], _lse(vals[a_exit]))
            else:
                aB[t2][m, r] = np.logaddexp(tgt, vals)

        for t in range(T):
            U = aU[t]
            for p in np.flatnonzero(prob.note_ok[t]):
                if t == 0:
                    if ion < A:
                        U[p, ion, 0, 0] = self.kind_note[0, 0]
                    continue
                for g, ms in _groups(prob, p):
                    sub = aB[t][ms] + (self.trans[ms, p][:, None] + self.kind_note[t][None, :])[:, :, None, None, None]
                    U[p] = np.logaddexp(U[p], _shift(_lse(sub.reshape(-1, A, B, C), axis=0), ion, g, 0))
            for p in np.flatnonzero(np.isfinite(U).reshape(nP, -1).any(axis=1)):
                for d in np.flatnonzero(np.isfinite(prob.dur_note[t])):
                    push(t + d, p, 0, U[p] + self.dur_note[t, d] + self.E[t, d, p], prob.crosses(t, d))
            if t > 0 and prob.rest_ok[t]:
                for m in np.flatnonzero(np.isfinite(aB[t][:, 0]).reshape(nP, -1).any(axis=1)):
                    shifted = _shift(aB[t][m, 0], 0, 0, irest)
                    for d in np.flatnonzero(np.isfinite(prob.dur_rest[t])):
                        push(t + d, m, 1, shifted + self.kind_rest[t] + self.dur_rest[t, d], prob.crosses(t, d))
        self.alphaB, self.alphaU = aB, aU

    # -- sampling --------------------------------------------------------------------------
    @staticmethod
    def _draw(logw: np.ndarray, rng: np.random.Generator) -> int:
        cum = np.cumsum(np.exp(logw - np.max(logw)))
        return min(int(np.searchsorted(cum, rng.random() * cum[-1], side="right")), len(cum) - 1)

    def _into_B(self, t2: int, m: int, r: int, c: tuple) -> list[tuple]:
        """Predecessors of B(t2, m, r, c): (log weight, kind, t, node index tuple)."""
        prob = self.prob
        A, B, C = prob.dims
        out = []
        for d in range(1, min(prob.D, t2) + 1):
            t = t2 - d
            w_edge = (self.dur_note[t, d] + self.E[t, d, m]) if r == 0 else (self.kind_rest[t] + self.dur_rest[t, d])
            if not np.isfinite(w_edge):
                continue
            crossing = prob.crosses(t, d)
            if crossing and c != (0, 0, 0):
                continue
            if r == 0:
                arr = self.alphaU[t][m]
                cells = ([(prob.a_exit, b, cc) for b in range(B) for cc in range(C)] if crossing else [c])
                out += [(arr[cl] + w_edge, "U", t, (m, *cl)) for cl in cells if np.isfinite(arr[cl])]
            else:
                arr = self.alphaB[t][m, 0]
                if crossing:
                    cells = [(prob.a_exit, b, cc) for b in range(B) for cc in range(C) if cc + prob.inc_rest < C]
                else:
                    cells = [(c[0], c[1], c[2] - prob.inc_rest)] if c[2] - prob.inc_rest >= 0 else []
                out += [(arr[cl] + w_edge, "B", t, (m, 0, *cl)) for cl in cells if np.isfinite(arr[cl])]
        return out

    def _into_U(self, t: int, p: int, c: tuple) -> list[tuple]:
        prob = self.prob
        out = []
        for g, ms in _groups(prob, p):
            prev = (c[0] - prob.inc_on, c[1] - g, c[2])
            if min(prev) < 0:
                continue
            for m in ms:
                for r in (0, 1):
                    v = self.alphaB[t][(m, r, *prev)] + self.trans[m, p] + self.kind_note[t, r]
                    if np.isfinite(v):
                        out.append((v, "B", t, (int(m), r, *prev)))
        return out

    def sample_states(self, rng: np.random.Generator) -> list:
        prob = self.prob
        last = self.alphaB[prob.T][:, :, 0, 0, 0]
        k = self._draw(last.ravel(), rng)
        m, r = np.unravel_index(k, last.shape)
        node, t2 = ("B", (int(m), int(r), 0, 0, 0)), prob.T
        events = []
        while True:
            kind, idx = node
            if kind == "B":
                if t2 == 0:
                    break
                m, r, *c = idx
                cands = self._into_B(t2, m, r, tuple(c))
                k = self._draw(np.array([w for w, *_ in cands]), rng)
                _, pk, t, pidx = cands[k]
                events.append((t, t2 - t, NOTE if r == 0 else REST, prob.P[m]))
                node, t2 = (pk, pidx), t
            else:                                       # U(t2, p, c): the note's pitch choice
                p, *c = idx
                if t2 == 0:
                    break
                cands = self._into_U(t2, p, tuple(c))
                k = self._draw(np.array([w for w, *_ in cands]), rng)
                _, pk, t, pidx = cands[k]
                node = (pk, pidx)
        events.reverse()
        return events

    def sample(self, n: int = 100, seed: int = SEED) -> list[Solution]:
        name = f"exact_tau{self.tau:g}"
        if not self.feasible:
            return [Solution(name, "infeasible", None, NEG_INF, self.forward_time)]
        rng = np.random.default_rng(seed)
        out = []
        for _ in range(n):
            ts = time.perf_counter()
            ev = self.sample_states(rng)
            out.append(Solution(name, "feasible", ev, self.prob.score(ev), time.perf_counter() - ts,
                                {"log_Z": self.log_Z, "tau": self.tau}))
        return out

    def log_prob(self, events) -> float:
        return self.prob.score(events) / self.tau - self.log_Z


def sample_exact(prob: EventProblem, tau: float = 1.0, n: int = 100, seed: int = SEED) -> list[Solution]:
    return ExactSampler(prob, tau).sample(n, seed)
