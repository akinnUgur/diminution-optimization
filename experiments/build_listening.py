"""Build the data of the listening page (listen/index.html).

For the showcase themes (src/showcase.py, e.g. Twinkle Twinkle = Mozart K. 265's
theme) and every theme of the main set, every K in {4, 8, 12, 16} and every lambda of the
E1 sweep it solves the counter DP and the baselines (greedy, best of 100 locally
normalised samples, best of 100 uniform samples), draws one exact sample for every
tau of E6 (src/sampling.py), plus DP-local (no G1) per lambda. It does this for both
models: the grid model (the paper's) goes to listen/data.js, the event model (src/event)
to listen/data_event.js, and the page shows the two side by side. The page reads both
files with <script> tags, so it works when index.html is opened straight from disk
(a browser refuses to fetch a local .json file).

    python -m experiments.build_listening [--workers N] [--themes N]

Takes about ten minutes on 12 cores. Do not run it while a timing experiment runs.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

from src import baselines, config, dp, metrics, model, sampling
from src.data import Theme, load_themes
from src.event import baselines as ev_baselines
from src.event import dp as ev_dp
from src.event import model as ev_model
from src.event import sampling as ev_sampling
from src.event.tables import EventTables
from src.render import accompaniment_events, melody_events, theme_events
from src.showcase import showcase_themes
from src.tables import Tables

KS = (4, 8, 12, 16)
LAMBDAS = (-3, -2, -1, -0.5, 0, 0.5, 1, 2, 3)
TAUS = (0.1, 0.25, 0.5, 1, 2)
N_SAMPLES = 100
OUT = config.ROOT / "listen" / "data.js"
OUT_EVENT = config.ROOT / "listen" / "data_event.js"
# per model: Config, Problem, solve_dp, solve_local, greedy, sample, reachability, ExactSampler, tables
MODELS = {"grid": (model.Config, model.Problem, dp.solve_dp, dp.solve_local, baselines.greedy, baselines.sample,
                   baselines.reachability, sampling.ExactSampler, Tables.load),
          "event": (ev_model.EventConfig, ev_model.EventProblem, ev_dp.solve_dp, ev_dp.solve_local,
                    ev_baselines.greedy, ev_baselines.sample, ev_baselines.reachability, ev_sampling.ExactSampler,
                    EventTables.load)}


def notes(events) -> list[int]:
    """Flat [start, dur, pitch, ...] of the sounding notes (rests dropped)."""
    return [x for s, d, p in events if p is not None for x in (s, d, p)]


def rounded(d: dict) -> dict:
    return {k: None if v != v else round(v, 3) for k, v in d.items()}     # nan (no rests) -> null


def variety(mel) -> dict:
    v = metrics.variety(mel)
    return {"du": v["n_durations"], "rh": v["rhythm_patterns"], "lp": v["big_leap_share"],
            "iv": v["mean_interval"], "rp": v["repeat_share"], "rs": sum(k == "REST" for _, k in mel) / len(mel),
            "rl": metrics.rest_regions(mel, Q=config.TICKS_PER_MEASURE)["rest_mean_len"]}


def describe(mel, theme: Theme, tab: Tables, score: float) -> dict:
    var = metrics.onset_pitches(mel)
    m = {"J": score,
         "musicality": metrics.musicality(mel, tab, theme.mode),
         "melody": metrics.melody_similarity(var, theme.pitches()),
         "match": metrics.match_rate(mel, theme),
         "density": metrics.density(mel),
         **variety(mel)}
    return {"n": notes(melody_events(mel)), "m": rounded(m)}


def all_themes() -> list[Theme]:
    """Showcase themes first (whole), then the main set (first 8 measures, as in the experiments)."""
    return showcase_themes() + load_themes("essen_test")


def build_theme(job: tuple[int, str]) -> dict:
    """One theme with one model ("grid" or "event"); the grid job also carries the theme itself."""
    ti, name = job
    Config, Problem, solve_dp, solve_local, greedy, sample, reachability, ExactSampler, load = MODELS[name]
    theme = all_themes()[ti]
    tab = load()
    out = {"id": theme.id, "v": {}}
    if name == "grid":
        theme_mel = [(p, "ON") for p in theme.pitches()]
        out.update({"title": theme.title, "mode": theme.mode, "measures": theme.n_measures,
                    "musicality": round(metrics.musicality(theme_mel, tab, theme.mode), 3),
                    "theme": notes(theme_events(theme)), "acc": notes(accompaniment_events(theme)),
                    "tv": rounded(variety(metrics.theme_melody(theme)))})
    for lam in LAMBDAS:
        prob = Problem(theme, tab, Config(K=8, lam=lam))
        sol = solve_local(prob)
        out["v"][f"local|-|{lam:g}"] = describe(prob.decode(sol.states), theme, tab, sol.score)
        for K in KS:
            prob = Problem(theme, tab, Config(K=K, lam=lam))
            if not prob.g1_valid():
                continue
            R = reachability(prob)
            sols = {"dp": solve_dp(prob), "greedy": greedy(prob, R),
                    "localnorm": max(sample(prob, "local_norm", N_SAMPLES, R=R), key=lambda s: s.score),
                    "uniform": max(sample(prob, "uniform", N_SAMPLES, R=R), key=lambda s: s.score)}
            for method, sol in sols.items():
                if sol.feasible:
                    out["v"][f"{method}|{K}|{lam:g}"] = describe(prob.decode(sol.states), theme, tab, sol.score)
            for tau in TAUS:                       # one exact sample per tau (seeded, reproducible)
                s = ExactSampler(prob, tau).sample(1)[0]
                if s.feasible:
                    out["v"][f"exact|{K}|{lam:g}|{tau:g}"] = describe(prob.decode(s.states), theme, tab, s.score)
    return out


def write_js(path, var: str, payload: dict, note: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    js = f"// Generated by experiments/build_listening.py - do not edit.{note}\n"
    js += f"window.{var} = " + json.dumps(payload, separators=(",", ":")) + ";\n"
    path.write_text(js, encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--themes", type=int, default=None, help="only the first N themes")
    args = ap.parse_args()

    n = len(all_themes()) if args.themes is None else args.themes
    t0 = time.perf_counter()
    jobs = [(i, m) for i in range(n) for m in MODELS]
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        built = dict(zip(jobs, ex.map(build_theme, jobs)))
    themes = [built[(i, "grid")] for i in range(n)]
    event = [built[(i, "event")] for i in range(n)]
    data = {"ks": KS, "lambdas": LAMBDAS, "taus": TAUS, "ticksPerMeasure": config.TICKS_PER_MEASURE,
            "methods": {"dp": "Counter DP (optimal)", "exact": "Exact sampling at temperature τ (one sample)",
                        "greedy": "Greedy",
                        "localnorm": "Locally normalised sampling (approximate), best of 100",
                        "uniform": "Uniform random, best of 100",
                        "local": "DP-local (no G1, ablation)"},
            "themes": themes}
    write_js(OUT, "LISTEN_DATA", data)
    write_js(OUT_EVENT, "LISTEN_DATA_EVENT", {"themes": event}, " Event model (src/event).")
    n_var = sum(len(t["v"]) for t in themes + event)
    size = (OUT.stat().st_size + OUT_EVENT.stat().st_size) / 1e6
    print(f"{n} themes, {n_var} melodies, {size:.1f} MB -> {OUT}, {OUT_EVENT} ({time.perf_counter() - t0:.0f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
