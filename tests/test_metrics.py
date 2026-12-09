import math

import pytest

from src.metrics import interval_patterns, melody_similarity

TWINKLE = [60, 60, 67, 67, 69, 69, 67, 65, 65, 64, 64, 62, 62, 60]


def test_same_melody_is_1():
    assert melody_similarity(TWINKLE, TWINKLE) == 1.0


def test_transposed_melody_is_1():
    assert melody_similarity(TWINKLE, [p + 5 for p in TWINKLE]) == 1.0
    assert melody_similarity(TWINKLE, [p - 7 for p in TWINKLE]) == 1.0


def test_shorter_than_4_notes_is_0():
    assert melody_similarity([60, 62, 64], TWINKLE) == 0.0
    assert melody_similarity(TWINKLE, [60, 62, 64]) == 0.0
    assert melody_similarity([], []) == 0.0


def test_no_common_pattern_is_0():
    a = [60, 61, 62, 63, 64]   # intervals +1 +1 +1 +1
    b = [60, 58, 56, 54, 52]   # intervals -2 -2 -2 -2
    assert melody_similarity(a, b) == 0.0


def test_intervals_are_signed():
    up = [60, 62, 64, 65]
    down = [65, 63, 61, 60]    # same magnitudes, opposite direction
    assert melody_similarity(up, down) == 0.0


def test_patterns_are_a_set_and_jaccard_value():
    assert interval_patterns([60, 62, 64, 66, 68, 70]) == {(2, 2, 2)}
    a = [60, 62, 64, 65, 67]   # (2,2,1), (2,1,2)
    b = [60, 62, 64, 65, 64]   # (2,2,1), (2,1,-1)
    assert melody_similarity(a, b) == 1 / 3


def test_E_counts_only_theme_onsets_on_weak_beats():
    from src.data import Note, Theme
    from src.metrics import match_rate, match_ticks, objective
    from src.model import Config
    from src.tables import Tables

    # theme: C (0-3), D (4-7), E (8-15); D starts on a weak tick, E on a strong one
    th = Theme("x", "t", "major", (Note(0, 4, 60), Note(4, 4, 62), Note(8, 8, 64)), 1)
    assert match_ticks(th, 16) == {4: 62}
    # variation sounds D from tick 2 to 7: only tick 4 counts, the held ticks 5-7 do not
    mel = [(60, "ON"), (60, "HOLD"), (62, "ON")] + [(62, "HOLD")] * 5 + [(64, "ON")] + [(64, "HOLD")] * 7
    assert objective(mel, th, Tables.load(), Config(lam=1.0))["E"] == 1
    assert match_rate(mel, th) == 1.0
    # re-articulating D on 5, 6, 7 does not add to E
    mel2 = mel[:5] + [(62, "ON")] * 3 + mel[8:]
    assert objective(mel2, th, Tables.load(), Config(lam=1.0))["E"] == 1
    # a rest on tick 4 loses the match
    mel3 = mel[:4] + [(62, "REST")] + mel[5:]
    assert objective(mel3, th, Tables.load(), Config(lam=1.0))["E"] == 0


def test_E_sounding_definition_v1():
    from src.data import Note, Theme
    from src.metrics import match_rate, match_ticks, objective
    from src.model import Config
    from src.tables import Tables

    th = Theme("x", "t", "major", (Note(0, 4, 60), Note(4, 4, 62), Note(8, 8, 64)), 1)
    # v1 counts every weak-beat tick where the theme sounds (not 0 and 8)
    assert match_ticks(th, 16, match="sounding") == {**{t: 60 for t in (1, 2, 3)}, **{t: 62 for t in (4, 5, 6, 7)},
                                                     **{t: 64 for t in range(9, 16)}}
    mel = [(60, "ON"), (60, "HOLD"), (62, "ON")] + [(62, "HOLD")] * 5 + [(64, "ON")] + [(64, "HOLD")] * 7
    assert objective(mel, th, Tables.load(), Config(lam=1.0, match="sounding"))["E"] == 1 + 4 + 7
    assert match_rate(mel, th, match="sounding") == 12 / 14


def test_variety_of_a_hand_made_melody():
    from src.metrics import note_durations, variety

    # 2 measures of 16 ticks. m1: quarter C, quarter D, half G (onsets 0, 4, 8)
    # m2: the same rhythm, C D then a rest instead of the second half of the last note
    m1 = [(60, "ON")] + [(60, "HOLD")] * 3 + [(62, "ON")] + [(62, "HOLD")] * 3 + [(67, "ON")] + [(67, "HOLD")] * 7
    m2 = [(60, "ON")] + [(60, "HOLD")] * 3 + [(60, "ON")] + [(60, "HOLD")] * 3 + [(67, "ON")] + [(67, "HOLD")] * 3 \
        + [(67, "REST")] * 4
    mel = m1 + m2
    assert note_durations(mel) == [4, 4, 8, 4, 4, 4]
    v = variety(mel)
    assert v["n_durations"] == 2
    assert v["rhythm_patterns"] == 1 / 2               # one pattern (0, 4, 8) in both measures
    iv = [2, 5, 7, 0, 7]                               # |intervals| between the 6 notes
    assert v["mean_interval"] == sum(iv) / 5
    assert v["big_leap_share"] == 3 / 5                # 5, 7, 7 > 4
    assert v["repeat_share"] == 1 / 5


def test_theme_melody_round_trip():
    from src.data import Note, Theme
    from src.metrics import note_durations, onset_pitches, theme_melody, variety

    th = Theme("x", "t", "major", (Note(0, 4, 60), Note(4, 2, 62), Note(8, 6, 64)), 1)
    mel = theme_melody(th)
    assert len(mel) == 16 and onset_pitches(mel) == th.pitches()
    assert mel[6] == (62, "REST") and mel[14] == (64, "REST")
    assert note_durations(mel) == [4, 2, 6]
    assert variety(mel)["n_durations"] == 3 and variety(mel)["rhythm_patterns"] == 1.0


def test_rest_regions():
    from src.metrics import rest_regions
    bar0 = [(60, "ON")] + [(60, "HOLD")] * 7 + [(60, "REST")] * 4 + [(62, "ON")] + [(62, "HOLD")] * 3
    bar1 = [(64, "ON")] + [(64, "HOLD")] * 15
    reg = rest_regions(bar0 + bar1, Q=16)
    assert reg["rest_share"] == pytest.approx(4 / 32)
    assert reg["rest_beat3"] == pytest.approx(4 / 8)
    assert math.isnan(reg["rest_phrase_end"])              # no measure with index 3 mod 4
    assert reg["rest_other"] == 0.0
    assert reg["rest_mean_len"] == 4.0                     # one rest of 4 ticks
    short = bar0[:4] + [(60, "REST")] + [(60, "ON")] + [(60, "REST")] * 2 + bar0[8:] + bar1
    assert rest_regions(short, Q=16)["rest_mean_len"] == pytest.approx((1 + 6) / 2)   # ticks 6-11 form one 6-tick rest
    assert math.isnan(rest_regions(bar1 + bar1, Q=16)["rest_mean_len"])   # no rest at all


def test_config_rejects_unknown_rest_model():
    from src.model import Config
    with pytest.raises(ValueError):
        Config(rest="bogus")
