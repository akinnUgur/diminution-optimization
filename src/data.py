"""Corpus reading, filters, transposition, grid quantisation and train/test split.

Build the processed data (tables + test themes + data statistics) with::

    python -m src.data

The outputs (``data/processed/*.json`` and ``results/data_stats.csv``) are
committed, so experiments and tests do not need to re-parse the corpus.
"""

from __future__ import annotations

import csv
import json
import math
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path

from . import config
from .config import TICKS_PER_MEASURE as Q

# ---------------------------------------------------------------------------
# Theme: a monophonic melody on the Q = 16 grid
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Note:
    start: int      # tick
    dur: int        # ticks (>= 1)
    pitch: int      # MIDI, already transposed to C major / A minor


@dataclass(frozen=True)
class Theme:
    id: str
    source: str
    mode: str                       # "major" | "minor"
    notes: tuple[Note, ...]
    n_measures: int
    title: str = ""

    @property
    def T(self) -> int:
        return self.n_measures * Q

    def sounding(self) -> list[int | None]:
        """Pitch sounding at each tick (None = rest)."""
        out: list[int | None] = [None] * self.T
        for n in self.notes:
            for t in range(n.start, min(n.start + n.dur, self.T)):
                out[t] = n.pitch
        return out

    def onsets(self) -> list[bool]:
        out = [False] * self.T
        for n in self.notes:
            if n.start < self.T:
                out[n.start] = True
        return out

    def pitches(self) -> list[int]:
        """Onset pitch sequence (rests and durations ignored)."""
        return [n.pitch for n in sorted(self.notes, key=lambda n: n.start)]

    def truncate(self, max_measures: int) -> Theme:
        if self.n_measures <= max_measures:
            return self
        end = max_measures * Q
        notes = tuple(
            Note(n.start, min(n.dur, end - n.start), n.pitch) for n in self.notes if n.start < end
        )
        return Theme(self.id, self.source, self.mode, notes, max_measures, self.title)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source": self.source,
            "mode": self.mode,
            "title": self.title,
            "n_measures": self.n_measures,
            "notes": [[n.start, n.dur, n.pitch] for n in self.notes],
        }

    @staticmethod
    def from_dict(d: dict) -> Theme:
        notes = tuple(Note(*map(int, x)) for x in d["notes"])
        return Theme(d["id"], d["source"], d["mode"], notes, int(d["n_measures"]), d.get("title", ""))


# ---------------------------------------------------------------------------
# Parsing one music21 part
# ---------------------------------------------------------------------------


@dataclass
class ParsedMelody:
    id: str
    source: str
    title: str = ""
    ok: bool = False                 # parsed, monophonic, key analysed
    mode: str = ""
    transpose: int = 0               # semitones applied
    pitches: list[int] = field(default_factory=list)   # transposed onset pitches (all meters)
    chromatic: bool = False
    is_44: bool = False
    on_grid: bool = False
    regular: bool = False            # measure structure is clean 4/4
    pickup: int = 0                  # anacrusis length in ticks (0 = none)
    # Only for eligible melodies (4/4, on grid, regular), aligned so that bar
    # lines fall on multiples of Q: the anacrusis sits at the end of measure 0.
    aligned: list[list[int]] = field(default_factory=list)  # [start, dur, pitch]
    pad_left: int = 0
    end: int = 0
    reason: str = ""

    @property
    def eligible(self) -> bool:
        return self.ok and self.is_44 and self.on_grid and self.regular


def _ticks(x) -> Fraction:
    return Fraction(x) * config.TICKS_PER_QUARTER


def _is_int(fr: Fraction) -> bool:
    return fr.denominator == 1


def transpose_interval(tonic_pc: int, mode: str) -> int:
    """Semitones that move the tonic to C (major) / A (minor), in -6..+5."""
    target = 0 if mode == "major" else 9
    d = (target - tonic_pc) % 12
    return d - 12 if d > 6 else d


