# Paper event-model section Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the event model to the paper as an extension section, without touching E1-E6.

**Architecture:** One new LaTeX file `paper/sections/event.tex` inserted between results and conclusion; one new
single-column figure from E8 data; a few sentence-level edits elsewhere.

**Tech Stack:** LaTeX (IEEEtran, MiKTeX pdflatex + bibtex), Python/matplotlib for the figure.

**Spec:** docs/superpowers/specs/2026-12-09-paper-event-section-design.md

## Global Constraints
- At most 10 pages (now 8). English. Every number in the text comes from results/event/ or results/.
- Do not change formulation.tex, method.tex, or any E1-E6 number or figure.
- Branch event-model, no push.

## Review Focus
- Page count after compiling (figure placement can push a float to page 11).
- Numbers in the new table match results/event/e8_summary.csv exactly (rounding only).
- The K = 8 caveat (identical optimum; rests nearly vanish) is stated, not hidden.
- Cross-references (\ref) resolve: no "??" in the PDF.
- The bridge statement says exactly what the tests check (same optimum and log Z when d_max >= T).

---

### Task 1: Paper figure from E8
**Files:** Modify `experiments/e8_compare.py` (add `paper_figure(hists, path)`, called from `main()`); output
`figures/event/e8_rhythm.png`, copied to `paper/figures/e8_rhythm.png`.
- [ ] Two panels, single column (~3.5 in wide): (a) note durations, (b) rest lengths; series Themes / Grid / Event,
      no G1, tau = 1. Same colors as e8_compare.png.
- [ ] Rerun `python -m experiments.e8_compare`; Expected: `360/360 rows OK`, the table unchanged.
- [ ] `pytest tests/test_experiments_event.py -k e8` passes.

### Task 2: New section paper/sections/event.tex
- [ ] Subsections: diagnosis; the event model (definition, score, graph, G1 across bar lines, G3 = rest events);
      solving it (same DP / ILP / sampler; bridge statement); results (table + figure + exactness, speed, LP).
- [ ] Table rows: Themes; K = 8 grid/event tau = 1; no G1 grid/event DP and tau = 1. Columns: rest share, rest
      length, rest at phrase end, TV durations, TV rest lengths.
- [ ] `\input{sections/event}` in main.tex after results.

### Task 3: Edits elsewhere
- [ ] abstract (+1-2 sentences), introduction contributions (+1 item), setup experiments table (+E8 row),
      results rest paragraph (shorten, forward reference), conclusion (summary + replace the rest limitation).

### Task 4: Compile and check
- [ ] `pdflatex main; bibtex main; pdflatex main; pdflatex main` in paper/; Expected: no undefined references,
      at most 10 pages.
- [ ] Read the new pages of the PDF; check every number against results.
- [ ] Commit (Turkish message, Co-Authored-By line), no push.
