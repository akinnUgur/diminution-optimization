"""Exact constrained sampling (src/sampling.py).

(a) exactness: on a tiny instance the frequencies of 10,000 samples agree with the
    distribution computed by brute force over every valid melody (chi-square test),
    and log Z agrees with the brute-force value
(b) tau -> 0: every sample is a DP optimum
(c) validity: every sample passes the independent constraint and score checkers
"""

import math
from collections import Counter

import numpy as np
import pytest

from src import metrics
from src.baselines import sample
from src.data import Note, Theme, load_themes
from src.dp import solve_dp
from src.model import Config, Problem
from src.sampling import ExactSampler, sample_exact
from src.tables import Tables

TOL = 1e-6
TAB = Tables.load()
THEMES = load_themes("essen_test")


# ---------------------------------------------------------------------------
# Chi-square survival function (no scipy in the requirements)
# ---------------------------------------------------------------------------


def chi2_sf(x: float, k: int) -> float:
    """P(X > x) for X ~ chi-square with k degrees of freedom = regularized upper gamma Q(k/2, x/2)."""
    a, x = k / 2, x / 2
    if x <= 0:
        return 1.0
    front = math.exp(-x + a * math.log(x) - math.lgamma(a))
    if x < a + 1:                                   # series for P(a, x)
        term = total = 1 / a
        n = 1
        while abs(term) > 1e-15 * abs(total):
            term *= x / (a + n)
            total += term
            n += 1
        return 1 - front * total
    tiny = 1e-300                                   # continued fraction for Q(a, x) (modified Lentz)
    b = x + 1 - a
    c, d = 1 / tiny, 1 / b
    h = d
    for i in range(1, 10_000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        h *= d * c
        if abs(d * c - 1) < 1e-15:
            break
    return front * h


def test_chi2_sf_known_values():
    assert chi2_sf(3.841459, 1) == pytest.approx(0.05, abs=1e-5)
    assert chi2_sf(18.307038, 10) == pytest.approx(0.05, abs=1e-5)
    assert chi2_sf(124.342, 100) == pytest.approx(0.05, abs=1e-4)
    assert chi2_sf(1.0, 30) == pytest.approx(1.0, abs=1e-9)


def chi_square_p(observed: Counter, expected_prob: dict, n: int) -> float:
    """Pearson chi-square test; outcomes expected fewer than 5 times are pooled into one bin."""
    bins_o, bins_e, pool_o, pool_e = [], [], 0, 0.0
    for x, p in expected_prob.items():
        if n * p >= 5:
            bins_o.append(observed.get(x, 0))
            bins_e.append(n * p)
        else:
            pool_o += observed.get(x, 0)
            pool_e += n * p
    assert sum(observed.values()) == n and set(observed) <= set(expected_prob)
    if pool_e > 0:
        bins_o.append(pool_o)
        bins_e.append(pool_e)
    o, e = np.array(bins_o, float), np.array(bins_e, float)
    return chi2_sf(float(((o - e) ** 2 / e).sum()), len(o) - 1)


# ---------------------------------------------------------------------------
# (a) Exact distribution on a tiny instance: 2 measures of 4 ticks (strong ticks 0 and 2)
# ---------------------------------------------------------------------------

P4 = [60, 62, 65, 67]
THEME4 = Theme("toy4", "toy", "major", (Note(0, 1, 60), Note(1, 1, 62), Note(2, 2, 65), Note(4, 2, 67),
                                        Note(6, 1, 65), Note(7, 1, 62)), 2)


def toy_tables(seed=0, q=4):
    rng = np.random.default_rng(seed)
    lo, hi = 55, 72
    n = hi - lo + 1
    counts = {m: rng.integers(0, 20, (n, n)).astype(float) for m in ("major", "minor")}
    r = rng.uniform(0.05, 0.95, q)
    rest_q = rng.uniform(0.05, 0.95, (4, q))
    return Tables(lo, hi, counts, 0.1, onsets=np.round(r * 1000), counted=np.full(q, 1000.0),
                  rest_ticks=np.round(rest_q * 1000), off_ticks=np.full((4, q), 1000.0))


def all_melodies(T, P, skeleton):
    """Every sequence obeying the start rule, L2 and L6 (the rest is left to the checker)."""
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


def exact_distribution(cfg, tab, tau):
    """Brute force: p(x) proportional to exp(J(x) / tau) over every valid melody x; also log Z."""
    skeleton = {0: 60, 2: 65, 4: 67, 6: 65}
    valid = [m for m in all_melodies(8, P4, skeleton)
             if not metrics.check_constraints(list(m), THEME4, cfg, Q=4, P=set(P4))]
    J = np.array([metrics.objective(list(m), THEME4, tab, cfg, Q=4)["J"] for m in valid]) / tau
    log_Z = float(np.log(np.exp(J - J.max()).sum()) + J.max())
    return dict(zip(valid, np.exp(J - log_Z))), log_Z


EXACT_CASES = [
    (Config(K=3, lam=1.0), 1.0),
    (Config(K=3, lam=-0.5), 0.5),
    (Config(K=4, lam=0.0), 2.0),
    (Config(K=3, lam=0.5, G2=True, big_leap=2, max_big_leaps=1, G3=True, max_rests=1), 1.0),
    (Config(lam=1.0, G1=False), 1.0),
    (Config(K=3, lam=0.5, rest="phrase"), 1.0),
]


@pytest.mark.parametrize("seed", [0, 1])
@pytest.mark.parametrize("cfg,tau", EXACT_CASES, ids=["K3", "K3_tau0.5", "K4_tau2", "G1G2G3", "noG1", "rest"])
def test_samples_follow_the_exact_distribution(cfg, tau, seed):
    tab = toy_tables(seed)
    prob = Problem(THEME4, tab, cfg, P=P4)
    assert prob.T == 8 and prob.skeleton == {0: 60, 2: 65, 4: 67, 6: 65}
    dist, log_Z = exact_distribution(cfg, tab, tau)
    assert len(dist) >= 20

    sampler = ExactSampler(prob, tau)
    assert sampler.log_Z == pytest.approx(log_Z, abs=1e-9)
    n = 10_000
    sols = sampler.sample(n, seed=seed)
    counts = Counter(tuple(prob.decode(s.states)) for s in sols)
    assert chi_square_p(counts, dist, n) > 0.001
    for x in list(counts)[:50]:                                    # log_prob agrees with brute force
        st = [prob.state(p, ("ON", "HOLD", "REST").index(k)) for p, k in x]
        assert sampler.log_prob(st) == pytest.approx(math.log(dist[x]), abs=1e-9)


def test_local_norm_baseline_is_not_exact():
    """The locally normalised sampler (the old "Markov sampling" baseline) draws from a different distribution than p_1."""
    cfg = Config(K=3, lam=1.0)
    tab = toy_tables(0)
    prob = Problem(THEME4, tab, cfg, P=P4)
    dist, _ = exact_distribution(cfg, tab, 1.0)
    n = 10_000
    counts = Counter(tuple(prob.decode(s.states)) for s in sample(prob, "local_norm", n))
    assert chi_square_p(counts, dist, n) < 1e-6


# ---------------------------------------------------------------------------
# (b) tau -> 0 gives the DP optimum
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("lam", [0.0, -1.0, 1.0])
@pytest.mark.parametrize("K", [4, 8, 12, 16])
@pytest.mark.parametrize("ti", range(3))
def test_small_tau_gives_the_dp_optimum(ti, K, lam):
    """Every sample is an optimum: its score is the DP's. The optimum need not be unique (HOLD and
    REST after a note score the same; unseen bigrams share one smoothed probability), so the
    melody itself may be another optimum; the next test checks the ties on a tiny instance."""
    cfg = Config(K=K, lam=lam)
    prob = Problem(THEMES[ti], TAB, cfg)
    dp = solve_dp(prob)
    if not dp.feasible:
        assert not ExactSampler(prob, 1e-6).feasible
        return
    for s in sample_exact(prob, tau=1e-6, n=20):
        assert s.score == pytest.approx(dp.score, abs=TOL)


@pytest.mark.parametrize("cfg", [c for c, _ in EXACT_CASES], ids=["K3", "K3b", "K4", "G1G2G3", "noG1", "rest"])
def test_small_tau_samples_the_optima_uniformly(cfg):
    """Brute force: with tau -> 0 every sample is in the set of optima, and ties are drawn equally often."""
    tab = toy_tables(0)
    prob = Problem(THEME4, tab, cfg, P=P4)
    dist, _ = exact_distribution(cfg, tab, 1.0)
    J = {x: metrics.objective(list(x), THEME4, tab, cfg, Q=4)["J"] for x in dist}
    best = max(J.values())
    optima = [x for x, j in J.items() if j > best - 1e-9]
    dp = solve_dp(prob)
    assert dp.score == pytest.approx(best, abs=TOL)
    n = 2000
    counts = Counter(tuple(prob.decode(s.states)) for s in sample_exact(prob, tau=1e-6, n=n))
    assert set(counts) <= set(optima)
    if len(optima) == 1:
        assert counts[optima[0]] == n and tuple(prob.decode(dp.states)) == optima[0]
    else:
        assert chi_square_p(counts, {x: 1 / len(optima) for x in optima}, n) > 0.001


def test_tau_must_be_positive():
    prob = Problem(THEMES[0], TAB, Config())
    with pytest.raises(ValueError):
        ExactSampler(prob, 0.0)


# ---------------------------------------------------------------------------
# (c) every sample is valid and its score is right
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cfg", [
    Config(K=8, lam=0.0), Config(K=4, lam=-1.0), Config(K=12, lam=1.0), Config(K=16, lam=0.0),
    Config(K=8, lam=0.5, G2=True, G3=True),
    Config(K=6, lam=-0.5, G2=True, big_leap=2, max_big_leaps=1, G3=True, max_rests=1),
    Config(K=8, lam=0.0, G2=True, big_leap=2, max_big_leaps=0, G3=True, max_rests=0),
], ids=["K8", "K4", "K12", "K16", "G1G2G3", "G1G2G3_tight", "zero_bounds"])
@pytest.mark.parametrize("tau", [0.1, 1.0, 2.0])
@pytest.mark.parametrize("ti", range(2))
def test_every_sample_is_valid(ti, tau, cfg):
    prob = Problem(THEMES[ti], TAB, cfg)
    dp = solve_dp(prob)
    sols = sample_exact(prob, tau=tau, n=100)
    if not dp.feasible:
        assert not sols[0].feasible
        return
    assert len(sols) == 100
    for s in sols:
        mel = prob.decode(s.states)
        assert metrics.check_constraints(mel, prob.theme, cfg) == []
        assert s.score == pytest.approx(metrics.objective(mel, prob.theme, TAB, cfg)["J"], abs=TOL)
        assert s.score <= dp.score + TOL


def test_samples_are_reproducible():
    prob = Problem(THEMES[0], TAB, Config(K=8))
    a = [s.states for s in sample_exact(prob, n=5)]
    b = [s.states for s in sample_exact(prob, n=5)]
    assert a == b and len({tuple(x) for x in a}) > 1
