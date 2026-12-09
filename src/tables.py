"""Pitch bigram tables (major / minor), the metric-position rhythm table and the rest table (E7)."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import TICKS_PER_MEASURE

RHYTHM_EPS = 1e-6   # keeps log r and log(1 - r) finite
PHRASE = 4          # rest model: measures per phrase, counted from the first full measure
_ON, _HOLD, _REST = 0, 1, 2   # state kinds, as in src.model
REST_MODELS = ("none", "measure", "phrase")


@dataclass
class Tables:
    lo: int                         # lowest MIDI pitch of the table range
    hi: int                         # highest MIDI pitch of the table range
    counts: dict[str, np.ndarray]   # mode -> (N, N) bigram counts, row = from, col = to
    alpha: float
    onsets: np.ndarray              # (Q,) note starts per metric position
    counted: np.ndarray             # (Q,) observed ticks per metric position
    # Rest model (E7), shape (PHRASE, Q): row = measure index (from the first full measure) mod
    # PHRASE, column = metric position. off = observed ticks without an onset, rest = those of
    # them where no note sounds. None for tables built before the rest model.
    rest_ticks: np.ndarray | None = None
    off_ticks: np.ndarray | None = None

    # -- pitch -------------------------------------------------------------
    @property
    def n_pitches(self) -> int:
        return self.hi - self.lo + 1

    def log_p(self, mode: str, a: int, b: int) -> float:
        """log P_pitch(b | a): add-alpha over all semitones of [lo, hi]."""
        c = self.counts[mode]
        n = self.n_pitches
        row_total = float(c[a - self.lo].sum()) if self.lo <= a <= self.hi else 0.0
        cnt = float(c[a - self.lo, b - self.lo]) if (self.lo <= a <= self.hi and self.lo <= b <= self.hi) else 0.0
        return math.log((cnt + self.alpha) / (row_total + self.alpha * n))

    # -- rhythm ------------------------------------------------------------
    @property
    def Q(self) -> int:
        return len(self.onsets)

    def r(self, pos: int) -> float:
        return float(np.clip(self.onsets[pos] / max(self.counted[pos], 1), RHYTHM_EPS, 1 - RHYTHM_EPS))

    def log_r(self, pos: int) -> float:
        return math.log(self.r(pos))

    def log_not_r(self, pos: int) -> float:
        return math.log(1.0 - self.r(pos))

    # -- rests (E7) ----------------------------------------------------------
    def q(self, pos: int, bar: int, rest: str) -> float:
        """P(rest | no onset) at metric position pos of measure bar (0 = first full measure).
        rest = "phrase": per (bar mod PHRASE, pos); "measure": rows pooled, per pos only."""
        if self.rest_ticks is None or self.off_ticks is None:
            raise ValueError("tables have no rest counts; rebuild with python -m src.data")
        if rest == "phrase":
            num, den = self.rest_ticks[bar % PHRASE, pos], self.off_ticks[bar % PHRASE, pos]
        elif rest == "measure":
            num, den = self.rest_ticks[:, pos].sum(), self.off_ticks[:, pos].sum()
        else:
            raise ValueError(f"unknown rest model {rest!r}")
        return float(np.clip(num / max(den, 1), RHYTHM_EPS, 1 - RHYTHM_EPS))

    def rest_term(self, kind: int, pos: int, bar: int, rest: str) -> float:
        """Extra rhythm log-score of a tick: 0 for ON or rest = "none", log(1 - q) for HOLD,
        log q for REST (P(REST) = P(no onset) * q)."""
        if rest not in REST_MODELS:
            raise ValueError(f"unknown rest model {rest!r}")
        if rest == "none" or kind == _ON:
            return 0.0
        q = self.q(pos, bar, rest)
        return math.log(q) if kind == _REST else math.log(1.0 - q)

    # -- io ----------------------------------------------------------------
    def save(self, path: Path) -> None:
        d = {
            "lo": self.lo,
            "hi": self.hi,
            "alpha": self.alpha,
            "counts": {m: c.astype(int).tolist() for m, c in self.counts.items()},
            "rhythm_onsets": self.onsets.astype(int).tolist(),
            "rhythm_counted": self.counted.astype(int).tolist(),
        }
        if self.rest_ticks is not None and self.off_ticks is not None:
            d["rest_ticks"] = self.rest_ticks.astype(int).tolist()
            d["off_ticks"] = self.off_ticks.astype(int).tolist()
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f)

    @staticmethod
    def load(path: Path | None = None) -> Tables:
        from .config import TABLES_PATH

        with open(path or TABLES_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return Tables(
            lo=d["lo"],
            hi=d["hi"],
            counts={m: np.array(c, dtype=float) for m, c in d["counts"].items()},
            alpha=d["alpha"],
            onsets=np.array(d["rhythm_onsets"], dtype=float),
            counted=np.array(d["rhythm_counted"], dtype=float),
            rest_ticks=np.array(d["rest_ticks"], dtype=float) if "rest_ticks" in d else None,
            off_ticks=np.array(d["off_ticks"], dtype=float) if "off_ticks" in d else None,
        )


def count_tables(bigram_data, rhythm_data, alpha: float, Q: int = TICKS_PER_MEASURE) -> Tables:
    """Count the tables.

    bigram_data: iterable of (mode, onset pitch list). Rests are already
        skipped, so consecutive entries are consecutive notes.
    rhythm_data: iterable of (aligned notes [[start, dur, pitch], ...], pad_left, end);
        ticks in [pad_left, end) are observed, anacrusis padding is not.
    """
    bigram_data = list(bigram_data)
    all_p = [p for _, ps in bigram_data for p in ps]
    lo, hi = min(all_p), max(all_p)
    n = hi - lo + 1
    counts = {"major": np.zeros((n, n)), "minor": np.zeros((n, n))}
    for mode, ps in bigram_data:
        c = counts[mode]
        for a, b in zip(ps, ps[1:]):
            c[a - lo, b - lo] += 1

    onsets = np.zeros(Q)
    counted = np.zeros(Q)
    rest_ticks = np.zeros((PHRASE, Q))
    off_ticks = np.zeros((PHRASE, Q))
    for notes, pad_left, end in rhythm_data:
        for t in range(pad_left, end):
            counted[t % Q] += 1
        for s, _, _ in notes:
            onsets[s % Q] += 1
        kind = {}                                   # tick -> ON / HOLD; absent = rest
        for s, d, _ in notes:
            for t in range(s, s + d):
                kind[t] = _HOLD
        for s, _, _ in notes:
            kind[s] = _ON
        first_full = 1 if pad_left > 0 else 0      # an anacrusis fills the end of measure 0
        for t in range(pad_left, end):
            k = kind.get(t, _REST)
            if k == _ON:
                continue
            row = (t // Q - first_full) % PHRASE
            off_ticks[row, t % Q] += 1
            rest_ticks[row, t % Q] += k == _REST
    return Tables(lo, hi, counts, alpha, onsets, counted, rest_ticks, off_ticks)
