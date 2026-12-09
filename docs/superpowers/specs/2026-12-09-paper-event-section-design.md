# Paper update: event model as an extension (design)

## Intent
The event model fixes the rest weakness the paper already admits (samplers rest ~25-35% of ticks vs ~5% in the
themes, almost all one-tick rests). Add it to the paper so the paper is sturdier, without rewriting what works.
Deadline 2026-12-13; IEEEtran conference, limit 10 pages (now 8).

## Approaches
- **A (chosen by the user): grid stays the main model, event model is a new section.** Formulation, method, E1-E6
  and their numbers unchanged; ~1.5 pages added. Low risk, fits, story = "found the weakness, explained it, fixed it".
- B: event model as the main model, grid as special case. Cleaner end state but a full rewrite, every table redone,
  and the clean total-unimodularity result of the grid ILP weakens. Too much for the deadline.
- Both models in parallel in every section: doubles tables, does not fit 10 pages. Dropped.

## Goals
- New section "An event model for rests" between Results and Conclusion (~1.5 pages):
  1. Diagnosis: the grid model decides tick by tick with no memory, so rest lengths are geometric with the peak
     at one tick (sampled: 45k one-tick rests, themes peak at four ticks). Giving each tick a "rests so far"
     counter is a semi-Markov model in disguise.
  2. Model: event = (start, duration, kind, pitch), 1 <= d <= 16, no rest after rest, skeleton ticks are note
     starts and no event spans one. Same pitch bigram; rhythm = log rho(row, pos) for the kind (rest after a note,
     per phrase row and position) + log P(d | kind, pos). Graph with boundary and note-start nodes; G1 across bar
     lines (the measure left must hold K onsets); G3 counts rest events.
  3. Solving: the same counter DP, ILP (flow) and exact sampler on the event graph. Bridge: with the grid rhythm
     score the event model returns the grid optimum and log Z exactly (checked in tests).
  4. Results (E8, 40 themes, lambda = 0): compact table (theme / grid / event, K = 8 and no G1, DP and tau = 1:
     rest share, rest length, rest at phrase end, TV durations, TV rest lengths, Melody) and a single-column
     figure (note durations, rest lengths). Exactness: DP = ILP in all event cases (480 verify + E2 + E3);
     ILP/DP median 19.5 vs 12.4 (the DP's lead grows); LP integral in 239 of 240 (grid 238). Pitch metrics
     unchanged.
- Small updates: abstract (+1-2 sentences), introduction contributions (+1 item), setup experiments table (+E8),
  results rest paragraph shortened with a forward reference, conclusion: rest limitation replaced by the result.

## Non-goals
- No change to formulation, method, E1-E6, their numbers or figures.
- No listening test; no claim that the music is "better", only that rhythm statistics are closer to the corpus.

## Anti-goals (a failure even if it compiles)
- Over 10 pages.
- Hiding that under K = 8 the optimum is identical in both models and that rests nearly vanish with K = 8 in the
  event model (0.3% vs 5.5% in the themes).
- Numbers in the text that are not in results/event/.

## Constraints
- English; IEEEtran; figures copied to paper/figures/; work on branch event-model, no push.

## Left to the builder
- Wording, exact table layout, figure size, where the bridge statement sits (proposition or sentence).
