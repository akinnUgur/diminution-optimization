"""Event model solvers: DP, ILP / LP, exact sampling, baselines.

1. brute force         every event sequence of a tiny instance (enumerated as per-tick melodies,
                       which map one-to-one to event sequences), filtered by the independent checker
2. bridge              rhythm="grid", d_max >= T: same optimum and log Z as the grid model
3. DP = ILP            two-measure excerpts of the test themes, G1 / G1+G2 / G1+G2+G3
4. sampling            chi-square against the brute-force distribution, log Z, tau -> 0
5. baselines           valid, never above the DP
"""

import math
from collections import Counter

import numpy as np
import pytest

from src import metrics
from src.data import Note, Theme, load_themes
from src.dp import solve_dp as grid_dp
from src.event.baselines import greedy, reachability, sample
from src.event.dp import solve_dp, solve_local
from src.event.ilp import solve_ilp
from src.event.model import EventConfig, EventProblem
from src.event.sampling import ExactSampler
from src.event.tables import EventTables
from src.model import Config, Problem
from src.sampling import ExactSampler as GridSampler
from src.tables import Tables
from tests.test_sampling import chi_square_p

TOL = 1e-6
ETAB = EventTables.load()
THEMES = load_themes("essen_test")
QUICK_THEMES = [t.truncate(2) for t in THEMES[:4]]


def assert_valid(prob, sol, P=None):
    assert sol.feasible, f"{sol.method}: {sol.status}"
    mel = prob.decode(sol.states)
    errors = metrics.check_constraints(mel, prob.theme, prob.cfg, Q=prob.Q, P=P)
    assert errors == [], f"{sol.method}: {errors[:3]}"
    assert prob.counters_ok(sol.states)
    J = metrics.objective(mel, prob.theme, prob.tables, prob.cfg, Q=prob.Q)["J"]
    assert sol.score == pytest.approx(J, abs=TOL), sol.method
    assert prob.score(sol.states) == pytest.approx(J, abs=TOL), sol.method


# ---------------------------------------------------------------------------
# Toy instances and brute force
# ---------------------------------------------------------------------------


def toy_event_tables(seed=0, q=4, D=8):
    rng = np.random.default_rng(seed)
    lo, hi = 55, 72
    n = hi - lo + 1
    counts = {m: rng.integers(0, 20, (n, n)).astype(float) for m in ("major", "minor")}
    r = rng.uniform(0.05, 0.95, q)
    base = Tables(lo, hi, counts, 0.1, onsets=np.round(r * 1000), counted=np.full(q, 1000.0))
    return EventTables(**base.__dict__,
                       after_note=np.full((4, q), 1000.0),
                       rest_after_note=np.round(rng.uniform(0.05, 0.95, (4, q)) * 1000),
                       dur_note=rng.integers(0, 30, (q, D)).astype(float),
                       dur_rest=rng.integers(0, 30, (q, D)).astype(float))


# A: one measure of 8 ticks (Q = 8), skeleton {0: 60, 4: 65}
P_A = [60, 62, 65, 67]
THEME_A = Theme("toyA", "toy", "major", (Note(0, 2, 60), Note(2, 2, 62), Note(4, 3, 65), Note(7, 1, 67)), 1)
# B: two measures of 4 ticks (Q = 4), skeleton {0: 60} only, so events can run over the bar line
P_B = [60, 62, 64]
THEME_B = Theme("toyB", "toy", "major", (Note(0, 1, 60), Note(1, 1, 64)), 2)


def all_melodies(T, P, skeleton):
    """Every per-tick sequence obeying the start rule, L2 and L6 (the rest is left to the checker)."""
    out = []

    def rec(seq):
        t = len(seq)
        if t == T:
            out.append(tuple(seq))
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


MELODIES = {"A": all_melodies(8, P_A, {0: 60, 4: 65}), "B": all_melodies(8, P_B, {0: 60})}
TOY = {"A": (THEME_A, P_A, 8), "B": (THEME_B, P_B, 4)}


def brute_force(case, cfg, tab, tau=1.0):
    """{melody: probability} over every valid melody under p ~ exp(J / tau), log Z, best J."""
    theme, P, q = TOY[case]
    valid = [m for m in MELODIES[case] if not metrics.check_constraints(list(m), theme, cfg, Q=q, P=set(P))]
    if not valid:
        return {}, -math.inf, None
    J = np.array([metrics.objective(list(m), theme, tab, cfg, Q=q)["J"] for m in valid])
    s = J / tau
    log_Z = float(np.log(np.exp(s - s.max()).sum()) + s.max())
    return dict(zip(valid, np.exp(s - log_Z))), log_Z, float(J.max())


