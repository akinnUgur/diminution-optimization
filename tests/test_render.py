from src.data import Note, Theme, load_themes
from src.dp import solve_dp
from src.model import Config, Problem
from src.render import accompaniment_events, melody_events, piano_roll, write_midi, write_theme_midi
from src.tables import Tables


def test_melody_events_merges_holds_and_rests():
    mel = [(60, "ON"), (60, "HOLD"), (62, "ON"), (62, "REST"), (62, "REST"), (64, "ON")]
    assert melody_events(mel) == [(0, 2, 60), (2, 1, 62), (3, 2, None), (5, 1, 64)]


def test_accompaniment_is_skeleton_octave_lower():
    th = Theme("x", "t", "major", (Note(0, 8, 60), Note(8, 4, 64), Note(12, 4, 65)), 1)
    assert accompaniment_events(th) == [(0, 8, 48), (8, 8, 52)]


def test_outputs_are_written(tmp_path):
    theme = load_themes()[0].truncate(2)
    prob = Problem(theme, Tables.load(), Config(K=8))
    mel = prob.decode(solve_dp(prob).states)
    for p in (write_midi(mel, theme, tmp_path / "v.mid"),
              write_midi(mel, theme, tmp_path / "v_acc.mid", accompaniment=True),
              write_theme_midi(theme, tmp_path / "t.mid"),
              piano_roll(theme, mel, tmp_path / "roll.png", title="test")):
        assert p.exists() and p.stat().st_size > 0
