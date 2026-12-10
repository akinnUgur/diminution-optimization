"""Evaluation metrics and independent checkers.

The constraint checker and the score checker are written from the spec,
without the compiled arrays of ``model.Problem``, so they catch bugs there.
A melody here is a decoded list of (pitch, kind) with kind in ON/HOLD/REST.
"""

from __future__ import annotations

from .config import scale_of
from .data import Theme
from .tables import Tables

Decoded = list[tuple[int, str]]


# ---------------------------------------------------------------------------
# Melody similarity (Luo et al. 2026, "How Close to the Theme?")
# ---------------------------------------------------------------------------


def interval_patterns(pitches: list[int]) -> set[tuple[int, int, int]]:
    """Distinct patterns of 3 consecutive signed intervals (in semitones)."""
    iv = [b - a for a, b in zip(pitches, pitches[1:])]
    return {tuple(iv[i:i + 3]) for i in range(len(iv) - 2)}


def melody_similarity(a: list[int], b: list[int]) -> float:
    """Jaccard similarity of the interval-pattern sets; 0 if either set is empty."""
    A, B = interval_patterns(a), interval_patterns(b)
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


# ---------------------------------------------------------------------------
# Melody helpers
# ---------------------------------------------------------------------------


def onset_pitches(mel: Decoded) -> list[int]:
    return [p for p, k in mel if k == "ON"]


def sounding(mel: Decoded) -> list[int | None]:
    return [p if k != "REST" else None for p, k in mel]


def theme_sounding(theme: Theme, T: int) -> list[int | None]:
    out: list[int | None] = [None] * T
    for n in theme.notes:
        for t in range(n.start, n.start + n.dur):
            if 0 <= t < T:
                out[t] = n.pitch
    return out


def _strong(t: int, Q: int) -> bool:
    return t % Q == 0 or t % Q == Q // 2


def skeleton_pitches(mel: Decoded, Q: int = 16) -> list[int]:
    """Pitches sounding on strong beats (rests skipped)."""
    s = sounding(mel)
    return [p for t, p in enumerate(s) if _strong(t, Q) and p is not None]


def musicality(mel: Decoded, tables: Tables, mode: str) -> float:
    """Mean log-probability per pitch transition (between consecutive notes)."""
    ps = onset_pitches(mel)
    if len(ps) < 2:
        return float("nan")
    return sum(tables.log_p(mode, a, b) for a, b in zip(ps, ps[1:])) / (len(ps) - 1)


def theme_onsets(theme: Theme, T: int) -> dict[int, int]:
    """Tick -> pitch of the theme note starting there."""
    return {n.start: n.pitch for n in theme.notes if 0 <= n.start < T}


def match_ticks(theme: Theme, T: int, Q: int = 16, match: str = "onset") -> dict[int, int]:
    """The ticks E counts (-> the theme pitch to sound there).

    "onset"    (current, v2): weak-beat ticks where the theme starts a note
    "sounding" (v1, ablation): every weak-beat tick where the theme sounds
    """
    if match == "onset":
        src = theme_onsets(theme, T)
    elif match == "sounding":
        src = {t: p for t, p in enumerate(theme_sounding(theme, T)) if p is not None}
    else:
        raise ValueError(f"unknown match definition {match!r}")
    return {t: p for t, p in src.items() if not _strong(t, Q)}


def match_rate(mel: Decoded, theme: Theme, Q: int = 16, match: str = "onset") -> float:
    """E divided by its maximum: share of the counted ticks on which the variation sounds the theme's pitch."""
    idx = match_ticks(theme, len(mel), Q, match)
    if not idx:
        return float("nan")
    var = sounding(mel)
    return sum(var[t] == p for t, p in idx.items()) / len(idx)


def density(mel: Decoded, Q: int = 16) -> float:
    """Mean number of onsets per measure."""
    return sum(k == "ON" for _, k in mel) / (len(mel) / Q)


# ---------------------------------------------------------------------------
# Variety: does the melody vary its rhythm and intervals like real melodies?
# ---------------------------------------------------------------------------

VARIETY = ("n_durations", "rhythm_patterns", "big_leap_share", "mean_interval", "repeat_share")


def theme_melody(theme: Theme, T: int | None = None) -> Decoded:
    """The theme as a decoded melody (ON at note starts, HOLD for the rest of the note, REST in silence),
    so every metric of a variation also applies to the theme."""
    T = theme.n_measures * 16 if T is None else T
    notes = sorted(theme.notes, key=lambda n: n.start)
    mem = notes[0].pitch if notes else 0
    mel: Decoded = [(mem, "REST")] * T
    for n in notes:
        for t in range(n.start, min(n.start + n.dur, T)):
            mel[t] = (n.pitch, "ON" if t == n.start else "HOLD")
    for t in range(1, T):                       # a rest keeps the last pitch as memory
        if mel[t][1] == "REST":
            mel[t] = (mel[t - 1][0], "REST")
    return mel


