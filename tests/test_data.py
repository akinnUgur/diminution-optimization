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


# ---------------------------------------------------------------------------
# Rest model (E8): q = P(rest | no onset) per (measure-in-phrase, position)
# ---------------------------------------------------------------------------

import numpy as np

REST_DATA = [([[0, 4, 60], [8, 4, 62]], 0, 16)]      # rests at ticks 4-7 and 12-15


def _rest_tables(rhythm=REST_DATA):
    return count_tables([("major", [60, 62])], rhythm, alpha=0.1)


def test_count_tables_rest_counts_without_pickup():
    tab = _rest_tables()
    assert tab.off_ticks[0].sum() == 14 and tab.rest_ticks[0].sum() == 8
    assert list(np.flatnonzero(tab.rest_ticks[0])) == [4, 5, 6, 7, 12, 13, 14, 15]
    assert tab.off_ticks[1:].sum() == 0


def test_count_tables_rest_counts_pickup_goes_to_last_phrase_row():
    tab = _rest_tables([([[12, 4, 60], [16, 16, 62]], 12, 32)])
    assert list(np.flatnonzero(tab.off_ticks[3])) == [13, 14, 15]     # anacrusis measure -> row 3
    assert tab.rest_ticks.sum() == 0 and tab.off_ticks[0].sum() == 15   # first full measure -> row 0


def test_rest_term_values_and_pooling():
    tab = _rest_tables()
    assert tab.rest_term(0, 4, 0, "phrase") == 0.0                    # ON: no rest term
    assert tab.rest_term(2, 4, 0, "none") == 0.0
    assert tab.rest_term(2, 4, 0, "phrase") == pytest.approx(math.log(1 - 1e-6))   # q clipped at 1 - eps
    assert tab.rest_term(1, 4, 0, "phrase") == pytest.approx(math.log(1e-6))       # HOLD: log(1 - q)
    assert tab.rest_term(1, 1, 0, "phrase") == pytest.approx(math.log(1 - 1e-6))   # q = 0 at tick 1
    assert math.isfinite(tab.rest_term(2, 4, 2, "phrase"))            # empty cell stays finite
    assert tab.q(4, 5, "phrase") == tab.q(4, 1, "phrase")             # bar 5 -> row 1
    two = _rest_tables(REST_DATA + [([[0, 32, 60]], 0, 32)])          # one note held through both bars
    assert two.q(4, 0, "phrase") == pytest.approx(0.5)               # row 0: 1 rest / 2 off ticks
    assert two.q(4, 1, "phrase") == pytest.approx(1e-6)              # row 1: 0 rests / 1 off tick
    assert two.q(4, 0, "measure") == pytest.approx(1 / 3)            # rows pooled: 1 rest / 3 off ticks


def test_tables_roundtrip_keeps_rest_counts(tmp_path):
    tab = _rest_tables()
    tab.save(tmp_path / "t.json")
    back = Tables.load(tmp_path / "t.json")
    assert np.array_equal(back.rest_ticks, tab.rest_ticks) and np.array_equal(back.off_ticks, tab.off_ticks)


def test_tables_without_rest_counts():
    n = 72 - 55 + 1
    tab = Tables(55, 72, {"major": np.ones((n, n)), "minor": np.ones((n, n))}, 0.1,
                 onsets=np.ones(16), counted=np.full(16, 2.0))
    assert tab.rest_term(2, 3, 0, "none") == 0.0
    with pytest.raises(ValueError):
        tab.rest_term(2, 3, 0, "phrase")
