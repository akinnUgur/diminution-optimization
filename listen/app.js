/* Listening page: theme vs. the variations of two models (grid, event), piano rolls and a small
   Web Audio synth. Data: window.LISTEN_DATA (data.js, grid model + themes) and
   window.LISTEN_DATA_EVENT (data_event.js, event model), both from experiments/build_listening.py. */
(function () {
  "use strict";

  const D = window.LISTEN_DATA;
  if (!D) {
    document.querySelector("main").hidden = true;
    document.getElementById("missing").hidden = false;
    return;
  }
  const Q = D.ticksPerMeasure;
  const DE = window.LISTEN_DATA_EVENT;
  const eventById = {};
  if (DE) DE.themes.forEach((t) => { eventById[t.id] = t; });
  const MODELS = ["grid", "event"];
  const MODEL_NAME = { grid: "Grid model", event: "Event model" };
  const $ = (id) => document.getElementById(id);
  const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
  const noteName = (p) => NAMES[p % 12] + (Math.floor(p / 12) - 1);

  // ---------------------------------------------------------------- state
  const taus = D.taus || [];
  const state = { theme: 0, method: "dp", K: 8, lam: D.lambdas.indexOf(0), tau: Math.max(0, taus.indexOf(1)),
    tempo: 88, acc: false };

  function triples(flat) {
    const out = [];
    for (let i = 0; i < flat.length; i += 3) out.push({ s: flat[i], d: flat[i + 1], p: flat[i + 2] });
    return out;
  }
  const theme = () => D.themes[state.theme];
  const lamValue = () => D.lambdas[state.lam];
  const tauValue = () => taus[state.tau];
  const key = () => `${state.method}|${state.method === "local" ? "-" : state.K}|${fmt(lamValue())}`
    + (state.method === "exact" ? `|${fmt(tauValue())}` : "");
  const variationOf = (model) => {
    const t = model === "grid" ? theme() : eventById[theme().id];
    return t ? t.v[key()] : undefined;
  };
  function fmt(x) { return String(Number(x)); }

  // ---------------------------------------------------------------- controls
  const sel = $("theme");
  D.themes.forEach((t, i) => {
    const o = document.createElement("option");
    o.value = i;
    const name = t.title ? `${t.title} (${t.id})` : t.id;
    o.textContent = `${name} · ${t.mode} · ${t.measures} measures`;
    sel.appendChild(o);
  });
  sel.addEventListener("change", () => { state.theme = +sel.value; update(); });

  function segmented(container, items, get, set) {
    container.innerHTML = "";
    items.forEach(([value, label]) => {
      const b = document.createElement("button");
      b.type = "button";
      b.setAttribute("role", "radio");
      b.textContent = label;
      b.dataset.value = value;
      b.addEventListener("click", () => { set(value); update(); });
      container.appendChild(b);
    });
    return () => container.querySelectorAll("button").forEach((b) =>
      b.setAttribute("aria-checked", String(b.dataset.value === String(get()))));
  }
  const shortName = { dp: "Counter DP", exact: "Exact sampling", greedy: "Greedy", localnorm: "Locally normalized",
    uniform: "Uniform random", local: "DP-local" };
  const tileInfo = {
    dp: ["optimal", "The single best melody under the model, with exactly K notes per measure.", "J*"],
    exact: ["one sample", "Drawn exactly from p ∝ exp(J/τ) over all feasible melodies.", "τ"],
    greedy: ["heuristic", "Takes the best-scoring next step at every tick.", "→"],
    localnorm: ["best of 100", "The usual way of sampling a Markov model under constraints; approximate.", "≈"],
    uniform: ["best of 100", "Random feasible melodies; a lower reference.", "?"],
    local: ["ablation", "Viterbi without the note count G1, so it barely ornaments.", "∅"],
  };
  const methodBox = $("method");
  Object.keys(D.methods).forEach((m) => {
    const [tag, desc, glyph] = tileInfo[m] || ["", D.methods[m], ""];
    const b = document.createElement("button");
    b.type = "button";
    b.className = `tile ${m}`;
    b.setAttribute("role", "radio");
    b.dataset.value = m;
    b.title = D.methods[m];
    b.innerHTML = `<span class="tag">${tag}</span><span class="tn">${shortName[m] || m}</span>`
      + `<span class="td">${desc}</span><span class="glyph" aria-hidden="true">${glyph}</span>`;
    b.addEventListener("click", () => { state.method = m; update(); });
    methodBox.appendChild(b);
  });
  const refreshMethod = () => methodBox.querySelectorAll(".tile").forEach((b) =>
    b.setAttribute("aria-checked", String(b.dataset.value === state.method)));
  const fill = (r) => r.style.setProperty("--p", `${(100 * (r.value - r.min)) / ((r.max - r.min) || 1)}%`);
  const refreshK = segmented($("k"), D.ks.map((k) => [String(k), String(k)]),
    () => String(state.K), (v) => { state.K = +v; });

  const lam = $("lam");
  lam.max = D.lambdas.length - 1;
  lam.value = state.lam;
  lam.addEventListener("input", () => { state.lam = +lam.value; update(); });
  $("lamTicks").innerHTML = D.lambdas.map((l) => `<span>${fmt(l)}</span>`).join("");

  const tau = $("tau");
  tau.max = Math.max(0, taus.length - 1);
  tau.value = state.tau;
  tau.addEventListener("input", () => { state.tau = +tau.value; update(); });
  $("tauTicks").innerHTML = taus.map((t) => `<span>${fmt(t)}</span>`).join("");
  if (!taus.length) $("tauField").hidden = true;

  const tempo = $("tempo");
  tempo.value = state.tempo;
  tempo.addEventListener("input", () => { state.tempo = +tempo.value; fill(tempo); $("tempoOut").textContent = `${state.tempo} BPM`; });
  $("tempoOut").textContent = `${state.tempo} BPM`;
  fill(tempo);
  $("acc").addEventListener("change", (e) => { state.acc = e.target.checked; });

  // ---------------------------------------------------------------- piano rolls
  const NS = "http://www.w3.org/2000/svg";
  const rolls = { grid: { svg: $("rollGrid"), wrap: $("wrapGrid") }, event: { svg: $("rollEvent"), wrap: $("wrapEvent") } };
  function el(name, attrs, parent) {
    const e = document.createElementNS(NS, name);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    parent.appendChild(e);
    return e;
  }

  function drawRolls() {
    const t = theme();
    const T = t.measures * Q;
    const th = triples(t.theme);
    const vars = {};
    MODELS.forEach((m) => { const v = variationOf(m); vars[m] = v ? triples(v.n) : []; });
    // one pitch range for both rolls, so the two variations line up note for note
    const ps = th.concat(vars.grid, vars.event).map((n) => n.p);
    const lo = Math.min(...ps) - 1, hi = Math.max(...ps) + 1;
    const left = 34, top = 16, rowH = 11;
    const width = Math.max(rolls.grid.wrap.clientWidth, 640);
    const tickW = (width - left - 8) / T;
    const height = top + (hi - lo + 1) * rowH + 4;
    const y = (p) => top + (hi - p) * rowH;
    const x = (tick) => left + tick * tickW;
    MODELS.forEach((m) => {
      const r = rolls[m], svg = r.svg;
      svg.setAttribute("width", width);
      svg.setAttribute("height", height);
      svg.innerHTML = "";
      for (let p = lo; p <= hi; p++) {
        if (p % 12 === 0) {
          el("rect", { class: "row-c", x: left, y: y(p), width: T * tickW, height: rowH }, svg);
          el("text", { class: "pl", x: 2, y: y(p) + rowH - 2 }, svg).textContent = noteName(p);
        }
      }
      for (let tick = 0; tick <= T; tick += Q / 4) {
        el("line", { class: tick % Q === 0 ? "bar" : "beat", x1: x(tick), x2: x(tick), y1: top, y2: height - 4 }, svg);
        if (tick % Q === 0 && tick < T) el("text", { class: "mnum", x: x(tick) + 3, y: 11 }, svg).textContent = tick / Q + 1;
      }
      const draw = (n, cls, inset) => {
        const rect = el("rect", { class: cls, x: x(n.s) + 0.5, y: y(n.p) + inset, width: Math.max(n.d * tickW - 1.5, 2),
          height: rowH - 2 * inset, rx: 2 }, svg);
        el("title", {}, rect).textContent = `${noteName(n.p)} · tick ${n.s}–${n.s + n.d - 1} (${n.d}/16)`;
        return rect;
      };
      const vcls = m === "event" ? "vn ev" : "vn";
      r.x = x;
      r.themeRects = th.map((n) => [n, draw(n, "th", 0)]);
      r.varRects = vars[m].map((n) => [n, draw(n, n.s % (Q / 2) === 0 ? vcls + " skel" : vcls, 2)]);
      r.head = el("line", { class: "head", x1: x(0), x2: x(0), y1: top, y2: height - 4, visibility: "hidden" }, svg);
    });
    $("missingEvent").hidden = !!DE;
  }

  // layer: "theme" lights the theme in both rolls; "grid" / "event" the variation in its own roll
  function setPlayhead(tick, layer) {
    MODELS.forEach((m) => {
      const r = rolls[m];
      if (!r.head) return;
      const active = tick != null && (layer === "theme" || layer === m);
      r.head.setAttribute("visibility", active ? "visible" : "hidden");
      if (active) { r.head.setAttribute("x1", r.x(tick)); r.head.setAttribute("x2", r.x(tick)); }
      r.themeRects.forEach(([n, e]) => e.classList.toggle("on", active && layer === "theme" && tick >= n.s && tick < n.s + n.d));
      r.varRects.forEach(([n, e]) => e.classList.toggle("on", active && layer === m && tick >= n.s && tick < n.s + n.d));
    });
  }

  // ---------------------------------------------------------------- metrics
  function update() {
    if (state.method === "local") state.K = 8;
    refreshMethod();
    refreshK();
    $("k").querySelectorAll("button").forEach((b) => { b.disabled = state.method === "local"; });
    $("lamOut").textContent = fmt(lamValue());
    lam.value = state.lam;
    fill(lam);
    const exact = state.method === "exact";
    tau.disabled = !exact;
    $("tauField").setAttribute("aria-disabled", String(!exact));
    $("tauOut").textContent = exact ? fmt(tauValue()) : "";
    tau.value = state.tau;
    fill(tau);
    renderTable();
    stop();
    drawRolls();
  }

  // [label, key in v.m, key in theme.tv (or a function of the theme), digits, explanation]
  const ROWS = [
    ["Objective J", "J", null, 1, "M + R + λ·E of the model itself; higher is better"],
    ["Musicality", "musicality", (t) => t.musicality, 2, "mean log-probability per pitch transition"],
    ["Melody similarity", "melody", () => 1, 2, "Jaccard similarity of 3-interval patterns with the theme"],
    ["Match rate", "match", null, 2, "theme notes on weak beats that are kept"],
    ["Note density", "density", (t) => triples(t.theme).length / t.measures, 2, "notes per measure"],
    ["Note values", "du", "du", 0, "distinct note durations"],
    ["Rhythms / measure", "rh", "rh", 2, "distinct measure rhythms per measure"],
    ["Leaps", "lp", "lp", 2, "share of intervals > 4 semitones"],
    ["Rests", "rs", "rs", 2, "share of sixteenths that are rests"],
    ["Rest length", "rl", "rl", 1, "mean length of a rest, in sixteenths (4 = a quarter rest)"],
  ];
  function renderTable() {
    const t = theme();
    const v = { grid: variationOf("grid"), event: variationOf("event") };
    const f = (x, d) => (x == null || Number.isNaN(x) ? "–" : Number(x).toFixed(d));
    $("cmpBody").innerHTML = ROWS.map(([label, k, tk, d, note]) => {
      const ref = tk == null ? null : typeof tk === "function" ? tk(t) : (t.tv || {})[tk];
      const g = v.grid ? v.grid.m[k] : null, e = v.event ? v.event.m[k] : null;
      const closer = (a, b) => ref != null && k !== "J" && a != null && b != null
        && Math.abs(a - ref) + 1e-9 < Math.abs(b - ref) ? " closer" : "";
      return `<tr><td>${label}</td><td class="v${closer(g, e)}">${f(g, d)}</td><td class="v${closer(e, g)}">${f(e, d)}</td>`
        + `<td class="t">${f(ref, d)}</td><td>${note}</td></tr>`;
    }).join("");
  }
  function themeMusicality(t) { return t.musicality != null ? t.musicality.toFixed(2) : "–"; }

  // ---------------------------------------------------------------- audio
  let ctx = null, playing = null;
  const freq = (p) => 440 * Math.pow(2, (p - 69) / 12);

  function voice(bus, t0, dur, p, vel) {
    const g = ctx.createGain();
    g.gain.setValueAtTime(0, t0);
    g.gain.linearRampToValueAtTime(vel, t0 + 0.008);
    g.gain.exponentialRampToValueAtTime(vel * 0.35, t0 + Math.min(0.35, dur * 0.9 + 0.02));
    const end = t0 + dur;
    g.gain.setValueAtTime(vel * 0.35, end);
    g.gain.exponentialRampToValueAtTime(0.0001, end + 0.12);
    g.connect(bus);
    const oscs = [["triangle", 1, 1], ["sine", 2, 0.25]].map(([type, mult, amp]) => {
      const o = ctx.createOscillator();
      o.type = type;
      o.frequency.value = freq(p) * mult;
      const a = ctx.createGain();
      a.gain.value = amp;
      o.connect(a).connect(g);
      o.start(t0);
      o.stop(end + 0.15);
      return o;
    });
    return oscs;
  }

  function play(parts) {
    stop();
    ctx = ctx || new (window.AudioContext || window.webkitAudioContext)();
    if (ctx.state === "suspended") ctx.resume();
    const bus = ctx.createGain();
    bus.gain.value = 0.22;
    const lp = ctx.createBiquadFilter();
    lp.type = "lowpass";
    lp.frequency.value = 3200;
    bus.connect(lp).connect(ctx.destination);
    const tickDur = 60 / state.tempo / 4;
    const start = ctx.currentTime + 0.08;
    const oscs = [];
    const segments = [];
    let offset = 0;
    for (const part of parts) {
      const T = theme().measures * Q;
      for (const n of triples(part.notes)) oscs.push(...voice(bus, start + (offset + n.s) * tickDur, n.d * tickDur, n.p, 0.9));
      if (state.acc) {
        for (const n of triples(theme().acc)) oscs.push(...voice(bus, start + (offset + n.s) * tickDur, n.d * tickDur, n.p, 0.45));
      }
      segments.push({ from: offset, to: offset + T, layer: part.layer, label: part.label });
      offset += T + (part.gap || 0);
    }
    playing = { bus, oscs, start, tickDur, segments, total: offset };
    requestAnimationFrame(tick);
  }

  function tick() {
    if (!playing) return;
    const pos = (ctx.currentTime - playing.start) / playing.tickDur;
    if (pos >= playing.total) { stop(); return; }
    const seg = playing.segments.find((s) => pos >= s.from && pos < s.to);
    if (seg) {
      setPlayhead(pos - seg.from, seg.layer);
      $("nowPlaying").textContent = "▶ " + seg.label;
    } else {
      setPlayhead(null);
    }
    requestAnimationFrame(tick);
  }

  function stop() {
    if (playing) {
      const now = ctx.currentTime;
      playing.bus.gain.cancelScheduledValues(now);
      playing.bus.gain.setTargetAtTime(0, now, 0.02);
      playing.oscs.forEach((o) => { try { o.stop(now + 0.1); } catch (e) { /* already stopped */ } });
      playing = null;
    }
    setPlayhead(null);
    $("nowPlaying").textContent = "";
  }

  const varPart = (model) => {
    const v = variationOf(model);
    const tauPart = state.method === "exact" ? `, τ=${fmt(tauValue())}` : "";
    return v ? { notes: v.n, layer: model, gap: Q / 2,
      label: `${MODEL_NAME[model]} (${shortName[state.method]}, K=${state.K}, λ=${fmt(lamValue())}${tauPart})` } : null;
  };
  const themePart = () => ({ notes: theme().theme, layer: "theme", label: "Theme", gap: Q / 2 });
  const playParts = (parts) => { const ps = parts.filter(Boolean); if (ps.length) play(ps); };
  $("playTheme").addEventListener("click", () => playParts([themePart()]));
  ["playGrid", "playGrid2"].forEach((id) => $(id).addEventListener("click", () => playParts([varPart("grid")])));
  ["playEvent", "playEvent2"].forEach((id) => $(id).addEventListener("click", () => playParts([varPart("event")])));
  $("playAll").addEventListener("click", () => playParts([themePart(), varPart("grid"), varPart("event")]));
  $("stop").addEventListener("click", stop);

  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "SELECT" || e.target.tagName === "INPUT" && e.target.type !== "range") return;
    if (e.code === "Space") {
      e.preventDefault();
      if (playing) stop(); else playParts([varPart("grid"), varPart("event")]);
    } else if (e.key === "ArrowUp" && state.method === "exact" && e.target !== tau) {
      e.preventDefault(); state.tau = Math.min(taus.length - 1, state.tau + 1); update();
    } else if (e.key === "ArrowDown" && state.method === "exact" && e.target !== tau) {
      e.preventDefault(); state.tau = Math.max(0, state.tau - 1); update();
    } else if (e.key === "ArrowRight" && e.target !== lam) {
      state.lam = Math.min(D.lambdas.length - 1, state.lam + 1); update();
    } else if (e.key === "ArrowLeft" && e.target !== lam) {
      state.lam = Math.max(0, state.lam - 1); update();
    }
  });
  window.addEventListener("resize", () => { if (!playing) drawRolls(); });

  update();
})();