def note_durations(mel: Decoded) -> list[int]:
    """Length in ticks of every sounding note (its ON tick plus the HOLD ticks after it)."""
    out: list[int] = []
    for _, k in mel:
        if k == "ON":
            out.append(1)
        elif k == "HOLD" and out:
            out[-1] += 1
    return out


def variety(mel: Decoded, Q: int = 16, big_leap: int = 4) -> dict[str, float]:
    """Variety of rhythm and intervals.

    n_durations      number of distinct note durations
    rhythm_patterns  distinct onset patterns (onset positions within the measure) / number of measures:
                     1/n_measures = the same rhythm in every measure, 1 = a new rhythm in every measure
    big_leap_share   share of intervals between consecutive notes with |interval| > big_leap semitones
    mean_interval    mean |interval| between consecutive notes, semitones
    repeat_share     share of intervals that repeat the previous pitch (interval 0)
    """
    n_measures = max(1, len(mel) // Q)
    patterns = {tuple(t % Q for t in range(b * Q, (b + 1) * Q) if mel[t][1] == "ON") for b in range(n_measures)}
    ps = onset_pitches(mel)
    iv = [abs(b - a) for a, b in zip(ps, ps[1:])]
    nan = float("nan")
    return {"n_durations": len(set(note_durations(mel))),
            "rhythm_patterns": len(patterns) / n_measures,
            "big_leap_share": sum(i > big_leap for i in iv) / len(iv) if iv else nan,
            "mean_interval": sum(iv) / len(iv) if iv else nan,
            "repeat_share": sum(i == 0 for i in iv) / len(iv) if iv else nan}


# ---------------------------------------------------------------------------
# Independent constraint checker (L1-L6, G1-G3)
# ---------------------------------------------------------------------------


def allowed_pitches(theme: Theme, pad: int) -> set[int]:
    scale = scale_of(theme.mode)
    tp = [n.pitch for n in theme.notes]
    lo, hi = min(tp), max(tp)
    below = sorted((p for p in range(lo - 1, lo - 1 - 12 * (pad + 1), -1) if p % 12 in scale), reverse=True)
    above = sorted(p for p in range(hi + 1, hi + 1 + 12 * (pad + 1)) if p % 12 in scale)
    low = below[pad - 1] if pad > 0 else lo
    high = above[pad - 1] if pad > 0 else hi
    return {p for p in range(low, high + 1) if p % 12 in scale} | set(tp)


def check_constraints(mel: Decoded, theme: Theme, cfg, Q: int = 16, P: set[int] | None = None) -> list[str]:
    """Return a list of violated constraints (empty = valid). ``cfg`` is a model.Config or an
    event.model.EventConfig (then G3 counts rest events, and every event lasts at most d_max)."""
    errors: list[str] = []
    event_model = getattr(cfg, "model", "grid") == "event"
    T = theme.n_measures * Q
    if len(mel) != T:                                                       # L1
        return [f"L1: length {len(mel)} != {T}"]
    if any(k not in ("ON", "HOLD", "REST") for _, k in mel):
        return ["L1: unknown state kind"]
    th = theme_sounding(theme, T)
    allowed = P if P is not None else allowed_pitches(theme, cfg.pad)
    skel_ticks = [t for t in range(T) if _strong(t, Q) and th[t] is not None]
    skel = [th[t] for t in skel_ticks]
    max_leap = max([cfg.min_max_leap] + [abs(a - b) for a, b in zip(skel, skel[1:])])

    if mel[0][1] != "ON":
        errors.append("start: first tick must be ON")
    for t in skel_ticks:                                                    # L2
        if mel[t] != (th[t], "ON"):
            errors.append(f"L2: t={t} expected ({th[t]}, ON), got {mel[t]}")
    for t, (p, _) in enumerate(mel):                                        # L3, L4
        if p not in allowed:
            errors.append(f"L3/L4: t={t} pitch {p} not allowed")
    for t in range(1, T):
        (p0, k0), (p, k) = mel[t - 1], mel[t]
        if k == "ON" and abs(p - p0) > max_leap:                            # L5
            errors.append(f"L5: t={t} leap {abs(p - p0)} > {max_leap}")
        if k == "HOLD" and not (p == p0 and k0 in ("ON", "HOLD")):          # L6
            errors.append(f"L6: t={t} HOLD {p} after {(p0, k0)}")
        if k == "REST" and p != p0:
            errors.append(f"L6: t={t} REST mem {p} after {(p0, k0)}")

    for b in range(theme.n_measures):
        ticks = range(b * Q, (b + 1) * Q)
        n_on = sum(mel[t][1] == "ON" for t in ticks)
        if cfg.G1 and n_on != cfg.K:
            errors.append(f"G1: measure {b} has {n_on} onsets != {cfg.K}")
        if cfg.G2:
            leaps = sum(1 for t in ticks if t > 0 and mel[t][1] == "ON"
                        and abs(mel[t][0] - mel[t - 1][0]) > cfg.big_leap)
            if leaps > cfg.max_big_leaps:
                errors.append(f"G2: measure {b} has {leaps} big leaps")
        if cfg.G3:
            if event_model:     # rest events starting in the measure
                rests = sum(mel[t][1] == "REST" and (t == 0 or mel[t - 1][1] != "REST") for t in ticks)
            else:               # rest ticks
                rests = sum(mel[t][1] == "REST" for t in ticks)
            if rests > cfg.max_rests:
                errors.append(f"G3: measure {b} has {rests} rests")
    if event_model:             # event length: every note (ON + HOLDs) and every rest run <= d_max
        run, kind = 0, None
        for t, (_, k) in enumerate(mel + [(0, "ON")]):
            if k == "HOLD" or (k == "REST" and kind == "REST"):
                run += 1
                continue
            if kind is not None and run > cfg.d_max:
                errors.append(f"d_max: {kind} event ending at t={t} lasts {run} > {cfg.d_max}")
            run, kind = 1, k
    return errors


# ---------------------------------------------------------------------------
# Independent score checker
# ---------------------------------------------------------------------------


def rest_regions(mel: Decoded, Q: int = 16) -> dict[str, float]:
    """Share of REST ticks overall and per region (E8): beat 3 (positions Q/2 .. 3Q/4 - 1),
    phrase end (measures with index 3 mod 4) and the other ticks; rest_mean_len = mean length of a
    run of consecutive REST ticks. nan for an empty region / a melody without rests."""
    def share(ticks):
        return sum(mel[t][1] == "REST" for t in ticks) / len(ticks) if ticks else float("nan")

    T = len(mel)
    beat3 = [t for t in range(T) if Q // 2 <= t % Q < 3 * Q // 4]
    end = [t for t in range(T) if (t // Q) % 4 == 3]
    other = [t for t in range(T) if t not in set(beat3) | set(end)]
    runs, n = [], 0
    for _, k in mel:
        if k == "REST":
            n += 1
        elif n:
            runs.append(n)
            n = 0
    runs += [n] if n else []
    return {"rest_share": share(range(T)), "rest_beat3": share(beat3),
            "rest_phrase_end": share(end), "rest_other": share(other),
            "rest_mean_len": sum(runs) / len(runs) if runs else float("nan")}


def objective(mel: Decoded, theme: Theme, tables: Tables, cfg, Q: int = 16) -> dict[str, float]:
    """Recompute J = M + w_R R + lam E from the definitions. Returns all parts."""
    T = len(mel)
    on = match_ticks(theme, T, Q, getattr(cfg, "match", "onset"))
    M = sum(tables.log_p(theme.mode, mel[t - 1][0], mel[t][0]) for t in range(1, T) if mel[t][1] == "ON")
    E = sum(1 for t, (p, k) in enumerate(mel) if t in on and k != "REST" and p == on[t])
    if getattr(cfg, "model", "grid") == "event" and cfg.rhythm == "event":
        R = event_rhythm(mel, theme, tables, Q)
        return {"M": M, "R": R, "E": E, "J": M + cfg.w_R * R + cfg.lam * E}
    R = sum(tables.log_r(t % Q) if k == "ON" else tables.log_not_r(t % Q) for t, (_, k) in enumerate(mel))
    rest = getattr(cfg, "rest", "none")
    if rest != "none":
        kinds = {"ON": 0, "HOLD": 1, "REST": 2}
        R += sum(tables.rest_term(kinds[k], t % Q, t // Q, rest) for t, (_, k) in enumerate(mel))
    return {"M": M, "R": R, "E": E, "J": M + cfg.w_R * R + cfg.lam * E}


def event_rhythm(mel: Decoded, theme: Theme, tables, Q: int = 16) -> float:
    """The event model's R from its definition: for every event, log P(kind | previous kind, row, pos)
    + log P(duration | kind, pos). After a note P(rest) = rho(row, pos); after a rest a note is
    certain; the first event has no kind term. ``tables`` is an event.tables.EventTables."""
    first_full = 0   # test themes start at a full measure (pick-up cut off in src/data.py)
    starts = [t for t, (_, k) in enumerate(mel) if k == "ON" or (k == "REST" and (t == 0 or mel[t - 1][1] != "REST"))]
    R, prev = 0.0, None
    for i, t in enumerate(starts):
        kind = mel[t][1]
        dur = (starts[i + 1] if i + 1 < len(starts) else len(mel)) - t
        pos, row = t % Q, (t // Q - first_full) % 4
        if prev == "ON":
            R += tables.log_rho(row, pos) if kind == "REST" else tables.log_not_rho(row, pos)
        R += tables.log_dur(kind, pos, dur)
        prev = kind
    return R
