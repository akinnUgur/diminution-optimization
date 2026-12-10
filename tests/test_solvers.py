"""Spec section 6: verification of DP, ILP and baselines.

1. DP = ILP            (quick subset by default; every test theme with --runslow)
2. brute force         (1 measure of 8 ticks, |P| = 4)
3. constraint checker  (independent, on every output)
4. score checker       (independent recomputation = reported score)
5. ordering            (greedy <= DP, every random sample <= DP)
"""

import itertools

import numpy as np
import pytest

from src import metrics
from src.baselines import greedy, reachability, sample
from src.data import Note, Theme, load_themes
from src.dp import solve_dp, solve_local
from src.ilp import solve_ilp
from src.model import Config, Problem
from src.tables import Tables

TOL = 1e-6
TAB = Tables.load()
THEMES = load_themes("essen_test")


def assert_valid(prob: Problem, sol, cfg: Config, P=None):
    """Checks 3 and 4 for one solution."""
    assert sol.feasible, f"{sol.method}: {sol.status}"
    mel = prob.decode(sol.states)
    errors = metrics.check_constraints(mel, prob.theme, cfg, Q=prob.Q, P=P)
    assert errors == [], f"{sol.method}: {errors[:3]}"
    J = metrics.objective(mel, prob.theme, prob.tables, cfg, Q=prob.Q)["J"]
    assert sol.score == pytest.approx(J, abs=TOL), sol.method


# ---------------------------------------------------------------------------
# 1. DP = ILP
# ---------------------------------------------------------------------------

# Full 8-measure ILPs take seconds each, so the default run uses two-measure
# excerpts. The full check on every test theme is
# test_dp_equals_ilp_full (--runslow) or, in parallel, experiments/verify_dp_ilp.py.
QUICK_THEMES = [t.truncate(2) for t in THEMES[:4]]


@pytest.mark.parametrize("K", [4, 8, 12, 16])
@pytest.mark.parametrize("lam", [0.0, -1.0])
@pytest.mark.parametrize("ti", range(len(QUICK_THEMES)))
def test_dp_equals_ilp_quick(ti, lam, K):
    cfg = Config(K=K, lam=lam)
    prob = Problem(QUICK_THEMES[ti], TAB, cfg)
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert dp.feasible == ilp.feasible
    if dp.feasible:
        assert dp.score == pytest.approx(ilp.score, abs=TOL)
        assert_valid(prob, dp, cfg)
        assert_valid(prob, ilp, cfg)


@pytest.mark.parametrize("K", [4, 8, 12])
@pytest.mark.parametrize("lam", [-1.0, 1.0])
@pytest.mark.parametrize("ti", range(len(QUICK_THEMES)))
def test_dp_equals_ilp_quick_match_v1(ti, lam, K):
    """The v1 definition of E (cfg.match = "sounding", kept for the ablation) also gives DP = ILP."""
    cfg = Config(K=K, lam=lam, match="sounding")
    prob = Problem(QUICK_THEMES[ti], TAB, cfg)
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert dp.feasible == ilp.feasible
    if dp.feasible:
        assert dp.score == pytest.approx(ilp.score, abs=TOL)
        assert_valid(prob, dp, cfg)
        assert_valid(prob, ilp, cfg)


def test_unknown_match_definition_is_rejected():
    with pytest.raises(ValueError):
        Problem(QUICK_THEMES[0], TAB, Config(match="nope"))


@pytest.mark.parametrize("ti", range(len(QUICK_THEMES)))
@pytest.mark.parametrize("cfg", [
    Config(K=8, lam=1.0, G2=True, G3=True),
    Config(K=6, lam=-0.5, G2=True, big_leap=2, max_big_leaps=1, G3=True, max_rests=1),
    Config(K=12, lam=0.5, G3=True),
    Config(K=8, lam=0.5, G2=True, big_leap=2, max_big_leaps=0, G3=True, max_rests=0),
], ids=["G1G2G3", "G1G2G3_tight", "G1G3", "zero_bounds"])
def test_dp_equals_ilp_global_constraints(ti, cfg):
    prob = Problem(QUICK_THEMES[ti], TAB, cfg)
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert dp.feasible == ilp.feasible
    if dp.feasible:
        assert dp.score == pytest.approx(ilp.score, abs=TOL)
        assert_valid(prob, dp, cfg)
        assert_valid(prob, ilp, cfg)


