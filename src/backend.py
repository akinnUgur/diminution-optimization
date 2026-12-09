"""Model switch for the experiments: "grid" (the paper's model, default) or "event" (src/event).

    from src import backend as B
    B.use(args.model)                  # first thing in main(), before any worker pool starts
    prob = B.Problem(theme, B.load_tables(), B.Config(K=8))
    sol = B.solve_dp(prob)

use() also sets the environment variable DIMINUTION_MODEL, so worker processes (spawned, they
import this module afresh) bind the same model. Event results go to results/event/ and
figures/event/; the grid model's files stay where they are.
"""

from __future__ import annotations

import os
from pathlib import Path

from . import config

ENV = "DIMINUTION_MODEL"
MODELS = ("grid", "event")
NAME = "grid"


def use(model: str) -> None:
    if model not in MODELS:
        raise ValueError(f"unknown model {model!r}, expected one of {MODELS}")
    os.environ[ENV] = model
    _bind(model)


def _bind(model: str) -> None:
    global NAME, Config, Problem, solve_dp, solve_local, solve_ilp, ExactSampler, greedy, sample, reachability
    global load_tables
    if model == "grid":
        from .baselines import greedy, reachability, sample
        from .dp import solve_dp, solve_local
        from .ilp import solve_ilp
        from .model import Config, Problem
        from .sampling import ExactSampler
        from .tables import Tables
        load_tables = Tables.load
    else:
        from .event.baselines import greedy, reachability, sample
        from .event.dp import solve_dp, solve_local
        from .event.ilp import solve_ilp
        from .event.model import EventConfig as Config
        from .event.model import EventProblem as Problem
        from .event.sampling import ExactSampler
        from .event.tables import EventTables
        load_tables = EventTables.load
    NAME = model


def current() -> str:
    return NAME


def results_dir() -> Path:
    if NAME == "grid":
        return config.RESULTS_DIR
    (config.RESULTS_DIR / "event").mkdir(parents=True, exist_ok=True)
    return config.RESULTS_DIR / "event"


def figures_dir() -> Path:
    if NAME == "grid":
        return config.FIGURES_DIR
    (config.FIGURES_DIR / "event").mkdir(parents=True, exist_ok=True)
    return config.FIGURES_DIR / "event"


def add_argument(ap) -> None:
    ap.add_argument("--model", choices=MODELS, default="grid",
                    help="grid = the paper's model (default); event = the event model (src/event), "
                         "results in results/event/ and figures/event/")


_bind(os.environ.get(ENV, "grid"))
