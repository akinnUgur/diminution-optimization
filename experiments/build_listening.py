"""Build the data of the listening page (listen/index.html).

For the showcase themes (src/showcase.py, e.g. Twinkle Twinkle = Mozart K. 265's
theme) and every theme of the main set, every K in {4, 8, 12, 16} and every lambda of the
E1 sweep it solves the counter DP and the baselines (greedy, best of 100 locally
normalised samples, best of 100 uniform samples), draws one exact sample for every
tau of E6 (src/sampling.py), plus DP-local (no G1) per lambda, and writes the
melodies with their metrics to listen/data.js. The page reads that file with a
<script> tag, so it works when index.html is opened straight from disk (a browser
refuses to fetch a local .json file).

    python -m experiments.build_listening [--workers N] [--themes N]

Takes a few minutes on 12 cores. Do not run it while a timing experiment runs.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from src import config, metrics
from src.baselines import greedy, reachability, sample
from src.data import Theme, load_themes
from src.dp import solve_dp, solve_local
from src.model import Config, Problem
from src.sampling import ExactSampler
from src.render import accompaniment_events, melody_events, theme_events
from src.showcase import showcase_themes
from src.tables import Tables

KS = (4, 8, 12, 16)
LAMBDAS = (-3, -2, -1, -0.5, 0, 0.5, 1, 2, 3)
TAUS = (0.1, 0.25, 0.5, 1, 2)
N_SAMPLES = 100
OUT = config.ROOT / "listen" / "data.js"


def notes(events) -> list[int]:
    """Flat [start, dur, pitch, ...] of the sounding notes (rests dropped)."""
    return [x for s, d, p in events if p is not None for x in (s, d, p)]


def variety(mel) -> dict:
    v = metrics.variety(mel)
    return {"du": v["n_durations"], "rh": v["rhythm_patterns"], "lp": v["big_leap_share"],
            "iv": v["mean_interval"], "rp": v["repeat_share"], "rs": sum(k == "REST" for _, k in mel) / len(mel)}


def describe(mel, theme: Theme, tab: Tables, cfg: Config, score: float) -> dict:
    var = metrics.onset_pitches(mel)
    m = {"J": score,
         "musicality": metrics.musicality(mel, tab, theme.mode),
         "melody": metrics.melody_similarity(var, theme.pitches()),
         "match": metrics.match_rate(mel, theme),
         "density": metrics.density(mel),
         **variety(mel)}
    return {"n": notes(melody_events(mel)), "m": {k: round(v, 3) for k, v in m.items()}}


def all_themes() -> list[Theme]:
    """Showcase themes first (whole), then the main set (first 8 measures, as in the experiments)."""
    return showcase_themes() + load_themes("essen_test")


def build_theme(ti: int) -> dict:
    theme = all_themes()[ti]
    tab = Tables.load()
    theme_mel = [(p, "ON") for p in theme.pitches()]
    out = {"id": theme.id, "title": theme.title, "mode": theme.mode, "measures": theme.n_measures,
           "musicality": round(metrics.musicality(theme_mel, tab, theme.mode), 3),
           "theme": notes(theme_events(theme)), "acc": notes(accompaniment_events(theme)),
           "tv": {k: round(v, 3) for k, v in variety(metrics.theme_melody(theme)).items()},
           "v": {}}
    for lam in LAMBDAS:
        cfg = Config(K=8, lam=lam)
        prob = Problem(theme, tab, cfg)
        sol = solve_local(prob)
        out["v"][f"local|-|{lam:g}"] = describe(prob.decode(sol.states), theme, tab, cfg.local_only(), sol.score)
        for K in KS:
            cfg = Config(K=K, lam=lam)
            prob = Problem(theme, tab, cfg)
            if not prob.g1_valid():
                continue
            R = reachability(prob)
            sols = {"dp": solve_dp(prob), "greedy": greedy(prob, R),
                    "localnorm": max(sample(prob, "local_norm", N_SAMPLES, R=R), key=lambda s: s.score),
                    "uniform": max(sample(prob, "uniform", N_SAMPLES, R=R), key=lambda s: s.score)}
            for name, sol in sols.items():
                if sol.feasible:
                    out["v"][f"{name}|{K}|{lam:g}"] = describe(prob.decode(sol.states), theme, tab, cfg, sol.score)
            for tau in TAUS:                       # one exact sample per tau (seeded, reproducible)
                s = ExactSampler(prob, tau).sample(1)[0]
                if s.feasible:
                    out["v"][f"exact|{K}|{lam:g}|{tau:g}"] = describe(prob.decode(s.states), theme, tab, cfg, s.score)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--themes", type=int, default=None, help="only the first N themes")
    args = ap.parse_args()

    n = len(all_themes()) if args.themes is None else args.themes
    t0 = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        themes = list(ex.map(build_theme, range(n)))
    data = {"ks": KS, "lambdas": LAMBDAS, "taus": TAUS, "ticksPerMeasure": config.TICKS_PER_MEASURE,
            "methods": {"dp": "Counter DP (optimal)", "exact": "Exact sampling at temperature τ (one sample)",
                        "greedy": "Greedy",
                        "localnorm": "Locally normalised sampling (approximate), best of 100",
                        "uniform": "Uniform random, best of 100",
                        "local": "DP-local (no G1, ablation)"},
            "themes": themes}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    js = "// Generated by experiments/build_listening.py - do not edit.\n"
    js += "window.LISTEN_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n"
    OUT.write_text(js, encoding="utf-8", newline="\n")
    n_var = sum(len(t["v"]) for t in themes)
    print(f"{n} themes, {n_var} melodies, {OUT.stat().st_size / 1e6:.1f} MB -> {OUT} "
          f"({time.perf_counter() - t0:.0f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
