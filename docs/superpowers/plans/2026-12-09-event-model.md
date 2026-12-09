# Event Model Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an event-based (semi-Markov) diminution model beside the grid model, with the same solver API, and run every experiment with both models.

**Architecture:** New package `src/event/` (tables, model, dp, ilp, sampling, baselines) mirroring the grid modules; the DAG has boundary nodes B(τ, m, r) and note-start nodes U(τ, p). `src/backend.py` picks grid or event from `--model` (env var `DIMINUTION_MODEL` so worker processes follow). Event outputs go to `results/event/`, `figures/event/`.

**Tech Stack:** Python 3.11+, numpy, OR-Tools (SCIP, GLOP), pytest, matplotlib.

**Spec:** `docs/superpowers/specs/2026-12-09-event-model-design.md`

## Global Constraints

- Grid model code paths and all existing results stay unchanged; the existing test suite keeps passing.
- d_max default 16; α = 0.1 (config.ALPHA) for duration smoothing; PHRASE = 4 rows.
- Event tuple: `(start, dur, kind, pitch)`, kind ∈ {"ON", "REST"} (ON = note), rest pitch = memory pitch.
- G3 in the event model counts rest events per measure.
- Run from a fresh clone: `data/processed/event_tables.json` is committed, built by `python -m src.data`.
- Timing experiments (E2, E3) run alone, sequentially, on an idle machine.
- No commit until the end; one commit on `event-model`, no push.

## Review Focus

1. Events crossing a bar line under G1 (exit with c1 = K; fully covered measure invalid) — DP, ILP, sampler and reachability must agree.
2. Rest after rest and rest at τ = 0 or at a skeleton tick must be impossible in every solver.
3. Bridge: `rhythm="grid"`, d_max ≥ T gives the grid optimum and log Z exactly.
4. Pick-up themes: phrase row uses first_full on both corpus and theme side.
5. Workers in ProcessPoolExecutor must run the model chosen in the parent (env var).

---

### Task 1: Event tables

**Files:** Create `src/event/__init__.py`, `src/event/tables.py`; Modify `src/data.py` (build writes `data/processed/event_tables.json`), `src/config.py` (`EVENT_TABLES_PATH`, `D_MAX = 16`); Test `tests/test_event.py`.

**Interfaces — Produces:** `EventTables(Tables)` with `rest_after_note (4, Q)`, `after_note (4, Q)`, `dur_note (Q, D)`, `dur_rest (Q, D)`; methods `rho(row, pos)`, `log_rho`, `log_not_rho`, `log_dur(kind, pos, d)` (add-α over 1..D, −inf for d > D); `count_event_tables(rhythm_data, base: Tables, alpha, Q, D) -> EventTables`; `EventTables.load(path=None)`, `save_event_counts(path)`.

- [ ] Test: toy corpus `[([[0,4,60],[8,4,62]], 0, 16)]` → one note-after-note at pos 8? (no: event after first note at pos 4 is a rest) → rest_after_note[0,4] = 1, after_note[0,4] = 1; after_note[0,8] = 0 (after rest); dur_note[0,4] = dur_note[8,4] = 1; dur_rest[4,4] = 1. Pick-up song uses row (b − 1) mod 4.
- [ ] Implement, run, rebuild data, commit at end.

### Task 2: Event problem, decode, score, checkers

**Files:** Create `src/event/model.py`; Modify `src/metrics.py` (`objective` and `check_constraints` event-aware via `getattr(cfg, "model", "grid") == "event"`).

**Interfaces — Produces:** `EventConfig(Config)` with `rhythm: str = "event"`, `d_max: int = 16`, `model = "event"` (class attribute); `local_only()` keeps the class. `EventProblem(theme, tables, cfg, P=None)` with `T, Q, n_measures, P, nP, S (= 2 nP), skeleton, max_leap, match_target, first_full, g1_valid(), skeleton_per_measure(), decode(events) -> Decoded, score(events) -> float, events_from_decoded(mel)`, compiled arrays `trans[m, p]` (−inf illegal), `big[m, p]`, `kind_note[τ, r]`, `kind_rest[τ]`, `dur_note[τ, d]`, `dur_rest[τ, d]` (−inf illegal incl. skeleton crossing / end / d_max), `note_ok[τ, p]`, `E[τ, d, p]`.

- [ ] Tests: decode round trip; score of a hand-built melody equals metrics.objective; checker flags rest > d_max and counts rest events for G3.

### Task 3: DP

**Files:** Create `src/event/dp.py` (`solve_dp(prob, method=None)`, `solve_local(prob)`); Test brute force + bridge in `tests/test_event.py`.

- [ ] Tests: brute force over all event sequences on a toy (T = 8) equals DP for G1/G2/G3 configs; bridge vs grid `solve_dp` on QUICK_THEMES (K 4, 8; λ 0, −1; G1 and G1+G2) with `rhythm="grid"`, `d_max=T`.

### Task 4: ILP and LP

**Files:** Create `src/event/ilp.py` (`solve_ilp(prob, time_limit_s=None, probing=False, relax=False)`).

- [ ] Tests: DP = ILP on QUICK_THEMES × K × λ and G1+G2+G3; LP ≥ ILP; LP integral without G.

### Task 5: Exact sampler

**Files:** Create `src/event/sampling.py` (`ExactSampler(prob, tau)`, `.sample(n, seed)`, `.log_prob`, `.log_Z`, `sample_exact`).

- [ ] Tests: chi-square vs brute force (toy), log Z vs brute force and vs grid (bridge), small τ → DP optimum, every sample valid.

### Task 6: Baselines

**Files:** Create `src/event/baselines.py` (`reachability(prob)`, `greedy(prob, R=None)`, `sample(prob, kind, n, seed, R=None)`).

- [ ] Tests: valid, greedy ≤ DP, samples ≤ DP, reproducible.

### Task 7: Backend and experiments

**Files:** Create `src/backend.py`, `experiments/e8_compare.py`; Modify `experiments/e0..e7`, `verify_dp_ilp.py` to use `B.<name>`, `--model`, `B.results_dir()`, `B.figures_dir()`; README.

- [ ] Tests: `tests/test_experiments.py` event variants of the quick experiment checks; worker processes see the event model.

### Task 8: Run and review

- [ ] `python -m pytest` (all green), event runs of E0, E1, E4, E5, E6, E7, verify, then E2 and E3 alone; `e8_compare`; final review; one commit.