TOY_CONFIGS = [
    ("A", EventConfig(K=2, min_max_leap=2)),
    ("A", EventConfig(K=4, lam=1.5, min_max_leap=2)),
    ("A", EventConfig(K=3, lam=-1.0, G3=True, max_rests=1, min_max_leap=2)),
    ("A", EventConfig(K=5, lam=0.5, G2=True, big_leap=2, max_big_leaps=1, min_max_leap=2)),
    ("A", EventConfig(lam=1.0, G1=False, min_max_leap=2)),
    ("A", EventConfig(K=3, d_max=2, min_max_leap=2)),
    ("A", EventConfig(K=3, rhythm="grid", min_max_leap=2)),
    ("B", EventConfig(K=1, min_max_leap=4)),
    ("B", EventConfig(K=2, lam=0.5, min_max_leap=4)),
    ("B", EventConfig(K=2, G3=True, max_rests=0, min_max_leap=4)),
    ("B", EventConfig(K=1, G2=True, big_leap=2, max_big_leaps=0, min_max_leap=4)),
    ("B", EventConfig(G1=False, min_max_leap=4)),
    ("B", EventConfig(G1=False, d_max=3, G3=True, max_rests=1, min_max_leap=4)),
    ("B", EventConfig(K=1, rhythm="grid", min_max_leap=4)),
]
TOY_IDS = [f"{c}-{i}" for i, (c, _) in enumerate(TOY_CONFIGS)]


@pytest.mark.parametrize("seed", [0, 1])
@pytest.mark.parametrize("case,cfg", TOY_CONFIGS, ids=TOY_IDS)
def test_brute_force_matches_dp_and_ilp(case, cfg, seed):
    theme, P, q = TOY[case]
    tab = toy_event_tables(seed, q=q)
    _, _, best = brute_force(case, cfg, tab)
    prob = EventProblem(theme, tab, cfg, P=P)
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    if best is None:
        assert not dp.feasible and not ilp.feasible
        return
    assert dp.score == pytest.approx(best, abs=TOL), cfg
    assert ilp.score == pytest.approx(best, abs=TOL), cfg
    assert_valid(prob, dp, P=set(P))
    assert_valid(prob, ilp, P=set(P))
    lp = solve_ilp(prob, relax=True)
    assert lp.score >= best - TOL


def test_brute_force_instances_are_not_trivial():
    assert len(MELODIES["A"]) > 1000 and len(MELODIES["B"]) > 1000
    tab = toy_event_tables(0, q=4)
    _, _, best = brute_force("B", EventConfig(K=1, min_max_leap=4), tab)
    prob = EventProblem(THEME_B, tab, EventConfig(K=1, min_max_leap=4), P=P_B)
    sol = solve_dp(prob)
    # with K = 1 per measure of 4 ticks and one skeleton note, the optimum has long events
    assert max(d for _, d, _, _ in sol.states) >= 3 and best is not None


# ---------------------------------------------------------------------------
# Bridge to the grid model
# ---------------------------------------------------------------------------

BRIDGE_CONFIGS = [dict(K=4), dict(K=8, lam=-1.0), dict(K=8, lam=1.0, G2=True), dict(K=12),
                  dict(K=8, match="sounding", lam=0.5)]


@pytest.mark.parametrize("kw", BRIDGE_CONFIGS, ids=[str(k) for k in BRIDGE_CONFIGS])
@pytest.mark.parametrize("ti", range(len(QUICK_THEMES)))
def test_bridge_dp_equals_grid_dp(ti, kw):
    theme = QUICK_THEMES[ti]
    g = grid_dp(Problem(theme, ETAB, Config(**kw)))
    ep = EventProblem(theme, ETAB, EventConfig(**kw, rhythm="grid", d_max=theme.T))
    e = solve_dp(ep)
    assert g.feasible == e.feasible
    if g.feasible:
        assert e.score == pytest.approx(g.score, abs=TOL)
        assert_valid(ep, e)