@pytest.mark.slow
@pytest.mark.parametrize("K", [4, 8, 12, 16])
@pytest.mark.parametrize("ti", range(len(THEMES)))
def test_dp_equals_ilp_full(ti, K):
    cfg = Config(K=K, lam=0.0)
    prob = Problem(THEMES[ti], TAB, cfg)
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert dp.feasible == ilp.feasible
    if dp.feasible:
        assert dp.score == pytest.approx(ilp.score, abs=TOL)
        assert_valid(prob, dp, cfg)
        assert_valid(prob, ilp, cfg)


# ---------------------------------------------------------------------------
# 2. Brute force on a tiny instance
# ---------------------------------------------------------------------------

TOY_P = [60, 62, 65, 67]
TOY_THEME = Theme("toy", "toy", "major", (Note(0, 2, 60), Note(2, 2, 62), Note(4, 3, 65), Note(7, 1, 67)), 1)


def toy_tables(seed=0, q=8):
    rng = np.random.default_rng(seed)
    lo, hi = 55, 72
    n = hi - lo + 1
    counts = {m: rng.integers(0, 20, (n, n)).astype(float) for m in ("major", "minor")}
    r = rng.uniform(0.05, 0.95, q)
    return Tables(lo, hi, counts, 0.1, onsets=np.round(r * 1000), counted=np.full(q, 1000.0))


def enumerate_melodies(T, P, skeleton):
    """Every sequence obeying the start rule and L2 / L6 (L5 and G are left to the checker)."""
    out = []

    def rec(seq):
        t = len(seq)
        if t == T:
            out.append(list(seq))
            return
        options = [(p, "ON") for p in P]
        if t > 0:
            mem, kind = seq[-1]
            if kind in ("ON", "HOLD"):
                options.append((mem, "HOLD"))
            options.append((mem, "REST"))
        if t in skeleton:
            options = [(skeleton[t], "ON")]
        for o in options:
            seq.append(o)
            rec(seq)
            seq.pop()

    rec([])
    return out


TOY_CONFIGS = [
    Config(K=2, min_max_leap=2),
    Config(K=4, lam=1.5, min_max_leap=2),
    Config(K=3, lam=-1.0, G3=True, max_rests=1, min_max_leap=2),
    Config(K=5, lam=0.5, G2=True, big_leap=2, max_big_leaps=1, min_max_leap=2),
    Config(K=8, lam=-0.5, min_max_leap=2),
    Config(lam=1.0, G1=False, min_max_leap=2),
    Config(K=3, lam=0.5, G2=True, big_leap=2, max_big_leaps=0, G3=True, max_rests=0, min_max_leap=2),
]


@pytest.mark.parametrize("seed", [0, 1])
def test_brute_force_matches_dp_and_ilp(seed):
    tab = toy_tables(seed)
    skeleton = {0: 60, 4: 65}
    candidates = enumerate_melodies(8, TOY_P, skeleton)
    assert len(candidates) > 1000
    for cfg in TOY_CONFIGS:
        prob = Problem(TOY_THEME, tab, cfg, P=TOY_P)
        assert prob.T == 8 and prob.skeleton == skeleton
        best = max(
            (metrics.objective(m, TOY_THEME, tab, cfg, Q=8)["J"]
             for m in candidates
             if not metrics.check_constraints(m, TOY_THEME, cfg, Q=8, P=set(TOY_P))),
            default=None,
        )
        dp, ilp = solve_dp(prob), solve_ilp(prob)
        if best is None:
            assert not dp.feasible and not ilp.feasible
            continue
        assert dp.score == pytest.approx(best, abs=TOL), cfg
        assert ilp.score == pytest.approx(best, abs=TOL), cfg
        assert_valid(prob, dp, cfg, P=set(TOY_P))


# ---------------------------------------------------------------------------
# 3-5. Every method: valid output, correct score, ordering
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lam", [0.0, -1.0, 1.0])
@pytest.mark.parametrize("ti", range(5))
def test_all_methods_valid_and_ordered(ti, lam):
    cfg = Config(K=8, lam=lam)
    prob = Problem(THEMES[ti], TAB, cfg)
    dp = solve_dp(prob)
    assert_valid(prob, dp, cfg)

    local = solve_local(prob)
    assert_valid(prob, local, cfg.local_only())
    assert local.score >= dp.score - TOL          # relaxation is never worse

    R = reachability(prob)
    g = greedy(prob, R)
    assert_valid(prob, g, cfg)
    assert g.score <= dp.score + TOL
    for kind in ("uniform", "local_norm"):
        sols = sample(prob, kind, n=100, R=R)
        assert len(sols) == 100
        for s in sols:
            assert_valid(prob, s, cfg)
            assert s.score <= dp.score + TOL


