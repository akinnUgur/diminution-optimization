"""The experiments with --model event (src/backend.py switches every B.<name>)."""

from concurrent.futures import ProcessPoolExecutor

import pytest

from src import backend
from src.data import load_themes


@pytest.fixture
def B():
    backend.use("event")
    yield backend
    backend.use("grid")


def test_backend_switch_and_paths(B):
    from src.event.model import EventConfig, EventProblem
    assert B.Config is EventConfig and B.Problem is EventProblem
    assert B.results_dir().name == "event" and B.figures_dir().name == "event"
    with pytest.raises(ValueError):
        B.use("nope")


def test_worker_processes_follow_the_parent(B):
    with ProcessPoolExecutor(max_workers=1) as ex:
        assert ex.submit(backend.current).result() == "event"


def test_grid_is_the_default():
    from src.model import Config
    assert backend.NAME == "grid" and backend.Config is Config


def test_e0_event(B, tmp_path):
    from experiments import e0_ablation as e0
    themes = [t.truncate(2) for t in load_themes()[:2]]
    rows, mels = e0.run(themes, B.load_tables(), K=8)
    for r in rows:
        assert r["problems"] == ""
        assert r["dp_K8_density"] == 8
        assert r["dp_local_score"] >= r["dp_K8_score"] - 1e-9


def test_e1_event_match_grows_with_lambda(B):
    from experiments import e1_lambda as e1
    tab = B.load_tables()
    for theme in load_themes()[:2]:
        rows = e1.run_theme(theme.truncate(2), K=8, lambdas=(-1, 0, 1, 3), tab=tab)
        assert all(r["problems"] == "" for r in rows)
        E = [r["E"] for r in rows]
        assert E == sorted(E)


def test_e2_event_case(B):
    from experiments import e2_methods as e2
    theme = load_themes()[0].truncate(2)
    rows = e2.run_case(theme, K=8, lam=-1.0, repeats=1, tab=B.load_tables())
    by = {r["method"]: r for r in rows}
    assert set(by) == set(e2.METHODS)
    assert all(r["problems"] == "" for r in rows)
    assert by["dp"]["gap_pct"] == 0 and abs(by["ilp"]["gap_pct"]) < 1e-6
    for m in e2.METHODS[2:]:
        assert by[m]["gap_pct"] >= 0


def test_e3_event_case(B):
    from experiments import e3_scaling as e3
    theme = e3.long_themes(1)[0]
    dp, ilp = e3.run_case(theme, "length", 2, 2, "G1+G2+G3", repeats=1, time_limit=60, slow=10, tab=B.load_tables())
    assert dp["problems"] == "" and dp["status"] == ilp["status"] == "optimal"
    assert abs(dp["score"] - ilp["score"]) < 1e-6
    assert ilp["lp_bound"] >= ilp["score"] - 1e-6


def test_e4_e5_e6_event(B):
    from experiments import e4_style as e4
    from experiments import e5_showcase as e5
    from experiments import e6_tau as e6
    tab = B.load_tables()
    rows = e4.run_bach_theme(load_themes("bach")[0].truncate(2), tab, lambdas=(0, 1), n=10)
    assert all(r["problems"] == "" for r in rows)
    rows, _ = e5.run(lambdas=(0, 1), write=False)
    assert all(r["problems"] == "" for r in rows)
    rows = e6.run_theme(load_themes()[0].truncate(2), tab, taus=(0.1, 1.0), n=20)
    assert all(r["problems"] == "" for r in rows)


def test_e8_compare_theme():
    from experiments import e8_compare as e8
    rows, hist = e8.run_theme(load_themes()[0].truncate(4), n=20)
    assert all(r["problems"] == "" for r in rows)
    assert {r["method"] for r in rows} == {"theme", *e8.METHODS}
    s = e8.summarize(rows, [hist])
    assert s[0]["method"] == "theme" and s[0]["tv_dur"] == 0
    assert "TV durations" in e8.table_md(s)


@pytest.mark.parametrize("name", ["e0_ablation", "e1_lambda", "e2_methods", "e3_scaling", "e4_style",
                                  "e5_showcase", "e6_tau", "verify_dp_ilp"])
def test_every_experiment_accepts_model_flag(name):
    """main() builds its parser with --model (a local name must not shadow the backend module B)."""
    import subprocess
    import sys
    out = subprocess.run([sys.executable, "-m", f"experiments.{name}", "--help"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-500:]
    assert "--model" in out.stdout


def test_tables_name_the_event_state_space(B):
    from experiments import e2_methods as e2
    from experiments import e3_scaling as e3
    rows = e2.run_case(load_themes()[0].truncate(2), K=8, lam=-1.0, repeats=1, tab=B.load_tables())
    rows.append(e2.theme_row(load_themes()[0].truncate(2), 8, -1.0))
    md = e2.table_md(e2.summarize(rows), repeats=1, n_themes=1)
    assert "(K+1)" not in md and "3·" not in md and "Event DP extended states" in md
    md3 = e3.table_md([], 1, 1, 60, 10, "test")
    assert "rest events" in md3


def test_e0_positions_do_not_report_grid_log_odds(B):
    from experiments import e0_ablation as e0
    themes = [t.truncate(2) for t in load_themes()[:2]]
    tab = B.load_tables()
    _, mels = e0.run(themes, tab, K=8)
    assert all("log_odds" not in r for r in e0.position_table(themes, mels, tab, K=8))


def test_e1_midi_dir_is_per_model(B):
    from experiments import e1_lambda as e1
    assert "event" in e1.midi_dir(False).parts


def test_e8_paper_figure(tmp_path):
    from experiments import e8_compare as e8
    _, hist = e8.run_theme(load_themes()[0].truncate(4), n=20)
    path = tmp_path / "r.png"
    e8.paper_figure([hist], path)
    assert path.stat().st_size > 0