@pytest.mark.parametrize("kw", [dict(K=4), dict(K=8, lam=-1.0), dict(K=8, lam=1.0, G2=True)])
@pytest.mark.parametrize("ti", range(2))
def test_bridge_log_z_equals_grid(ti, kw):
    theme = QUICK_THEMES[ti]
    for tau in (0.5, 1.0):
        g = GridSampler(Problem(theme, ETAB, Config(**kw)), tau)
        e = ExactSampler(EventProblem(theme, ETAB, EventConfig(**kw, rhythm="grid", d_max=theme.T)), tau)
        assert e.log_Z == pytest.approx(g.log_Z, abs=1e-6)


def test_bridge_without_g1_and_local():
    theme = QUICK_THEMES[0]
    g = grid_dp(Problem(theme, ETAB, Config(K=8, G1=False)))
    e = solve_dp(EventProblem(theme, ETAB, EventConfig(K=8, G1=False, rhythm="grid", d_max=theme.T)))
    assert e.score == pytest.approx(g.score, abs=TOL)
    loc = solve_local(EventProblem(theme, ETAB, EventConfig(K=8, rhythm="grid", d_max=theme.T)))
    assert loc.method == "dp_local" and loc.score == pytest.approx(g.score, abs=TOL)


# ---------------------------------------------------------------------------
# DP = ILP on real themes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("K", [4, 8, 12, 16])
@pytest.mark.parametrize("lam", [0.0, -1.0])
@pytest.mark.parametrize("ti", range(len(QUICK_THEMES)))
def test_dp_equals_ilp_quick(ti, lam, K):
    prob = EventProblem(QUICK_THEMES[ti], ETAB, EventConfig(K=K, lam=lam))
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert dp.feasible == ilp.feasible
    if dp.feasible:
        assert dp.score == pytest.approx(ilp.score, abs=TOL)
        assert_valid(prob, dp)
        assert_valid(prob, ilp)


@pytest.mark.parametrize("ti", range(len(QUICK_THEMES)))
@pytest.mark.parametrize("kw", [
    dict(K=8, lam=1.0, G2=True),
    dict(K=8, G2=True, G3=True),
    dict(K=6, lam=-1.0, G2=True, big_leap=2, max_big_leaps=1, G3=True, max_rests=0),
    dict(K=4, lam=1.0, match="sounding"),
])
def test_dp_equals_ilp_global_constraints(ti, kw):
    prob = EventProblem(QUICK_THEMES[ti], ETAB, EventConfig(**kw))
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert dp.feasible == ilp.feasible
    if dp.feasible:
        assert dp.score == pytest.approx(ilp.score, abs=TOL)
        assert_valid(prob, dp)
        assert_valid(prob, ilp)


@pytest.mark.slow
@pytest.mark.parametrize("K", [4, 8, 12, 16])
@pytest.mark.parametrize("ti", range(len(THEMES)))
def test_dp_equals_ilp_full(ti, K):
    prob = EventProblem(THEMES[ti], ETAB, EventConfig(K=K))
    dp, ilp = solve_dp(prob), solve_ilp(prob)
    assert dp.feasible == ilp.feasible
    if dp.feasible:
        assert dp.score == pytest.approx(ilp.score, abs=TOL)


@pytest.mark.parametrize("ti", range(3))
def test_lp_is_integral_without_global_constraints(ti):
    prob = EventProblem(QUICK_THEMES[ti], ETAB, EventConfig(K=8, lam=1.0, G1=False))
    lp, ilp = solve_ilp(prob, relax=True), solve_ilp(prob)
    assert lp.extra["fractional"] == 0.0
    assert lp.score == pytest.approx(ilp.score, abs=1e-6)


def test_k_below_skeleton_count_is_infeasible_everywhere():
    prob = EventProblem(QUICK_THEMES[0], ETAB, EventConfig(K=1))
    assert not prob.g1_valid()
    assert not solve_dp(prob).feasible and not solve_ilp(prob).feasible
    assert not ExactSampler(prob).feasible
    assert greedy(prob).status == "infeasible"


# ---------------------------------------------------------------------------
# Exact sampling
# ---------------------------------------------------------------------------

