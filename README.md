# diminution-optimization

**Melodic diminution as constrained integer optimization.** CSE 5013 Optimization Theory term project.

A monophonic theme is turned into an ornamented variation, the way classical variations fill the space
between a theme's notes with shorter ones. No neural network is involved: the notes on the theme's strong
beats (the *skeleton*) are kept, and every tick in between is filled by optimization. Three exact methods
are used: a Viterbi DP, a counter DP and an ILP (OR-Tools / SCIP). Exact constrained sampling is added on
the same lattice.

![Graphical abstract](figures/graphical_abstract.png)

- **Paper** (IEEE conference format, 8 pages): [paper/main.pdf](paper/main.pdf)
- **Listening page**: [listen/index.html](listen/index.html) (open it locally, see [below](#listening-page))
- Detailed formulation and implementation notes (in Turkish): [docs/formulasyon.md](docs/formulasyon.md),
  [docs/uygulama_notlari.md](docs/uygulama_notlari.md)

### Main results

- The counter DP and the ILP return the same optimum in all 560 test cases; the DP is about 12× faster.
- The LP relaxation is integral in 238 of 240 instances (at most 2 branch-and-bound nodes), even with the
  side constraints.
- The certified optimum is monotonous: one note value, and nearly the same rhythm in every measure. The
  objective rewards the most typical melody.
- Exact sampling from p ∝ exp(J/τ) solves the entropy-regularized problem exactly. At τ = 1 its melodies come
  close to the themes' variety, at about a third of the loss of the usual locally normalized sampler.

## Requirements

- **Python 3.11 or newer** (3.11, 3.12 and 3.13 are supported)
- git

No extra download is needed. The corpus (Essen folk songs, Bach chorales) ships with the music21 package,
and the ILP solver (SCIP) is included in OR-Tools.

## Installation

### Windows (PowerShell)

```powershell
git clone https://github.com/akinnUgur/diminution-optimization.git
cd diminution-optimization
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> If PowerShell does not allow running scripts, use `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`,
> or skip activation and call `.\.venv\Scripts\python.exe -m pytest` directly.

### Linux / macOS

```bash
git clone https://github.com/akinnUgur/diminution-optimization.git
cd diminution-optimization
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Tests

```bash
python -m pytest
```

This takes about 2 minutes, and all tests must pass. They cover:

- the environment (Python version, dependencies, the SCIP solver, the music21 corpus);
- data processing (pick-up alignment, ties, tables);
- the melody similarity metric;
- correctness:
  - DP = ILP and brute force;
  - an independent constraint checker and an independent score checker;
  - greedy and samples ≤ DP;
  - exact sampling: a chi-square test against enumeration, and log Z.

The **160 "skipped" tests are expected.** They are slow tests that check DP = ILP on every test theme.
There are two ways to run them:

```bash
python -m experiments.verify_dp_ilp          # parallel, ~5-10 min, output: results/verify_dp_ilp_lam0.csv
python -m pytest --runslow                   # the same check, sequential, ~5 min
```

## Data

The processed data ship with the repository, so the corpus does not have to be processed again:
`data/processed/tables.json`, `data/processed/event_tables.json` (event model), `data/processed/themes.json`
and `results/data_stats.csv`. To rebuild them
from scratch (a few minutes):

```bash
python -m src.data
```

## Experiments

Each experiment writes raw CSV files to `results/` and figures to `figures/`. All results ship with the
repository.

```bash
python -m experiments.e0_ablation    # E0: note density without G1 (~10 s)
python -m experiments.e1_lambda      # E1: λ sweep (~15 s; --midi writes example MIDI to out/e1/)
python -m experiments.e1_lambda --match sounding   # with the first definition of E (ablation): results/e1_v1/, figures/e1_v1_*.png
python -m experiments.e2_methods     # E2: method comparison, 320 cases, 5 repeats (~1 h; table: results/e2_table.md)
python -m experiments.e3_scaling     # E3: scaling of DP vs ILP in length and pitch range (~40 min; table: results/e3_table.md)
python -m experiments.e4_style       # E4: style test, Essen tables on Bach sopranos (~10 s; table: results/e4_table.md)
python -m experiments.e5_showcase    # E5: showcase, Twinkle Twinkle (MIDI: results/e5_midi/, figure: figures/e5_twinkle.png)
python -m experiments.e6_tau         # E6: temperature sweep of exact sampling (~20 s; table: results/e6_table.md)
python -m experiments.e7_rests       # E7: rest model ablation, not in the paper (~80 s; table: results/e7_table.md)
python -m experiments.e8_compare     # E8: grid model vs event model, Section VII of the paper (table: results/event/e8_table.md, figure: figures/event/e8_rhythm.png)
```

E2 and E3 measure running times, so run each one on its own on an otherwise idle machine.

### Event model (Section VII of the paper)

`src/event/` is a second model of the same problem: a melody is a sequence of *events* (a note or a rest,
with its duration) instead of one ON / HOLD / REST label per tick. It has the same solvers (counter DP,
ILP and LP relaxation, exact sampling, baselines); with the grid model's rhythm score
(`EventConfig(rhythm="grid")`) it reproduces the grid model's optimum and log Z exactly, which the tests
check. Every experiment above except E7 runs with it through `--model event`; its results go to
`results/event/` and `figures/event/`:

```bash
python -m experiments.e1_lambda --model event
python -m experiments.verify_dp_ilp --model event
```

Design notes (in Turkish): [docs/superpowers/specs/2026-12-09-event-model-design.md](docs/superpowers/specs/2026-12-09-event-model-design.md).

## Paper and graphical abstract

- Paper: [paper/main.pdf](paper/main.pdf). The sources are in `paper/` (`main.tex`, `sections/`,
  `refs.bib`, `figures/`).
- Graphical abstract: [figures/graphical_abstract.png](figures/graphical_abstract.png)

Every number and figure in the paper is produced by the experiment scripts above (`results/`, `figures/`).
To rebuild the graphical abstract (it reads the E6 results; a few seconds):

```bash
python -m experiments.graphical_abstract
```

To compile the paper, use pdfLaTeX + BibTeX (for example MiKTeX or TeX Live). Run these commands in `paper/`:

```bash
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

The figures in `paper/figures/` are copies of the files in `figures/`. If you rerun an experiment, copy the
new PNG there as well.

## Listening page

Clone the repository and open `listen/index.html` in a browser. Double-clicking is enough: no server and no
internet connection are needed. GitHub only shows the file's source, not the page.

On the page you can:

- listen to the theme and the variations of both models, the grid model of the paper and the event model,
  one under the other;
- choose the method: counter DP, exact sampling, greedy, locally normalized sampling, uniform random, or
  DP-local;
- set K, λ and, for exact sampling, the temperature τ;
- follow the notes on a piano roll;
- compare the measures of the two variations with the theme's (rest share, rest length, note values, …).

The sound comes from a small synthesizer in the browser.

The page's data (`listen/data.js` for the grid model, `listen/data_event.js` for the event model) ship with
the repository. To rebuild them (~15 min on 12 cores):

```bash
python -m experiments.build_listening
```

## Usage example

```python
from src.data import load_themes
from src.tables import Tables
from src.model import Config, Problem
from src.dp import solve_dp
from src.ilp import solve_ilp
from src.render import write_midi, piano_roll

theme = load_themes("essen_test")[0]            # one of the 40 Essen test themes
prob = Problem(theme, Tables.load(), Config(K=8, lam=-1.0))
sol = solve_dp(prob)                             # counter DP (exact)
print(sol.score, solve_ilp(prob).score)          # the ILP gives the same optimum
from src.sampling import sample_exact
samples = sample_exact(prob, tau=1.0, n=10)      # exact sampling; approaches the optimum as tau -> 0
mel = prob.decode(sol.states)                    # [(midi_pitch, "ON"|"HOLD"|"REST"), ...]
write_midi(mel, theme, "out/variation.mid", accompaniment=True)
piano_roll(theme, mel, "out/variation.png")
```

## Repository layout

```
src/
  config.py      # constants, seed, paths
  data.py        # corpus reading, filters, transposition, grid, train/test split
  tables.py      # pitch bigram (major/minor) and rhythm tables
  model.py       # P, S, skeleton, transition/node scores, constraints
  dp.py          # DP-local (Viterbi), counter DP
  ilp.py         # OR-Tools / SCIP model
  baselines.py   # reachability table, greedy, uniform, locally normalized (approximate) sampling
  sampling.py    # exact constrained sampling (temperature τ) on the counter-DP lattice
  timing.py      # timing (wall clock + CPU), switching off Windows power throttling
  metrics.py     # melody similarity, musicality, match rate, variety, constraint/score checkers
  render.py      # MIDI, accompaniment, piano roll
  showcase.py    # hand-entered showcase themes (Twinkle Twinkle = the theme of Mozart's K. 265)
  backend.py     # --model grid | event for the experiments
  event/         # event model: tables, model, dp, ilp, sampling, baselines (same API as above)
listen/          # listening page (index.html, app.js, style.css, data.js)
experiments/     # experiment scripts (verify_dp_ilp.py, e0_ablation.py … e8_compare.py, build_listening.py, graphical_abstract.py)
tests/           # pytest tests
data/processed/  # processed data (tables, test themes)
results/         # raw results (CSV)
figures/         # figures
paper/           # paper (main.tex, sections/, refs.bib, figures/, main.pdf)
docs/            # formulasyon.md (spec), uygulama_notlari.md (in Turkish)
```
