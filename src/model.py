"""Problem definition: pitch set P, states S, skeleton, scores and constraints.

A melody is one state per tick. State index s = 3 * i + kind, where i indexes
P and kind is ON / HOLD / REST. mem(s) = P[i] for every kind.

Objective (maximised): J = sum_t node[t, s_t] + sum_{t>=1} trans[s_{t-1}, s_t]
    node  = w_R * (log r(pos) if ON else log(1 - r(pos))  [+ rest term, cfg.rest != "none"])  +  lam * match
    rest term (E8) = log(1 - q) for HOLD, log q for REST, q = P(rest | no onset) from the corpus
    match = 1 on a weak-beat tick where the theme starts a note and the variation sounds its pitch
            (cfg.match = "sounding": on every weak-beat tick where it sounds the theme's sounding pitch, v1)
    trans = log P_pitch(p' | mem(s)) if s' is ON else 0
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .config import scale_of
from .data import Theme
from .tables import REST_MODELS, Tables

ON, HOLD, REST = 0, 1, 2
KIND_NAMES = ("ON", "HOLD", "REST")
NEG_INF = -np.inf


@dataclass
class Config:
    K: int = 8                  # G1: exactly K onsets per measure
    lam: float = 0.0            # weight of the theme-match term E
    pad: int = 2                # pitch range = theme range +- pad scale notes
    w_R: float = 1.0            # weight of the rhythm term R
    G1: bool = True
    G2: bool = False
    G3: bool = False
    big_leap: int = 4           # G2: a leap is "big" if |interval| > big_leap semitones
    max_big_leaps: int = 2      # G2: per measure
    max_rests: int = 2          # G3: REST ticks per measure
    min_max_leap: int = 7       # L5: max_leap = max(min_max_leap, largest skeleton leap)
    match: str = "onset"        # E: "onset" = theme notes starting on weak beats (current, v2)
                                #    "sounding" = every weak-beat tick where the theme sounds (v1, ablation)
    rest: str = "none"          # rest model (E8): "none" = HOLD and REST score the same (paper's model),
                                #    "measure" = + log q / log(1 - q) with q per metric position,
                                #    "phrase" = q per (measure mod 4, metric position)

    def __post_init__(self) -> None:
        if self.rest not in REST_MODELS:
            raise ValueError(f"unknown rest model {self.rest!r}, expected one of {REST_MODELS}")

    def local_only(self) -> Config:
        """Same config without global constraints (DP-local / Viterbi)."""
        return Config(**{**self.__dict__, "G1": False, "G2": False, "G3": False})


@dataclass
class Solution:
    method: str
    status: str                         # optimal | feasible | infeasible | time_limit
    states: list[int] | None
    score: float                        # objective as reported by the method
    time: float = 0.0                   # seconds
    extra: dict = field(default_factory=dict)

    @property
    def feasible(self) -> bool:
        return self.states is not None


def pitch_set(theme_pitches: list[int], mode: str, pad: int) -> list[int]:
    """Scale notes within theme range +- pad scale steps, plus every theme pitch."""
    scale = scale_of(mode)
    lo, hi = min(theme_pitches), max(theme_pitches)

    def walk(p: int, step: int) -> int:
        found, edge = 0, p
        while found < pad:
            p += step
            if p % 12 in scale:
                found += 1
                edge = p
        return edge

    low, high = walk(lo, -1), walk(hi, +1)
    scale_notes = {p for p in range(low, high + 1) if p % 12 in scale}
    return sorted(scale_notes | set(theme_pitches))


class Problem:
    """One theme + tables + config, compiled into dense score / mask arrays."""

    def __init__(self, theme: Theme, tables: Tables, cfg: Config, P: list[int] | None = None):
        self.theme, self.tables, self.cfg = theme, tables, cfg
        self.mode = theme.mode
        self.Q = tables.Q
        self.T = theme.n_measures * self.Q
        self.n_measures = theme.n_measures

        self.sounding: list[int | None] = [None] * self.T
        for n in theme.notes:
            for t in range(n.start, min(n.start + n.dur, self.T)):
                self.sounding[t] = n.pitch

        # E target: tick -> theme pitch the variation is rewarded for sounding there (weak beats only)
        if cfg.match == "onset":
            target = {n.start: n.pitch for n in theme.notes if 0 <= n.start < self.T}
        elif cfg.match == "sounding":
            target = {t: p for t, p in enumerate(self.sounding) if p is not None}
        else:
            raise ValueError(f"unknown match definition {cfg.match!r}")
        self.match_target: dict[int, int] = {t: p for t, p in target.items() if not self.is_strong(t)}

        self.P = list(P) if P is not None else pitch_set(theme.pitches(), self.mode, cfg.pad)
        self.nP = len(self.P)
        self.S = 3 * self.nP
        self.pitch_of = np.array([self.P[s // 3] for s in range(self.S)])
        self.kind_of = np.array([s % 3 for s in range(self.S)])

        self.skeleton: dict[int, int] = {
            t: self.sounding[t] for t in range(self.T) if self.is_strong(t) and self.sounding[t] is not None
        }
        skel = [self.skeleton[t] for t in sorted(self.skeleton)]
        jumps = [abs(a - b) for a, b in zip(skel, skel[1:])]
        self.max_leap = max([cfg.min_max_leap, *jumps])

        self._build_nodes()
        self._build_transitions()
        self._build_counters()

    # -- grid ------------------------------------------------------------------
    def is_strong(self, t: int) -> bool:
        return t % self.Q in (0, self.Q // 2)

    def is_measure_start(self, t: int) -> bool:
        return t % self.Q == 0

    def state(self, pitch: int, kind: int) -> int:
        return 3 * self.P.index(pitch) + kind

    def decode(self, states: list[int]) -> list[tuple[int, str]]:
        return [(int(self.pitch_of[s]), KIND_NAMES[self.kind_of[s]]) for s in states]

    # -- scores ----------------------------------------------------------------
    def _build_nodes(self) -> None:
        T, S, cfg, tab = self.T, self.S, self.cfg, self.tables
        ok = np.ones((T, S), dtype=bool)
        ok[0, self.kind_of != ON] = False          # a melody starts with a note
        for t, p in self.skeleton.items():          # L2
            ok[t, :] = False
            ok[t, self.state(p, ON)] = True
        score = np.zeros((T, S))
        for t in range(T):
            pos = t % self.Q
            score[t] = np.where(self.kind_of == ON, tab.log_r(pos), tab.log_not_r(pos)) * cfg.w_R
            if cfg.rest != "none":
                extra = [tab.rest_term(k, pos, t // self.Q, cfg.rest) for k in (ON, HOLD, REST)]
                score[t] += np.array(extra)[self.kind_of] * cfg.w_R
            th = self.match_target.get(t)
            if th is not None and cfg.lam != 0.0:
                match = (self.kind_of != REST) & (self.pitch_of == th)
                score[t] += cfg.lam * match
        self.node_ok = ok
        self.node_score = np.where(ok, score, NEG_INF)

    def _build_transitions(self) -> None:
        S = self.S
        ok = np.zeros((S, S), dtype=bool)
        score = np.zeros((S, S))
        big = np.zeros((S, S), dtype=bool)
        for s in range(S):
            mem = self.pitch_of[s]
            for s2 in range(S):
                p2, k2 = self.pitch_of[s2], self.kind_of[s2]
                if k2 == ON:                                    # L5
                    if abs(p2 - mem) <= self.max_leap:
                        ok[s, s2] = True
                        score[s, s2] = self.tables.log_p(self.mode, int(mem), int(p2))
                        big[s, s2] = abs(p2 - mem) > self.cfg.big_leap
                elif k2 == HOLD:                                # L6
                    ok[s, s2] = p2 == mem and self.kind_of[s] in (ON, HOLD)
                else:                                           # REST, L6
                    ok[s, s2] = p2 == mem
        self.trans_ok = ok
        self.trans_score = np.where(ok, score, NEG_INF)
        self.big_leap = big & ok

    def _build_counters(self) -> None:
        cfg = self.cfg
        self.dims = (
            cfg.K + 1 if cfg.G1 else 1,
            cfg.max_big_leaps + 1 if cfg.G2 else 1,
            cfg.max_rests + 1 if cfg.G3 else 1,
        )
        self.inc_on = ((self.kind_of == ON) & cfg.G1).astype(int)
        self.inc_rest = ((self.kind_of == REST) & cfg.G3).astype(int)
        self.inc_leap = (self.big_leap & cfg.G2).astype(int)

    # -- helpers -----------------------------------------------------------------
    def skeleton_per_measure(self) -> list[int]:
        out = [0] * self.n_measures
        for t in self.skeleton:
            out[t // self.Q] += 1
        return out

    def g1_valid(self) -> bool:
        """Spec 4.2: (skeleton notes in measure) <= K <= Q for every measure."""
        if not self.cfg.G1:
            return True
        return self.cfg.K >= 1 and all(c <= self.cfg.K <= self.Q for c in self.skeleton_per_measure())

    def score(self, states: list[int]) -> float:
        """Objective of a state sequence using the compiled arrays."""
        total = float(self.node_score[0, states[0]])
        for t in range(1, self.T):
            total += float(self.trans_score[states[t - 1], states[t]] + self.node_score[t, states[t]])
        return total

    def step_score(self, t: int, s_prev: int | None, s: int) -> float:
        base = float(self.node_score[t, s])
        return base if s_prev is None else base + float(self.trans_score[s_prev, s])