EXACT_CASES = [
    ("B", EventConfig(K=1, lam=1.0, min_max_leap=4), 1.0),
    ("B", EventConfig(K=2, lam=-0.5, min_max_leap=4), 0.5),
    ("B", EventConfig(G1=False, G3=True, max_rests=1, d_max=3, min_max_leap=4), 1.0),
    ("A", EventConfig(K=3, lam=0.5, G2=True, big_leap=2, max_big_leaps=1, min_max_leap=2), 2.0),
]


@pytest.mark.parametrize("case,cfg,tau", EXACT_CASES, ids=["B-K1", "B-K2", "B-noG1", "A-G2"])
def test_samples_follow_the_exact_distribution(case, cfg, tau):
    theme, P, q = TOY[case]
    tab = toy_event_tables(0, q=q)
    dist, log_Z, _ = brute_force(case, cfg, tab, tau)
    prob = EventProblem(theme, tab, cfg, P=P)
    sampler = ExactSampler(prob, tau)
    assert sampler.log_Z == pytest.approx(log_Z, abs=1e-9)
    n = 10_000
    sols = sampler.sample(n, seed=7)
    obs = Counter(tuple(prob.decode(s.states)) for s in sols)
    assert set(obs) <= set(dist)
    assert chi_square_p(obs, dist, n) > 1e-3
    s0 = sols[0]
    assert sampler.log_prob(s0.states) == pytest.approx(math.log(dist[tuple(prob.decode(s0.states))]), abs=1e-9)


@pytest.mark.parametrize("K", [4, 8, 12])
@pytest.mark.parametrize("ti", range(2))
def test_small_tau_gives_the_dp_optimum(ti, K):
    prob = EventProblem(QUICK_THEMES[ti], ETAB, EventConfig(K=K, lam=0.5))
    dp = solve_dp(prob)
    if not dp.feasible:
        return
    for s in ExactSampler(prob, 1e-4).sample(5):
        assert s.score == pytest.approx(dp.score, abs=1e-6)


@pytest.mark.parametrize("tau", [0.5, 1.0, 2.0])
@pytest.mark.parametrize("kw", [dict(K=8), dict(K=8, lam=1.0, G2=True, G3=True)])
def test_every_sample_is_valid(kw, tau):
    prob = EventProblem(THEMES[0], ETAB, EventConfig(**kw))
    dp = solve_dp(prob)
    for s in ExactSampler(prob, tau).sample(20):
        assert_valid(prob, s)
        assert s.score <= dp.score + TOL


def test_samples_are_reproducible():
    prob = EventProblem(QUICK_THEMES[0], ETAB, EventConfig(K=8))
    a = [s.states for s in ExactSampler(prob).sample(5, seed=3)]
    b = [s.states for s in ExactSampler(prob).sample(5, seed=3)]
    assert a == b


# ---------------------------------------------------------------------------
# Baselines
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lam", [0.0, 1.0])
@pytest.mark.parametrize("ti", range(3))
def test_baselines_valid_and_below_dp(ti, lam):
    prob = EventProblem(THEMES[ti], ETAB, EventConfig(K=8, lam=lam, G2=True, G3=True))
    dp = solve_dp(prob)
    R = reachability(prob)
    gr = greedy(prob, R)
    assert_valid(prob, gr)
    assert gr.score <= dp.score + TOL
    for kind in ("uniform", "local_norm"):
        for s in sample(prob, kind, 10, R=R):
            assert_valid(prob, s)
            assert s.score <= dp.score + TOL


@pytest.mark.parametrize("case,cfg", [c for c in TOY_CONFIGS if c[0] == "B"], ids=TOY_IDS[7:])
def test_baselines_on_toys_reach_only_valid_melodies(case, cfg):
    theme, P, q = TOY[case]
    tab = toy_event_tables(1, q=q)
    dist, _, best = brute_force(case, cfg, tab)
    prob = EventProblem(theme, tab, cfg, P=P)
    if best is None:
        assert greedy(prob).status == "infeasible"
        return
    seen = {tuple(prob.decode(s.states)) for s in sample(prob, "uniform", 300, seed=1)}
    assert seen <= set(dist)
    assert len(seen) == len(dist) or len(seen) > 0.8 * min(len(dist), 300) / 3


def test_baselines_reproducible():
    prob = EventProblem(QUICK_THEMES[0], ETAB, EventConfig(K=8))
    a = [s.states for s in sample(prob, "local_norm", 5, seed=3)]
    b = [s.states for s in sample(prob, "local_norm", 5, seed=3)]
    assert a == b
