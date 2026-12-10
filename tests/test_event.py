"""Event model (src/event): tables, problem compilation, decode, score and the independent checkers."""

import math

import numpy as np
import pytest

from src import metrics
from src.data import Note, Theme, load_themes
from src.event.dp import solve_dp
from src.event.model import EventConfig, EventProblem
from src.event.tables import EventTables, count_event_tables, melody_events
from src.tables import Tables

TOL = 1e-9
ETAB = EventTables.load()
THEMES = load_themes("essen_test")


def base_tables(q=16):
    n = 18
    return Tables(55, 72, {m: np.ones((n, n)) for m in ("major", "minor")}, 0.1,
                  onsets=np.full(q, 500.0), counted=np.full(q, 1000.0))


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def test_melody_events_cuts_notes_and_gaps():
    assert melody_events([[0, 4, 60], [8, 4, 62]], 0, 16) == [
        (0, 4, "ON"), (4, 4, "REST"), (8, 4, "ON"), (12, 4, "REST")]
    assert melody_events([[12, 4, 60], [16, 16, 62]], 12, 32) == [(12, 4, "ON"), (16, 16, "ON")]


def test_event_counts():
    data = [([[0, 4, 60], [8, 4, 62]], 0, 16),          # note, rest, note, rest
            ([[12, 4, 60], [16, 2, 62], [18, 2, 64]], 12, 20)]   # pick-up: measure 1 is row 0
    tab = count_event_tables(data, base_tables(), D=16)
    # after a note: pos 4 row 0 (rest), pos 12 row 0 (rest), pos 0 row 0 (note: song 2, t = 16),
    # pos 2 row 0 (note: song 2, t = 18). After a rest (t = 8 in song 1) nothing is counted.
    assert tab.after_note[0, 4] == 1 and tab.rest_after_note[0, 4] == 1
    assert tab.after_note[0, 12] == 1 and tab.rest_after_note[0, 12] == 1
    assert tab.after_note[0, 0] == 1 and tab.rest_after_note[0, 0] == 0
    assert tab.after_note[0, 2] == 1
    assert tab.after_note[0, 8] == 0
    assert tab.after_note.sum() == 4
    assert tab.dur_note[0, 3] == 1 and tab.dur_note[8, 3] == 1 and tab.dur_note[12, 3] == 1
    assert tab.dur_note[0, 1] == 1 and tab.dur_note[2, 1] == 1
    assert tab.dur_rest[4, 3] == 1 and tab.dur_rest[12, 3] == 1
    assert tab.rho(0, 4) == pytest.approx(1 - 1e-6)
    assert tab.rho(0, 0) == pytest.approx(1e-6)
    # add-alpha over 1..16 at pos 0: counts d=2 and d=4 once each
    assert math.exp(tab.log_dur("ON", 0, 4)) == pytest.approx(1.1 / (2 + 1.6))
    assert tab.log_dur("ON", 0, 17) == -math.inf


def test_pickup_row_matches_e8_convention():
    # pick-up song: the note at t = 76 (measure 4, first full = 1) is in row (4 - 1) % 4 = 3
    data = [([[12, 4, 60], [16, 60, 62], [76, 4, 64]], 12, 80)]
    tab = count_event_tables(data, base_tables(), D=64)
    assert tab.after_note[3, 12] == 1


def test_processed_event_tables():
    assert ETAB.D == 16
    assert ETAB.dur_note.sum() > 90_000 and ETAB.dur_rest.sum() > 4_000
    # rests start on beats far more often at the end of a phrase (row 3) than in its first measure
    assert ETAB.rho(3, 8) > 10 * ETAB.rho(0, 8)
    for kind in ("ON", "REST"):
        for pos in range(16):
            assert sum(math.exp(ETAB.log_dur(kind, pos, d)) for d in range(1, 17)) == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Problem, decode, score
# ---------------------------------------------------------------------------


def test_config_validation():
    with pytest.raises(ValueError):
        EventConfig(rhythm="nope")
    with pytest.raises(ValueError):
        EventConfig(d_max=0)
    with pytest.raises(TypeError):
        from src.model import Config
        EventProblem(THEMES[0], ETAB, Config())
    assert isinstance(EventConfig(K=4).local_only(), EventConfig)
    assert not EventConfig(K=4).local_only().G1


