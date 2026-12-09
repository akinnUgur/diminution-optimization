"""Event model: problem definition, compiled scores, decode.

A melody is a sequence of events that tile [0, T) without gaps:

    event = (start, dur, kind, pitch),  kind "ON" (a note) or "REST",  1 <= dur <= d_max,
            a rest's pitch is the memory (the last note's pitch), as in the grid model.

Rules (the grid model's L1-L6 in event form): the first event is a note at tick 0; on every
skeleton tick a note with the skeleton pitch starts, and no event runs over a skeleton tick;
pitches in P; |pitch - memory| <= max_leap (not for the first note); no rest after a rest
(two rests in a row are one longer rest, so every melody has exactly one event sequence).

The solvers work on a DAG with two kinds of nodes:

    B(t, m, r)   a new event starts at tick t; memory pitch m; r = 1 if the last event was a rest
    U(t, p)      a note of pitch p starts at tick t

    B(t, m, r) -> U(t, p)          trans[m, p] (t > 0) + kind_note[t, r]       "choose the pitch"
    U(t, p)    -> B(t + d, p, 0)   dur_note[t, d] + E[t, d, p]                 "choose the duration"
    B(t, m, 0) -> B(t + d, m, 1)   kind_rest[t] + dur_rest[t, d]               "rest for d ticks"

All rhythm scores below already carry the weight w_R and E carries lam. Objective
J = M + w_R R + lam E with

    rhythm = "event"  R = sum over events of  log P(kind | previous kind, row, pos) + log P(d | kind, pos)
                      (P(rest | previous note) = rho(row, pos); after a rest a note is certain)
    rhythm = "grid"   R = the grid model's R summed over each event's ticks (a bridge to the grid
                      model: with d_max >= T both models have the same optimum and log Z)

Global constraints per measure b (an event belongs to the measure it starts in):
    G1 exactly K notes, G2 at most max_big_leaps big leaps, G3 at most max_rests rest events.
An event may run over a bar line; under G1 the measure it leaves must already have K notes,
and it may not cover a whole later measure (that measure would have 0 notes).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from ..config import D_MAX
from ..data import Theme
from ..model import NEG_INF, Config, Solution, pitch_set   # noqa: F401  (Solution re-exported)
from ..tables import PHRASE
from .tables import EventTables

NOTE, REST = "ON", "REST"
RHYTHMS = ("event", "grid")
Event = tuple[int, int, str, int]          # (start, dur, kind, pitch)


@dataclass
class EventConfig(Config):
    rhythm: str = "event"                  # "event" (kind + duration model) or "grid" (bridge)
    d_max: int = D_MAX                     # longest event in ticks
    model: ClassVar[str] = "event"

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.rhythm not in RHYTHMS:
            raise ValueError(f"unknown rhythm {self.rhythm!r}, expected one of {RHYTHMS}")
        if self.d_max < 1:
            raise ValueError("d_max must be >= 1")
        if self.rest != "none":
            raise ValueError("the grid model's rest term (E7) does not exist in the event model: rest='none'")

    def local_only(self) -> EventConfig:
        return EventConfig(**{**self.__dict__, "G1": False, "G2": False, "G3": False})


class EventProblem:
    """One theme + event tables + config, compiled into score arrays over (tick, duration, pitch)."""

    model = "event"

    def __init__(self, theme: Theme, tables: EventTables, cfg: EventConfig, P: list[int] | None = None):
        if not isinstance(cfg, EventConfig):
            raise TypeError("EventProblem needs an EventConfig")
        self.theme, self.tables, self.cfg = theme, tables, cfg
        self.mode = theme.mode
        self.Q = tables.Q
        self.n_measures = theme.n_measures
        self.T = theme.n_measures * self.Q
        self.D = cfg.d_max
        self.first_full = 0          # themes have their pick-up cut off (src/data.py): measure 0 is full

        self.sounding: list[int | None] = [None] * self.T
        for n in theme.notes:
            for t in range(n.start, min(n.start + n.dur, self.T)):
                self.sounding[t] = n.pitch
        if cfg.match == "onset":
            target = {n.start: n.pitch for n in theme.notes if 0 <= n.start < self.T}
        elif cfg.match == "sounding":
            target = {t: p for t, p in enumerate(self.sounding) if p is not None}
        else:
            raise ValueError(f"unknown match definition {cfg.match!r}")
        self.match_target = {t: p for t, p in target.items() if not self.is_strong(t)}

        self.P = list(P) if P is not None else pitch_set(theme.pitches(), self.mode, cfg.pad)
        self.nP = len(self.P)
        self.S = 2 * self.nP                       # boundary states (memory, last kind) per tick
        self.skeleton = {t: self.sounding[t] for t in range(self.T)
                         if self.is_strong(t) and self.sounding[t] is not None}
        skel = [self.skeleton[t] for t in sorted(self.skeleton)]
        self.max_leap = max([cfg.min_max_leap, *[abs(a - b) for a, b in zip(skel, skel[1:])]])

        A = cfg.K + 1 if cfg.G1 else 1
        B = cfg.max_big_leaps + 1 if cfg.G2 else 1
        C = cfg.max_rests + 1 if cfg.G3 else 1
        self.dims = (A, B, C)
        self.a_exit = cfg.K if cfg.G1 else 0
        self.inc_on = 1 if cfg.G1 else 0
        self.inc_rest = 1 if cfg.G3 else 0
        self._compile()

    # -- grid helpers ------------------------------------------------------------
    def is_strong(self, t: int) -> bool:
        return t % self.Q in (0, self.Q // 2)

    def is_measure_start(self, t: int) -> bool:
        return t % self.Q == 0

    def row(self, t: int) -> int:
        return (t // self.Q - self.first_full) % PHRASE

    def crosses(self, t: int, d: int) -> bool:
        """True if the event [t, t + d) ends at or runs over the end of the measure it starts in."""
        return t + d >= (t // self.Q + 1) * self.Q

    def pidx(self, pitch: int) -> int:
        return self.P.index(pitch)

    # -- compiled scores -----------------------------------------------------------
    def _compile(self) -> None:
        T, Q, D, nP, cfg, tab = self.T, self.Q, self.D, self.nP, self.cfg, self.tables
        P = np.array(self.P)
        w = cfg.w_R

        legal = np.abs(P[:, None] - P[None, :]) <= self.max_leap
        lp = np.array([[tab.log_p(self.mode, int(a), int(b)) for b in P] for a in P])
        self.trans = np.where(legal, lp, NEG_INF)                       # (nP, nP), from m to p
        self.big = legal & (np.abs(P[:, None] - P[None, :]) > cfg.big_leap) & cfg.G2
        self.leap_group = self.big.astype(int)

        self.note_ok = np.ones((T, nP), dtype=bool)
        for t, p in self.skeleton.items():
            self.note_ok[t] = P == p
        self.rest_ok = np.ones(T, dtype=bool)
        self.rest_ok[0] = False
        for t in self.skeleton:
            self.rest_ok[t] = False

        # span[t, d]: the event [t, t + d) fits (t + d <= T, d <= D) and runs over no skeleton
        # tick; under G1 it also covers no whole later measure.
        skel = np.zeros(T + 1, dtype=bool)
        skel[list(self.skeleton)] = True
        span = np.zeros((T, D + 1), dtype=bool)
        for t in range(T):
            for d in range(1, D + 1):
                if t + d > T or skel[t + 1:t + d].any():
                    break
                if cfg.G1 and t + d >= (t // Q + 2) * Q:
                    break
                span[t, d] = True
        self.span = span

        log_r = np.array([tab.log_r(t % Q) for t in range(T)])
        log_nr = np.array([tab.log_not_r(t % Q) for t in range(T)])
        cum_nr = np.concatenate([[0.0], np.cumsum(log_nr)])             # sum of log(1 - r) over [a, b)

        kind_note = np.zeros((T, 2))
        kind_rest = np.full(T, NEG_INF)
        dur_note = np.full((T, D + 1), NEG_INF)
        dur_rest = np.full((T, D + 1), NEG_INF)
        for t in range(T):
            pos, row = t % Q, self.row(t)
            ds = np.flatnonzero(span[t])
            if cfg.rhythm == "event":
                kind_note[t] = (0.0, 0.0) if t == 0 else (tab.log_not_rho(row, pos), 0.0)
                if self.rest_ok[t]:
                    kind_rest[t] = tab.log_rho(row, pos)
                for d in ds:
                    dur_note[t, d] = tab.log_dur(NOTE, pos, int(d))
                    if self.rest_ok[t]:
                        dur_rest[t, d] = tab.log_dur(REST, pos, int(d))
            else:
                kind_note[t] = log_r[t]
                if self.rest_ok[t]:
                    kind_rest[t] = 0.0
                for d in ds:
                    dur_note[t, d] = cum_nr[t + d] - cum_nr[t + 1]
                    if self.rest_ok[t]:
                        dur_rest[t, d] = cum_nr[t + d] - cum_nr[t]
        self.kind_note = kind_note * w
        self.kind_rest = np.where(np.isfinite(kind_rest), kind_rest * w, NEG_INF)
        self.dur_note = np.where(np.isfinite(dur_note), dur_note * w, NEG_INF)
        self.dur_rest = np.where(np.isfinite(dur_rest), dur_rest * w, NEG_INF)

        # E[t, d, p] = lam * number of E ticks in [t, t + d) whose theme pitch is p
        hit = np.zeros((T + 1, nP))
        for t, p in self.match_target.items():
            if p in self.P:
                hit[t + 1, self.pidx(p)] = 1.0
        cum = np.cumsum(hit, axis=0)                                     # cum[t] = hits in [0, t)
        E = np.zeros((T, D + 1, nP))
        for t in range(T):
            hi = min(T, t + D)
            E[t, 1:hi - t + 1] = cum[t + 1:hi + 1] - cum[t]
        self.E = E * cfg.lam if cfg.lam != 0.0 else E * 0.0

    # -- feasibility ---------------------------------------------------------------
    def skeleton_per_measure(self) -> list[int]:
        out = [0] * self.n_measures
        for t in self.skeleton:
            out[t // self.Q] += 1
        return out

    def g1_valid(self) -> bool:
        if not self.cfg.G1:
            return True
        return self.cfg.K >= 1 and all(c <= self.cfg.K <= self.Q for c in self.skeleton_per_measure())

    # -- melodies ------------------------------------------------------------------
    def decode(self, events: list[Event]) -> list[tuple[int, str]]:
        """Events -> the grid model's per-tick (pitch, ON / HOLD / REST) list."""
        out: list[tuple[int, str]] = []
        for _, d, kind, p in events:
            out += [(int(p), "ON")] + [(int(p), "HOLD")] * (d - 1) if kind == NOTE else [(int(p), "REST")] * d
        return out

    @staticmethod
    def events_from_decoded(mel: list[tuple[int, str]]) -> list[Event]:
        """Per-tick (pitch, kind) -> events (a run of REST ticks is one rest event)."""
        ev: list[list] = []
        for t, (p, k) in enumerate(mel):
            if k == "ON":
                ev.append([t, 1, NOTE, p])
            elif k == "HOLD" and ev and ev[-1][2] == NOTE:
                ev[-1][1] += 1
            elif k == "REST" and ev and ev[-1][2] == REST:
                ev[-1][1] += 1
            elif k == "REST":
                ev.append([t, 1, REST, p])
            else:
                raise ValueError(f"t={t}: HOLD after {ev[-1][2] if ev else 'nothing'}")
        return [tuple(e) for e in ev]

    def score(self, events: list[Event]) -> float:
        """J of an event sequence from the compiled arrays; -inf if it breaks a local rule."""
        total, t, m, r = 0.0, 0, None, 0
        for start, d, kind, p in events:
            if start != t or not 1 <= d <= self.D or not self.span[t, d]:
                return NEG_INF
            if kind == NOTE:
                if p not in self.P or not self.note_ok[t, self.pidx(p)]:
                    return NEG_INF
                i = self.pidx(p)
                total += self.kind_note[t, r] + self.dur_note[t, d] + self.E[t, d, i]
                if m is not None:
                    total += self.trans[self.pidx(m), i]
                m, r = p, 0
            else:
                if r == 1 or m is None or p != m:
                    return NEG_INF
                total += self.kind_rest[t] + self.dur_rest[t, d]
                r = 1
            t += d
        return float(total) if t == self.T else NEG_INF

    def counters_ok(self, events: list[Event]) -> bool:
        """G1-G3 of an event sequence (independent of the solvers' counter bookkeeping)."""
        cfg, Q = self.cfg, self.Q
        for b in range(self.n_measures):
            evs = [e for e in events if e[0] // Q == b]
            notes = [e for e in evs if e[2] == NOTE]
            if cfg.G1 and len(notes) != cfg.K:
                return False
            if cfg.G3 and sum(e[2] == REST for e in evs) > cfg.max_rests:
                return False
        if cfg.G2:
            leaps = [0] * self.n_measures
            prev = None
            for s, _, kind, p in events:
                if kind == NOTE:
                    if prev is not None and abs(p - prev) > cfg.big_leap:
                        leaps[s // Q] += 1
                    prev = p
            if max(leaps) > cfg.max_big_leaps:
                return False
        return True
