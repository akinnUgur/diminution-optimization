import math

import pytest

from src import config
from src.data import Note, ParsedMelody, Theme, load_themes, parse_part, theme_from_parsed, transpose_interval
from src.model import pitch_set
from src.tables import Tables, count_tables


def test_transpose_interval():
    assert transpose_interval(7, "major") == 5      # G -> C
    assert transpose_interval(2, "major") == -2     # D -> C
    assert transpose_interval(4, "minor") == 5      # E -> A
    assert transpose_interval(9, "minor") == 0


def test_pitch_set_twinkle_example():
    # Spec section 2: theme C4-A4, pad 2 -> A3 B3 C4 D4 E4 F4 G4 A4 B4 C5
    assert pitch_set([60, 62, 64, 65, 67, 69], "major", 2) == [57, 59, 60, 62, 64, 65, 67, 69, 71, 72]


def test_pitch_set_keeps_chromatic_theme_notes():
    P = pitch_set([60, 66, 67], "major", 2)
    assert 66 in P                  # F#4 comes from the theme
    assert 61 not in P and 63 not in P   # other chromatic notes are not added


def test_minor_scale_includes_leading_tone():
    P = pitch_set([69, 72], "minor", 1)
    assert 68 in P                  # G#4 one scale step below A4


def test_theme_from_parsed_drops_anacrusis_and_fills_last_measure():
    pm = ParsedMelody(id="x", source="essen", ok=True, mode="major", is_44=True, on_grid=True, regular=True,
                      pickup=4, pad_left=12, end=44,
                      aligned=[[12, 4, 60], [16, 8, 62], [24, 8, 64], [32, 12, 65]])
    th = theme_from_parsed(pm)
    assert th.n_measures == 2
    assert th.notes == (Note(0, 8, 62), Note(8, 8, 64), Note(16, 16, 65))   # last note held to the bar line


def test_truncate():
    th = Theme("x", "essen", "major", (Note(0, 16, 60), Note(16, 32, 62)), 3)
    t2 = th.truncate(2)
    assert t2.n_measures == 2 and t2.notes == (Note(0, 16, 60), Note(16, 16, 62))


def test_parse_part_anacrusis_alignment_and_ties():
    from music21 import meter, note, stream, tie

    part = stream.Part()
    m0 = stream.Measure(number=0)
    m0.append(meter.TimeSignature("4/4"))
    m0.append(note.Note("G4", quarterLength=1))
    part.append(m0)
    m1 = stream.Measure(number=1)
    for name in ("C5", "D5", "E5"):
        m1.append(note.Note(name, quarterLength=1))
    held = note.Note("F5", quarterLength=1)
    held.tie = tie.Tie("start")
    m1.append(held)
    part.append(m1)
    m2 = stream.Measure(number=2)
    cont = note.Note("F5", quarterLength=1)
    cont.tie = tie.Tie("stop")
    m2.append(cont)
    m2.append(note.Note("E5", quarterLength=1))
    m2.append(note.Note("C5", quarterLength=1))
    part.append(m2)

    pm = parse_part(part, "t", "test")
    assert pm.eligible, pm.reason
    assert pm.mode == "major" and pm.pickup == 4 and pm.pad_left == 12
    starts = [s for s, _, _ in pm.aligned]
    durs = [d for _, d, _ in pm.aligned]
    assert starts == [12, 16, 20, 24, 28, 36, 40]   # tied F5 is one note
    assert durs[4] == 8


def test_count_tables_rhythm_skips_padding_and_bigram_normalises():
    tab = count_tables(
        bigram_data=[("major", [60, 62, 64, 62]), ("minor", [69, 71])],
        rhythm_data=[([[12, 4, 60], [16, 8, 62], [24, 8, 64]], 12, 32)],
        alpha=0.1,
    )
    assert tab.counted[0] == 1 and tab.counted[12] == 2     # pos 12: ticks 12 and 28
    assert tab.counted[11] == 1                             # tick 27 only; padding tick 11 not counted
    assert tab.onsets[12] == 1 and tab.onsets[0] == 1 and tab.onsets[8] == 1
    assert tab.counts["major"][62 - tab.lo, 64 - tab.lo] == 1
    total = sum(math.exp(tab.log_p("major", 62, b)) for b in range(tab.lo, tab.hi + 1))
    assert total == pytest.approx(1.0)


def test_processed_data_present():
    themes = load_themes("essen_test")
    assert len(themes) == config.N_TEST
    assert all(config.MIN_MEASURES <= t.n_measures <= config.TEST_MAX_MEASURES for t in themes)
    assert len(load_themes("bach")) == config.N_BACH
    tab = Tables.load()
    assert set(tab.counts) == {"major", "minor"} and tab.Q == config.TICKS_PER_MEASURE
