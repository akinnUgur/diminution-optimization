from src.dp import solve_dp
from src.ilp import solve_ilp
from src.metrics import check_constraints
from src.model import Config, Problem, pitch_set
from src.showcase import twinkle
from src.tables import Tables


def test_twinkle_theme():
    t = twinkle()
    assert t.n_measures == 12 and len(t.notes) == 42
    assert sum(n.dur for n in t.notes) == t.T                 # no gaps, no overlaps
    assert t.pitches()[:7] == [60, 60, 67, 67, 69, 69, 67]    # C C G G A A G
    # spec section 2: P = {A3, B3, C4, D4, E4, F4, G4, A4, B4, C5}, |P| = 10
    assert pitch_set(t.pitches(), "major", 2) == [57, 59, 60, 62, 64, 65, 67, 69, 71, 72]


def test_twinkle_dp_equals_ilp():
    cfg = Config(K=8, lam=1.0)
    prob = Problem(twinkle().truncate(4), Tables.load(), cfg)
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert abs(dp.score - ilp.score) < 1e-6
    assert check_constraints(prob.decode(dp.states), prob.theme, cfg) == []
