import pytest

from experiments import e0_ablation as e0
from src.data import load_themes
from src.tables import Tables


def test_e0_runs_and_is_consistent(tmp_path):
    themes = [t.truncate(2) for t in load_themes()[:3]]
    tab = Tables.load()
    rows, mels = e0.run(themes, tab, K=8)
    for r in rows:
        assert r["problems"] == ""
        assert r["dp_K8_density"] == 8
        assert r["skeleton_density"] <= r["dp_local_density"] <= 16
        assert r["dp_local_score"] >= r["dp_K8_score"] - 1e-9   # dropping G1 can only help
    pos = e0.position_table(themes, mels, tab, K=8)
    assert len(pos) == 16
    for col in ("theme_share", "dp_local_share", "dp_K8_share"):
        assert abs(sum(r[col] for r in pos) - 1) < 1e-3
    assert e0.density_figure(rows, pos, 8, tmp_path / "d.png").stat().st_size > 0


def test_e1_helpers():
    from experiments import e1_lambda as e1
    assert e1.merge_repeats([60, 60, 62, 62, 60]) == [60, 62, 60]
    assert e1.repeat_share([60, 60, 62, 62]) == 2 / 3


@pytest.mark.parametrize("match", ["onset", "sounding"])
def test_e1_match_grows_with_lambda(match):
    # E of the optimum is non-decreasing in lambda (parametric optimisation), and every solution is valid
    from experiments import e1_lambda as e1
    tab = Tables.load()
    for theme in load_themes()[:3]:
        rows = e1.run_theme(theme.truncate(2), K=8, lambdas=(-1, 0, 1, 3), tab=tab, match=match)
        assert all(r["problems"] == "" for r in rows)
        E = [r["E"] for r in rows]
        assert E == sorted(E)
    summary = e1.summarize(rows, [e1.theme_reference(theme, tab)], lambdas=(-1, 0, 1, 3))
    assert summary[-1]["lam"] == "theme" and len(summary) == 5


def test_e2_case_is_consistent():
    from experiments import e2_methods as e2
    tab = Tables.load()
    theme = load_themes()[0].truncate(2)
    rows = e2.run_case(theme, K=8, lam=-1.0, repeats=1, tab=tab)
    by = {r["method"]: r for r in rows}
    assert set(by) == set(e2.METHODS)
    assert all(r["problems"] == "" and r["match"] == "onset" for r in rows)
    assert by["dp"]["gap_pct"] == 0 and abs(by["ilp"]["gap_pct"]) < 1e-6
    for m in e2.METHODS[2:]:
        assert by[m]["gap_pct"] >= 0
    for kind in ("uniform", "localnorm", "exact"):
        assert by[f"{kind}_best"]["score"] >= by[f"{kind}_mean"]["score"]
    d = by["dp"]
    assert d["extended_states"] == d["n_states"] * 9           # counter c1 = 0..K, K = 8
    assert d["gap_abs"] == 0 and d["time_wall_s"] > 0 and d["time_cpu_s"] >= 0
    for m in ("greedy", "localnorm_best", "exact_best"):
        assert by[m]["gap_abs"] == round((d["score"] - by[m]["score"]) / theme.n_measures, 4)
    for m in e2.METHODS:
        assert 0 <= by[m]["melody_sim"] <= 1 and by[m]["n_durations"] >= 1
    rows.append(e2.theme_row(theme, 8, -1.0))
    md = e2.table_md(e2.summarize(rows), repeats=1, n_themes=1, outliers=e2.load_outliers(rows))
    for text in ("Counter DP", "K = 8", "Absolute gap", "CPU time", "extended states", "Load check",
                 "Exact sampling τ = 1", "Locally normalised", "**Theme**", "rhythms / measure"):
        assert text in md


def test_timing_helpers():
    from src.timing import steady_process, timed
    r, (wall, cpu) = timed(lambda: sum(range(10_000)), 3)
    assert r == sum(range(10_000)) and wall >= 0 and cpu >= 0
    assert isinstance(steady_process(), str)


