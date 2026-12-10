"""Event tables: rest decision and duration distributions, counted from the 4/4 training corpus.

A training melody is cut into events: its notes, and a rest event for every gap between two notes
(and after the last note up to the end of the piece). For every event:

    position  = start mod Q,  row = (start // Q - first_full) mod PHRASE
                (first_full = 1 if the melody has a pick-up, as in the E8 rest table)

    rho(row, pos)        = P(the event is a rest | the previous event is a note)
                           (after a rest the next event is always a note: two rests in a row
                           would be one longer rest)
    P(d | note, pos)     add-alpha over d = 1..D
    P(d | rest, pos)     add-alpha over d = 1..D

Events longer than D are left out of the duration counts (7 of 96,594 notes for D = 16).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..config import D_MAX, TICKS_PER_MEASURE
from ..tables import PHRASE, RHYTHM_EPS, Tables

NOTE, REST = "ON", "REST"


def melody_events(notes, pad_left: int, end: int) -> list[tuple[int, int, str]]:
    """(start, dur, kind) events of an aligned training melody: notes and the gaps between them."""
    notes = sorted((int(s), int(d)) for s, d, _ in notes)
    out: list[tuple[int, int, str]] = []
    for i, (s, d) in enumerate(notes):
        out.append((s, d, NOTE))
        nxt = notes[i + 1][0] if i + 1 < len(notes) else end
        if nxt > s + d:
            out.append((s + d, nxt - s - d, REST))
    return out


@dataclass
class EventTables(Tables):
    # (PHRASE, Q): events right after a note, and how many of them are rests
    after_note: np.ndarray | None = None
    rest_after_note: np.ndarray | None = None
    # (Q, D): duration counts by start position, column d - 1 = duration d
    dur_note: np.ndarray | None = None
    dur_rest: np.ndarray | None = None

    @property
    def D(self) -> int:
        return self.dur_note.shape[1]

    def rho(self, row: int, pos: int) -> float:
        n = self.after_note[row % PHRASE, pos]
        return float(np.clip(self.rest_after_note[row % PHRASE, pos] / max(n, 1), RHYTHM_EPS, 1 - RHYTHM_EPS))

    def log_rho(self, row: int, pos: int) -> float:
        return math.log(self.rho(row, pos))

    def log_not_rho(self, row: int, pos: int) -> float:
        return math.log(1.0 - self.rho(row, pos))

    def log_dur(self, kind: str, pos: int, d: int) -> float:
        """log P(d | kind, pos), add-alpha over 1..D; -inf for d outside 1..D."""
        if not 1 <= d <= self.D:
            return -math.inf
        c = self.dur_note if kind == NOTE else self.dur_rest
        row = c[pos]
        return math.log((row[d - 1] + self.alpha) / (row.sum() + self.alpha * self.D))

    # -- io ------------------------------------------------------------------
    def save_event_counts(self, path: Path) -> None:
        d = {name: getattr(self, name).astype(int).tolist()
             for name in ("after_note", "rest_after_note", "dur_note", "dur_rest")}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(d, f)

    @staticmethod
    def load(path: Path | None = None, base: Tables | None = None) -> EventTables:
        """Event counts from path (default config.EVENT_TABLES_PATH) on top of the grid tables."""
        from ..config import EVENT_TABLES_PATH

        base = base if base is not None else Tables.load()
        with open(path or EVENT_TABLES_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return EventTables(**base.__dict__, **{k: np.array(v, dtype=float) for k, v in d.items()})


def count_event_tables(rhythm_data, base: Tables, Q: int = TICKS_PER_MEASURE, D: int = D_MAX) -> EventTables:
    """rhythm_data: iterable of (aligned notes [[start, dur, pitch], ...], pad_left, end), as for
    tables.count_tables; base: the grid tables (pitch bigrams, alpha) the event counts extend."""
    after_note = np.zeros((PHRASE, Q))
    rest_after_note = np.zeros((PHRASE, Q))
    dur_note = np.zeros((Q, D))
    dur_rest = np.zeros((Q, D))
    for notes, pad_left, end in rhythm_data:
        first_full = 1 if pad_left > 0 else 0
        prev = None
        for s, d, kind in melody_events(notes, pad_left, end):
            pos, row = s % Q, (s // Q - first_full) % PHRASE
            if prev == NOTE:
                after_note[row, pos] += 1
                rest_after_note[row, pos] += kind == REST
            if d <= D:
                (dur_note if kind == NOTE else dur_rest)[pos, d - 1] += 1
            prev = kind
    return EventTables(**base.__dict__, after_note=after_note, rest_after_note=rest_after_note,
                       dur_note=dur_note, dur_rest=dur_rest)