def parse_part(part, mid: str, source: str, title: str = "") -> ParsedMelody:
    from music21 import meter

    pm = ParsedMelody(id=mid, source=source, title=title)
    stripped = part.stripTies()
    events = sorted(stripped.flatten().notesAndRests, key=lambda e: e.offset)
    if any(e.isChord for e in events):
        pm.reason = "chord"
        return pm
    notes = [e for e in events if e.isNote]
    if len(notes) < 2:
        pm.reason = "too_few_notes"
        return pm
    prev_end = Fraction(0)
    for n in notes:
        if Fraction(n.offset) < prev_end:
            pm.reason = "overlap"
            return pm
        prev_end = Fraction(n.offset) + Fraction(n.quarterLength)

    k = part.analyze("key")
    if k.mode not in ("major", "minor"):
        pm.reason = f"mode_{k.mode}"
        return pm
    pm.mode = k.mode
    pm.transpose = transpose_interval(k.tonic.pitchClass, k.mode)
    pm.pitches = [n.pitch.midi + pm.transpose for n in notes]
    scale = config.scale_of(pm.mode)
    pm.chromatic = any(p % 12 not in scale for p in pm.pitches)
    pm.ok = True

    sigs = {ts.ratioString for ts in part.recurse().getElementsByClass(meter.TimeSignature)}
    pm.is_44 = sigs == {"4/4"}
    if not pm.is_44:
        pm.reason = "not_4_4"
        return pm

    pm.on_grid = all(
        _is_int(_ticks(e.offset)) and _is_int(_ticks(e.quarterLength)) and e.quarterLength > 0
        for e in events
    )
    if not pm.on_grid:
        pm.reason = "off_grid"
        return pm

    measures = list(part.getElementsByClass("Measure"))
    if len(measures) < 2 or _ticks(measures[0].offset) != 0:
        pm.reason = "no_measures"
        return pm
    first = _ticks(measures[1].offset)
    if not (0 < first <= Q):
        pm.reason = "irregular"
        return pm
    # The 4/4 grid is anchored at the end of measure 0 (the anacrusis, if any).
    # Notated measures may be split (e.g. chorale phrase ends: 12 + 4 ticks),
    # but none may cross a bar line of that grid, otherwise the meter drifts.
    end_raw = _ticks(stripped.flatten().highestTime)
    bounds = [_ticks(m.offset) for m in measures] + [max(end_raw, _ticks(measures[-1].offset))]
    for a, b in zip(bounds[1:], bounds[2:]):
        if b < a or (b > a and (a - first) // Q != (b - 1 - first) // Q):
            pm.reason = "irregular"
            return pm
    pm.regular = True
    pm.pickup = 0 if first == Q else int(first)

    shift = (Q - pm.pickup) % Q
    pm.pad_left = shift
    pm.end = int(end_raw) + shift
    pm.aligned = [
        [int(_ticks(n.offset)) + shift, int(_ticks(n.quarterLength)), n.pitch.midi + pm.transpose]
        for n in notes
    ]
    return pm


def theme_from_parsed(pm: ParsedMelody, max_measures: int = config.STORE_MAX_MEASURES) -> Theme | None:
    """Test theme: drop the anacrusis, cut to ``max_measures``, fill the last bar.

    The incomplete last measure is completed to Q ticks by holding the final
    note (if the melody ends on a rest, the rest is extended instead).
    """
    start = Q if pm.pickup else 0
    limit = start + max_measures * Q
    end = min(pm.end, limit)
    notes = []
    for s, d, p in pm.aligned:
        e = min(s + d, end)
        if e <= start or s >= end:
            continue
        s2 = max(s, start)
        notes.append(Note(s2 - start, e - s2, p))
    total = end - start
    if not notes or total <= 0:
        return None
    n_measures = math.ceil(total / Q)
    T = n_measures * Q
    last = notes[-1]
    if last.start + last.dur == total and T > total:
        notes[-1] = Note(last.start, T - last.start, last.pitch)
    return Theme(pm.id, pm.source, pm.mode, tuple(notes), n_measures, pm.title)


# ---------------------------------------------------------------------------
# Corpus workers (run in a process pool)
# ---------------------------------------------------------------------------


def _parse_essen_file(path: str) -> list[dict]:
    from music21 import converter

    stem = Path(path).stem
    out = []
    op = converter.parse(path)
    scores = list(op.scores) if hasattr(op, "scores") else [op]
    for i, sc in enumerate(scores):
        mid = f"essen/{stem}/{i:04d}"
        title = (sc.metadata.title or "") if sc.metadata else ""
        try:
            part = sc.parts[0] if sc.parts else sc
            pm = parse_part(part, mid, "essen", title)
        except Exception as e:  # noqa: BLE001 - corpus oddities: record and skip
            pm = ParsedMelody(id=mid, source="essen", title=title, reason=f"error:{type(e).__name__}")
        out.append(asdict(pm))
    return out


def _parse_bach_file(path: str) -> list[dict]:
    from music21 import converter

    stem = Path(path).stem
    mid = f"bach/{stem}"
    try:
        sc = converter.parse(path)
        if len(sc.parts) != 4:
            return [asdict(ParsedMelody(id=mid, source="bach", reason="not_4_parts"))]
        title = (sc.metadata.title or "") if sc.metadata else ""
        pm = parse_part(sc.parts[0], mid, "bach", title)
    except Exception as e:  # noqa: BLE001
        pm = ParsedMelody(id=mid, source="bach", reason=f"error:{type(e).__name__}")
    return [asdict(pm)]


def _bach_paths() -> list[str]:
    from music21 import corpus

    seen: dict[str, str] = {}
    for p in sorted(corpus.getComposer("bach"), key=str):
        p = Path(p)
        if p.suffix.lower() not in (".mxl", ".xml", ".musicxml") or not p.stem.startswith("bwv"):
            continue
        seen.setdefault(p.stem, str(p))
    return [seen[k] for k in sorted(seen)]


def _essen_paths() -> list[str]:
    from music21 import corpus

    return sorted(str(p) for p in corpus.getComposer("essenFolksong"))


def parse_corpus(workers: int | None = None) -> tuple[list[ParsedMelody], list[ParsedMelody]]:
    with ProcessPoolExecutor(max_workers=workers) as ex:
        essen = [m for chunk in ex.map(_parse_essen_file, _essen_paths()) for m in chunk]
        bach = [m for chunk in ex.map(_parse_bach_file, _bach_paths()) for m in chunk]
    to_pm = lambda d: ParsedMelody(**d)  # noqa: E731
    return [to_pm(d) for d in essen], [to_pm(d) for d in bach]


# ---------------------------------------------------------------------------
# Split, statistics, build
# ---------------------------------------------------------------------------


def _candidates(melodies: list[ParsedMelody]) -> list[tuple[ParsedMelody, Theme]]:
    out = []
    for m in melodies:
        if not m.eligible:
            continue
        th = theme_from_parsed(m)
        if th is not None and th.n_measures >= config.MIN_MEASURES:
            out.append((m, th))
    return out


def split_test(candidates: list[tuple[ParsedMelody, Theme]], n: int, seed: int) -> list[Theme]:
    rng = random.Random(seed)
    ordered = sorted(candidates, key=lambda x: x[0].id)
    picked = rng.sample(ordered, n)
    return sorted((th for _, th in picked), key=lambda t: t.id)


def data_stats(name: str, melodies: list[ParsedMelody]) -> list[tuple[str, str, float]]:
    rows: list[tuple[str, str, float]] = []
    add = lambda k, v: rows.append((name, k, v))  # noqa: E731
    elig = [m for m in melodies if m.eligible]
    add("total", len(melodies))
    add("parsed_monophonic", sum(m.ok for m in melodies))
    add("is_4_4", sum(m.ok and m.is_44 for m in melodies))
    add("eligible_4_4_on_grid", len(elig))
    add("excluded_off_grid", sum(m.reason == "off_grid" for m in melodies))
    add("excluded_irregular_measures", sum(m.reason in ("irregular", "no_measures") for m in melodies))
    n = max(len(elig), 1)
    ana = sum(m.pickup > 0 for m in elig)
    add("anacrusis", ana)
    add("anacrusis_pct", round(100 * ana / n, 1))
    for mode in ("major", "minor"):
        sub = [m for m in elig if m.mode == mode]
        chrom = sum(m.chromatic for m in sub)
        add(f"{mode}", len(sub))
        add(f"chromatic_{mode}", chrom)
        add(f"chromatic_{mode}_pct", round(100 * chrom / max(len(sub), 1), 1))
    chrom = sum(m.chromatic for m in elig)
    add("chromatic", chrom)
    add("chromatic_pct", round(100 * chrom / n, 1))
    return rows


def build(workers: int | None = None) -> None:
    from . import tables

    print("Parsing corpus (a few minutes on first run)...")
    essen, bach = parse_corpus(workers)

    essen_test = split_test(_candidates(essen), config.N_TEST, config.SEED)
    bach_set = split_test(_candidates(bach), config.N_BACH, config.SEED)
    test_ids = {t.id for t in essen_test}

    train = [m for m in essen if m.ok and m.id not in test_ids]
    tab = tables.count_tables(
        bigram_data=[(m.mode, m.pitches) for m in train],
        rhythm_data=[(m.aligned, m.pad_left, m.end) for m in train if m.eligible],
        alpha=config.ALPHA,
    )

    from .event.tables import count_event_tables

    event_tab = count_event_tables([(m.aligned, m.pad_left, m.end) for m in train if m.eligible], tab)

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    tab.save(config.TABLES_PATH)
    event_tab.save_event_counts(config.EVENT_TABLES_PATH)
    with open(config.THEMES_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "seed": config.SEED,
                "essen_test": [t.to_dict() for t in essen_test],
                "bach": [t.to_dict() for t in bach_set],
            },
            f,
            ensure_ascii=False,
            indent=1,
        )

    rows = data_stats("essen", essen) + data_stats("bach", bach)
    rows += [
        ("split", "essen_test_themes", len(essen_test)),
        ("split", "bach_style_themes", len(bach_set)),
        ("split", "bigram_train_major", sum(m.mode == "major" for m in train)),
        ("split", "bigram_train_minor", sum(m.mode == "minor" for m in train)),
        ("split", "rhythm_train_4_4", sum(m.eligible for m in train)),
    ]
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.DATA_STATS_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "statistic", "value"])
        w.writerows(rows)
    for r in rows:
        print(*r, sep="\t")
    print(f"Wrote {config.TABLES_PATH}, {config.EVENT_TABLES_PATH}, {config.THEMES_PATH}, {config.DATA_STATS_PATH}")


def load_themes(name: str = "essen_test", max_measures: int | None = config.TEST_MAX_MEASURES) -> list[Theme]:
    """Load a processed theme set ("essen_test" or "bach")."""
    with open(config.THEMES_PATH, encoding="utf-8") as f:
        d = json.load(f)
    themes = [Theme.from_dict(x) for x in d[name]]
    if max_measures is not None:
        themes = [t.truncate(max_measures) for t in themes]
    return themes


if __name__ == "__main__":
    build()