def test_samples_are_reproducible():
    prob = Problem(THEMES[0], TAB, Config(K=8))
    a = [s.states for s in sample(prob, "local_norm", n=5)]
    b = [s.states for s in sample(prob, "local_norm", n=5)]
    assert a == b


# ---------------------------------------------------------------------------
# Infeasible instances are reported consistently
# ---------------------------------------------------------------------------

LEAPY = Theme("leapy", "toy", "major", (Note(0, 8, 60), Note(8, 8, 67), Note(16, 8, 60), Note(24, 8, 67)), 2)


def test_infeasible_g2_agrees():
    cfg = Config(K=2, G2=True, max_big_leaps=1)       # measure 1 needs 2 big leaps
    prob = Problem(LEAPY, TAB, cfg)
    assert not solve_dp(prob).feasible
    assert not solve_ilp(prob).feasible
    assert not greedy(prob).feasible
    ok = Problem(LEAPY, TAB, Config(K=2, G2=True, max_big_leaps=2))
    assert solve_dp(ok).feasible and solve_ilp(ok).feasible


def test_k_below_skeleton_count_is_skipped():
    prob = Problem(LEAPY, TAB, Config(K=1))
    assert not prob.g1_valid()
    assert solve_dp(prob).status == "infeasible"
    assert solve_ilp(prob).status == "infeasible"



def test_extended_state_count():
    prob = Problem(THEMES[0], TAB, Config(K=8, G2=True, G3=True))
    assert solve_dp(prob).extra["extended_states"] == prob.S * 9 * 3 * 3


def test_pitch_combinations_cover_all_states():
    prob = Problem(THEMES[0], TAB, Config())
    assert prob.S == 3 * len(prob.P)
    assert sorted(itertools.chain.from_iterable([(p, k) for k in range(3)] for p in prob.P)) == sorted(
        (int(prob.pitch_of[s]), int(prob.kind_of[s])) for s in range(prob.S))


@pytest.mark.parametrize("ti", range(3))
def test_zero_bounds_baselines_are_valid(ti):
    """max_big_leaps = 0 and max_rests = 0 (counter dimension 1): the measure boundary must respect the bounds."""
    cfg = Config(K=8, G2=True, big_leap=2, max_big_leaps=0, G3=True, max_rests=0)
    prob = Problem(THEMES[ti], TAB, cfg)
    dp = solve_dp(prob)
    g = greedy(prob)
    assert dp.feasible == g.feasible
    if dp.feasible:
        assert_valid(prob, dp, cfg)
        assert_valid(prob, g, cfg)
        for s in sample(prob, "uniform", n=20):
            assert_valid(prob, s, cfg)


# ---------------------------------------------------------------------------
# Rest model (E8)
# ---------------------------------------------------------------------------


def test_rest_none_keeps_node_scores():
    """Regression guard: the default (rest = "none") scores are the original R."""
    prob = Problem(THEMES[0], TAB, Config(K=8))
    on = prob.kind_of == 0
    for t in range(prob.T):
        pos = t % prob.Q
        expected = np.where(on, TAB.log_r(pos), TAB.log_not_r(pos))
        ok = prob.node_ok[t]
        assert np.allclose(prob.node_score[t][ok], expected[ok])


def test_rest_model_breaks_hold_rest_tie():
    prob = Problem(THEMES[0], TAB, Config(K=8, rest="phrase"))
    t = next(t for t in range(1, prob.T) if t not in prob.skeleton)
    p = prob.P[0]
    assert prob.node_score[t, prob.state(p, 1)] != prob.node_score[t, prob.state(p, 2)]


@pytest.mark.parametrize("rest", ["measure", "phrase"])
@pytest.mark.parametrize("K", [4, 8])
@pytest.mark.parametrize("ti", range(len(QUICK_THEMES)))
def test_dp_equals_ilp_rest(ti, K, rest):
    cfg = Config(K=K, rest=rest)
    prob = Problem(QUICK_THEMES[ti], TAB, cfg)
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert dp.feasible == ilp.feasible
    if dp.feasible:
        assert dp.score == pytest.approx(ilp.score, abs=TOL)
        assert_valid(prob, dp, cfg)
        assert_valid(prob, ilp, cfg)
