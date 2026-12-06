"""MIDI output (melody only / with accompaniment) and piano-roll figures."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: works without a display
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from .data import Theme  # noqa: E402
from .metrics import Decoded, theme_sounding  # noqa: E402

Q = 16


def melody_events(mel: Decoded) -> list[tuple[int, int, int | None]]:
    """(start, duration, pitch or None for rest) runs of a decoded melody."""
    events: list[list] = []
    for t, (p, k) in enumerate(mel):
        if k == "ON":
            events.append([t, 1, p])
        elif k == "HOLD" and events and events[-1][2] is not None:
            events[-1][1] += 1
        elif k == "REST" and events and events[-1][2] is None:
            events[-1][1] += 1
        else:  # REST after a note (or HOLD at the start, which the model forbids)
            events.append([t, 1, None if k == "REST" else p])
    return [tuple(e) for e in events]


def theme_events(theme: Theme) -> list[tuple[int, int, int | None]]:
    out, t = [], 0
    for n in sorted(theme.notes, key=lambda n: n.start):
        if n.start > t:
            out.append((t, n.start - t, None))
        out.append((n.start, n.dur, n.pitch))
        t = n.start + n.dur
    if t < theme.T:
        out.append((t, theme.T - t, None))
    return out


def _part(events, name: str):
    from music21 import meter, note, stream, tempo

    part = stream.Part()
    part.partName = name
    part.insert(0, meter.TimeSignature("4/4"))
    part.insert(0, tempo.MetronomeMark(number=96))
    for start, dur, p in events:
        el = note.Rest() if p is None else note.Note(p)
        el.quarterLength = dur / 4
        part.insert(start / 4, el)
    return part


def accompaniment_events(theme: Theme) -> list[tuple[int, int, int | None]]:
    """Left hand: skeleton note an octave lower, a half note on every strong beat."""
    th = theme_sounding(theme, theme.T)
    out = []
    for t in range(0, theme.T, Q // 2):
        if th[t] is not None:
            out.append((t, Q // 2, th[t] - 12))
    return out


def write_midi(mel: Decoded, theme: Theme, path: Path, accompaniment: bool = False) -> Path:
    from music21 import stream

    score = stream.Score()
    score.insert(0, _part(melody_events(mel), "Variation"))
    if accompaniment:
        score.insert(0, _part(accompaniment_events(theme), "Left hand"))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    score.write("midi", fp=str(path))
    return path


def write_theme_midi(theme: Theme, path: Path) -> Path:
    from music21 import stream

    score = stream.Score()
    score.insert(0, _part(theme_events(theme), "Theme"))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    score.write("midi", fp=str(path))
    return path


def piano_roll(theme: Theme, mel: Decoded | None, path: Path, title: str = "") -> Path:
    """Theme (grey) and variation (blue) on top of each other."""
    layers = [(theme_events(theme), "0.6", 0.55, "theme")]
    if mel is not None:
        layers.append((melody_events(mel), "tab:blue", 0.85, "variation"))
    pitches = [p for evs, *_ in layers for _, _, p in evs if p is not None]
    fig, ax = plt.subplots(figsize=(max(6, theme.T / 10), 3.2))
    for evs, color, alpha, label in layers:
        first = True
        for start, dur, p in evs:
            if p is None:
                continue
            ax.add_patch(Rectangle((start, p - 0.4), dur, 0.8, color=color, alpha=alpha,
                                   label=label if first else None))
            first = False
    for b in range(0, theme.T + 1, Q):
        ax.axvline(b, color="k", lw=0.6)
    ax.set_xlim(0, theme.T)
    ax.set_ylim(min(pitches) - 1.5, max(pitches) + 1.5)
    ax.set_xlabel("tick (sixteenth)")
    ax.set_ylabel("MIDI pitch")
    if title:
        ax.set_title(title)
    ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=8, frameon=False)
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path
