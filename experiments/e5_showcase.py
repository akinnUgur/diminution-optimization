"""E5 - showcase: Twinkle Twinkle (the theme of Mozart's variations K. 265).

The theme (src/showcase.py, 12 measures of 4/4 = 24 measures of Mozart's 2/4) with
    counter DP, K = 16 (every tick a note, like Mozart's Var. 1 in sixteenths) and K = 8,
    every lambda of E1; exact samples (tau = 0.5 and 1, one each, seeded) at lambda 0 and 1.
Per melody: Melody(variation, theme), musicality, match rate, variety.

Mozart's Var. 1 as reference (spec 7, E5): if data/showcase/k265_var1.musicxml exists
(right hand in part 0, C major, 2/4 or 4/4), the script also reports
    Melody(our variation, Mozart Var. 1)
    Melody(skeleton(Var. 1), skeleton(theme))   validation of the skeleton constraint
Without the file these columns stay empty: the notes are not typed in from memory.

Outputs
    results/e5_showcase.csv        one row per melody
    results/e5_table.md            the table
    results/e5_midi/*.mid          theme and variations, with the left-hand accompaniment
    figures/e5_twinkle.png         piano roll of the theme and four variations

    python -m experiments.e5_showcase
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from experiments.e1_lambda import LAMBDAS
from src import config, metrics
from src.data import Note, Theme
from src import backend as B
from src.tables import Tables          # type hints; the event model uses its subclass EventTables
from src.render import piano_roll_panels, write_midi, write_theme_midi
from src.showcase import twinkle

KS = (16, 8)
SAMPLE_LAMBDAS = (0, 1)
TAUS = (0.5, 1)
REFERENCE = config.ROOT / "data" / "showcase" / "k265_var1.musicxml"
def midi_dir() -> Path:
    return B.results_dir() / "e5_midi"
Q = 16


def load_reference(path: Path, n_measures: int) -> Theme | None:
    """Part 0 of a MusicXML file as a Theme on the 16-tick grid (4 ticks per quarter)."""
    if not path.exists():
        return None
    from music21 import converter

    part = converter.parse(str(path)).parts[0].flatten().notes
    notes = []
    for n in part:
        p = max(n.pitches).midi if n.isChord else n.pitch.midi           # top note (skyline)
        start, dur = round(float(n.offset) * 4), max(1, round(float(n.quarterLength) * 4))
        if start < n_measures * Q:
            notes.append(Note(start, dur, p))
    return Theme("showcase/k265_var1", "mozart", "major", tuple(notes), n_measures, "Mozart K. 265, Var. 1")


def skeleton(mel, Q: int = Q) -> list[int]:
    return metrics.skeleton_pitches(mel, Q)


def evaluate(mel, theme: Theme, tab: Tables, ref_mel) -> dict:
    var = metrics.onset_pitches(mel)
    out = {"melody_sim": metrics.melody_similarity(var, theme.pitches()),
           "musicality": metrics.musicality(mel, tab, theme.mode),
           "match_rate": metrics.match_rate(mel, theme), **metrics.variety(mel)}
    if ref_mel is not None:
        out["melody_sim_mozart"] = metrics.melody_similarity(var, metrics.onset_pitches(ref_mel))
    return out


def run(tab: Tables | None = None, lambdas=LAMBDAS, write: bool = True) -> tuple[list[dict], dict]:
    tab = tab or B.load_tables()
    theme = twinkle()
    ref = load_reference(REFERENCE, theme.n_measures)
    ref_mel = metrics.theme_melody(ref) if ref else None
    theme_mel = metrics.theme_melody(theme)
    rows, mels = [], {}

    def add(name, K, lam, tau, mel, score, cfg):
        err = metrics.check_constraints(mel, theme, cfg)
        J = metrics.objective(mel, theme, tab, cfg)["J"]
        rows.append({"melody": name, "K": K, "lam": lam, "tau": tau, "score": round(score, 4),
                     **{k: round(v, 4) for k, v in evaluate(mel, theme, tab, ref_mel).items()},
                     "problems": "; ".join(err[:1] + (["score mismatch"] if abs(J - score) > 1e-6 else []))})
        mels[name] = mel

    for K in KS:
        for lam in lambdas:
            cfg = B.Config(K=K, lam=lam)
            prob = B.Problem(theme, tab, cfg)
            sol = B.solve_dp(prob)
            add(f"dp_K{K}_lam{lam:g}", K, lam, "", prob.decode(sol.states), sol.score, cfg)
        for lam in SAMPLE_LAMBDAS:
            cfg = B.Config(K=K, lam=lam)
            prob = B.Problem(theme, tab, cfg)
            for tau in TAUS:
                s = B.ExactSampler(prob, tau).sample(1)[0]
                add(f"exact_K{K}_lam{lam:g}_tau{tau:g}", K, lam, tau, prob.decode(s.states), s.score, cfg)
    th = {"melody": "theme", "K": "", "lam": "", "tau": "", "score": "",
          **{k: round(v, 4) for k, v in evaluate(theme_mel, theme, tab, ref_mel).items()}, "problems": ""}
    rows.append(th)
    extra = {"reference": ref is not None}
    if ref is not None:
        rows.append({"melody": "mozart_var1", **{k: round(v, 4) for k, v in
                                                 evaluate(ref_mel, theme, tab, ref_mel).items()}, "problems": ""})
        extra["skeleton_sim"] = metrics.melody_similarity(skeleton(ref_mel), skeleton(theme_mel))

    if write:
        write_theme_midi(theme, midi_dir() / "twinkle_theme.mid")
        for name, mel in mels.items():
            write_midi(mel, theme, midi_dir() / f"twinkle_{name}.mid", accompaniment=True)
        panels = [("Counter DP, K = 16, λ = 0", mels["dp_K16_lam0"], "#257de0"),
                  ("Counter DP, K = 16, λ = 1", mels["dp_K16_lam1"], "#257de0"),
                  ("Exact sample τ = 1, K = 16, λ = 1", mels["exact_K16_lam1_tau1"], "#2a9d63"),
                  ("Counter DP, K = 8, λ = 1", mels["dp_K8_lam1"], "#257de0"),
                  ("Exact sample τ = 1, K = 8, λ = 1", mels["exact_K8_lam1_tau1"], "#2a9d63")]
        piano_roll_panels(theme, panels, B.figures_dir() / "e5_twinkle.png",
                          title="E5: Twinkle Twinkle (Mozart K. 265 theme)")
    return rows, extra


def table_md(rows: list[dict], extra: dict) -> str:
    cols = ["melody_sim", "musicality", "match_rate", "n_durations", "rhythm_patterns", "big_leap_share",
            "mean_interval", "repeat_share"] + (["melody_sim_mozart"] if extra["reference"] else [])
    head = {"melody_sim": "Melody (theme)", "musicality": "musicality", "match_rate": "match",
            "n_durations": "durations", "rhythm_patterns": "rhythms / measure", "big_leap_share": "leaps > 4",
            "mean_interval": "mean abs. interval", "repeat_share": "repeats", "melody_sim_mozart": "Melody (Mozart Var. 1)"}

    def f(v):
        return "–" if v in ("", None) or v != v else f"{v:.2f}"

    lines = ["# E5 - showcase: Twinkle Twinkle (Mozart K. 265 theme), 12 measures", "",
             "| melody | J | " + " | ".join(head[c] for c in cols) + " |", "|---|---|" + "---|" * len(cols)]
    for r in rows:
        lines.append(f"| {r['melody']} | {f(r.get('score', ''))} | " + " | ".join(f(r.get(c, '')) for c in cols) + " |")
    lines.append("")
    if extra["reference"]:
        lines.append(f"Melody(skeleton(Mozart Var. 1), skeleton(theme)) = {extra['skeleton_sim']:.3f}")
    else:
        lines.append(f"Mozart's Var. 1 is not in the repository ({REFERENCE.relative_to(config.ROOT).as_posix()} missing), "
                     "so the comparison with it is not computed.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    B.add_argument(ap)
    B.use(ap.parse_args().model)
    rows, extra = run()
    R = B.results_dir()
    path = R / "e5_showcase.csv"
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    md = table_md(rows, extra)
    (R / "e5_table.md").write_text(md, encoding="utf-8", newline="\n")
    print(md)
    bad = [r for r in rows if r.get("problems")]
    for r in bad:
        print("ERR", r["melody"], r["problems"])
    print(f"{len(rows) - len(bad)}/{len(rows)} rows OK -> {path}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