def test_e6_runs_and_is_consistent():
    from experiments import e6_tau as e6
    tab = Tables.load()
    rows = e6.run_theme(load_themes()[0].truncate(2), tab, taus=(0.1, 1.0), n=20)
    by = {r["method"]: r for r in rows}
    assert set(by) == {"dp", "tau0.1", "tau1", "localnorm", "theme"}
    assert all(r["problems"] == "" for r in rows)
    assert by["dp"]["gap_abs_mean"] == 0
    assert 0 <= by["tau0.1"]["gap_abs_mean"] <= by["tau1"]["gap_abs_mean"]   # colder = closer to the optimum
    md = e6.table_md(e6.summarize(rows), 1)
    assert "Exact sampling τ = 1" in md and "**Theme**" in md


def test_e3_case_is_consistent():
    from experiments import e3_scaling as e3
    tab = Tables.load()
    theme = e3.long_themes(1)[0]
    assert theme.n_measures >= 16
    rows = e3.run_case(theme, "length", 2, 2, "G1+G2+G3", repeats=1, time_limit=60, slow=10, tab=tab)
    dp, ilp = rows
    assert dp["problems"] == "" and dp["status"] == ilp["status"] == "optimal"
    assert abs(dp["score"] - ilp["score"]) < 1e-6
    assert dp["extended_states"] == dp["n_states"] * 9 * 3 * 3
    assert ilp["lp_bound"] >= ilp["score"] - 1e-6 and ilp["lp_gap_pct"] >= -1e-6
    assert 0 <= ilp["lp_fractional"] <= 1 and ilp["n_runs"] == 1
    assert len(e3.cases()) == 4 * 4 + 2 * 4
    md = e3.table_md(e3.summarize(rows), 1, 1, 60, 10, "test")
    assert "Length (pad 2)" in md and "LP gap" in md


def test_lp_relaxation_is_integral_without_global_constraints():
    """Formulation 5.3: with local constraints only the LP relaxation is integral (network flow)."""
    from src.dp import solve_local
    from src.ilp import solve_ilp
    from src.model import Config, Problem
    tab = Tables.load()
    theme = load_themes()[0].truncate(2)
    prob = Problem(theme, tab, Config(K=8, G1=False))
    lp = solve_ilp(prob, relax=True)
    assert lp.extra["fractional"] == 0
    assert abs(lp.score - solve_local(prob).score) < 1e-6


def test_e4_runs_and_is_consistent():
    from experiments import e4_style as e4
    tab = Tables.load()
    theme = load_themes("bach")[0].truncate(2)
    rows = e4.run_bach_theme(theme, tab, lambdas=(0, 1), n=10)
    assert all(r["problems"] == "" for r in rows)
    assert {r["method"] for r in rows} == {"dp", "exact_tau1"}
    from experiments.e1_lambda import theme_reference
    essen = [{"lam": "0", "melody_sim_mean": 0.1}, {"lam": "theme", "musicality_mean": -1.8}]
    summary = e4.summarize(rows, [theme_reference(theme, tab)], essen)
    assert "Bach" in e4.table_md(summary, 1)


def test_e5_runs_and_is_consistent():
    from experiments import e5_showcase as e5
    rows, extra = e5.run(lambdas=(0, 1), write=False)
    assert all(r["problems"] == "" for r in rows)
    by = {r["melody"]: r for r in rows}
    assert by["dp_K16_lam0"]["n_durations"] == 1                 # K = 16: every tick a sixteenth
    assert by["theme"]["melody_sim"] == 1.0
    assert "Mozart" in e5.table_md(rows, extra)


def test_e7_runs_and_is_consistent():
    from experiments import e6_tau as e6
    from experiments import e7_rests as e7
    tab = Tables.load()
    theme = load_themes()[0].truncate(2)
    rows = e7.run_theme(theme, tab, n=20)
    by = {r["method"]: r for r in rows}
    assert set(by) == {f"{r}/{m}" for r in e7.RESTS for m in ("dp", "tau1")} | {"theme"}
    assert all(r["problems"] == "" for r in rows)
    e6_rows = {r["method"]: r for r in e6.run_theme(theme, tab, taus=(1.0,), n=20)}
    assert by["none/tau1"]["rest_share_mean"] == e6_rows["tau1"]["rest_share_mean"]   # same model, same seed
    assert by["phrase/tau1"]["rest_share_mean"] < by["none/tau1"]["rest_share_mean"]
    assert {"rest_beat3_mean", "rest_phrase_end_mean", "rest_other_mean"} <= set(by["theme"])
    md = e7.table_md(e7.summarize(rows), 1)
    assert "E7" in md and "**Theme**" in md