def test_theme_rows_count_from_measure_zero():
    # test themes have their pick-up cut off (src/data.py), so measure 0 is the first full measure even
    # when the theme opens with a rest (essen/zuccal0/0224): row = measure mod 4 in model and checker
    th = Theme("a", "t", "major", (Note(4, 12, 60),) + tuple(Note(16 * m, 16, 62) for m in range(1, 8)), 8)
    prob = EventProblem(th, ETAB, EventConfig(G1=False))
    assert [prob.row(16 * m) for m in range(8)] == [0, 1, 2, 3, 0, 1, 2, 3]
    sol = solve_dp(prob)
    mel = prob.decode(sol.states)
    assert abs(metrics.objective(mel, th, ETAB, prob.cfg)["J"] - sol.score) < 1e-6


def test_event_config_rejects_grid_rest_model():
    with pytest.raises(ValueError):
        EventConfig(rest="phrase")


def test_decode_round_trip():
    ev = [(0, 4, "ON", 60), (4, 2, "REST", 60), (6, 2, "ON", 62), (8, 8, "ON", 64)]
    mel = EventProblem.decode(None, ev)
    assert mel[:8] == [(60, "ON"), (60, "HOLD"), (60, "HOLD"), (60, "HOLD"), (60, "REST"), (60, "REST"),
                       (62, "ON"), (62, "HOLD")]
    assert EventProblem.events_from_decoded(mel) == ev


@pytest.mark.parametrize("rhythm", ["event", "grid"])
@pytest.mark.parametrize("lam", [0.0, 1.5, -1.0])
def test_score_equals_independent_objective(rhythm, lam):
    theme = THEMES[0].truncate(2)
    cfg = EventConfig(K=8, lam=lam, rhythm=rhythm, G1=False)
    prob = EventProblem(theme, ETAB, cfg)
    mel = metrics.theme_melody(theme)
    ev = prob.events_from_decoded(mel)
    if ev[0][2] != "ON":                         # the theme itself starts with a rest: not a variation
        pytest.skip("theme starts with a rest")
    J = metrics.objective(mel, theme, ETAB, cfg, Q=16)["J"]
    assert prob.score(ev) == pytest.approx(J, abs=TOL)


def test_score_rejects_broken_sequences():
    theme = THEMES[0].truncate(1)
    prob = EventProblem(theme, ETAB, EventConfig(K=8, G1=False))
    good = prob.events_from_decoded(metrics.theme_melody(theme))
    assert math.isfinite(prob.score(good))
    p = good[0][3]
    assert prob.score([(0, 16, "ON", p)]) == -math.inf or 8 in prob.skeleton   # runs over a skeleton tick
    assert prob.score([(0, 4, "ON", p), (4, 2, "REST", p), (6, 2, "REST", p)] + good[2:]) == -math.inf
    assert prob.score(good[:-1]) == -math.inf                                   # does not reach T


def test_checker_event_rules():
    theme = Theme("t", "t", "major", (Note(0, 8, 60), Note(8, 8, 62)), 1)
    cfg = EventConfig(K=2, G3=True, max_rests=1, d_max=4, min_max_leap=12)
    mel = [(60, "ON")] + [(60, "HOLD")] * 3 + [(60, "REST")] * 4 + [(62, "ON")] + [(62, "HOLD")] * 7
    errs = metrics.check_constraints(mel, theme, cfg, P={60, 62})
    assert any(e.startswith("d_max") for e in errs)              # the last note lasts 8 > 4
    assert not any(e.startswith("G3") for e in errs)             # one rest event of 4 ticks
    cfg8 = EventConfig(K=2, G3=True, max_rests=1, d_max=8, min_max_leap=12)
    assert metrics.check_constraints(mel, theme, cfg8, P={60, 62}) == []
    from src.model import Config
    assert any(e.startswith("G3") for e in metrics.check_constraints(mel, theme, Config(K=2, G3=True, max_rests=1,
                                                                                         min_max_leap=12), P={60, 62}))


def test_span_rules():
    theme = Theme("t", "t", "major", (Note(0, 8, 60), Note(8, 8, 62), Note(16, 16, 64)), 2)
    prob = EventProblem(theme, ETAB, EventConfig(K=2))
    assert prob.span[0, 8] and not prob.span[0, 9]            # tick 8 is a skeleton tick
    assert prob.span[8, 8]                                    # ends on the bar line
    assert not prob.rest_ok[0] and not prob.rest_ok[8] and prob.rest_ok[3]
    p2 = EventProblem(Theme("t", "t", "major", (Note(0, 4, 60),), 3), ETAB, EventConfig(K=1, d_max=24))
    # skeleton only at 0; under G1 an event may run into the next measure but not cover it whole
    assert p2.span[12, 16] and p2.span[12, 19] and not p2.span[12, 20]
    p3 = EventProblem(Theme("t", "t", "major", (Note(0, 4, 60),), 3), ETAB, EventConfig(K=1, G1=False, d_max=40))
    assert p3.span[4, 40]
