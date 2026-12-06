"""Pitch bigram tables (major / minor) and the metric-position rhythm table."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .config import TICKS_PER_MEASURE

RHYTHM_EPS = 1e-6   # keeps log r and log(1 - r) finite


@dataclass
class Tables:
    lo: int                         # lowest MIDI pitch of the table range
    hi: int                         # highest MIDI pitch of the table range
    counts: dict[str, np.ndarray]   # mode -> (N, N) bigram counts, row = from, col = to
    alpha: float
    onsets: np.ndarray              # (Q,) note starts per metric position
    counted: np.ndarray             # (Q,) observed ticks per metric position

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
    for notes, pad_left, end in rhythm_data:
        for t in range(pad_left, end):
            counted[t % Q] += 1
        for s, _, _ in notes:
            onsets[s % Q] += 1
    return Tables(lo, hi, counts, alpha, onsets, counted)
