"""Hand-entered showcase themes (spec section 1, "Vitrin").

Twinkle Twinkle Little Star is the French folk song "Ah vous dirai-je, maman",
the theme of Mozart's variations K. 265. Entered here in C major, 4/4, quarter
notes (Q = 16 ticks per measure, 4 ticks per quarter), 12 measures (A B A).
"""

from __future__ import annotations

from .data import Note, Theme

QUARTER, HALF = 4, 8
C4, D4, E4, F4, G4, A4 = 60, 62, 64, 65, 67, 69


def _measure(pitches: list[int]) -> list[tuple[int, int]]:
    """Four quarters, or three with a closing half note (written as 4 pitches, last one None)."""
    if pitches[-1] is None:
        return [(p, QUARTER) for p in pitches[:2]] + [(pitches[2], HALF)]
    return [(p, QUARTER) for p in pitches]


def twinkle() -> Theme:
    bars = [
        [C4, C4, G4, G4], [A4, A4, G4, None],    # Twinkle, twinkle, little star,
        [F4, F4, E4, E4], [D4, D4, C4, None],    # how I wonder what you are.
        [G4, G4, F4, F4], [E4, E4, D4, None],    # Up above the world so high,
        [G4, G4, F4, F4], [E4, E4, D4, None],    # like a diamond in the sky.
        [C4, C4, G4, G4], [A4, A4, G4, None],    # Twinkle, twinkle, little star,
        [F4, F4, E4, E4], [D4, D4, C4, None],    # how I wonder what you are.
    ]
    notes, t = [], 0
    for bar in bars:
        for pitch, dur in _measure(bar):
            notes.append(Note(t, dur, pitch))
            t += dur
    return Theme(id="showcase/twinkle", source="hand", mode="major", notes=tuple(notes),
                 n_measures=len(bars), title="Twinkle Twinkle Little Star (Mozart K. 265 theme)")


def showcase_themes() -> list[Theme]:
    return [twinkle()]
