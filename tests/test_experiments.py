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
