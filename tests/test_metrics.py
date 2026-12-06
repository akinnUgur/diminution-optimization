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
