/* Listening page: theme vs. variation, piano roll and a small Web Audio synth.
   Data: window.LISTEN_DATA from data.js (experiments/build_listening.py). */
(function () {
  "use strict";

  const D = window.LISTEN_DATA;
  if (!D) {
    document.querySelector("main").hidden = true;
    document.getElementById("missing").hidden = false;
    return;
  }
  const Q = D.ticksPerMeasure;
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
  const variation = () => theme().v[key()];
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

  // ---------------------------------------------------------------- piano roll
  const svg = $("rollSvg");
  const NS = "http://www.w3.org/2000/svg";
  let geom = null;
  function el(name, attrs, parent) {
    const e = document.createElementNS(NS, name);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    parent.appendChild(e);
    return e;
  }

  function drawRoll() {
    const t = theme(), v = variation();
    const T = t.measures * Q;
    const th = triples(t.theme), vn = v ? triples(v.n) : [];
    const ps = th.concat(vn).map((n) => n.p);
    const lo = Math.min(...ps) - 1, hi = Math.max(...ps) + 1;
    const left = 34, top = 16, rowH = 13;
    const width = Math.max($("rollWrap").clientWidth, 640);
    const tickW = (width - left - 8) / T;
    const height = top + (hi - lo + 1) * rowH + 4;
    svg.setAttribute("width", width);
    svg.setAttribute("height", height);
    svg.innerHTML = "";
    const y = (p) => top + (hi - p) * rowH;
    const x = (tick) => left + tick * tickW;
    geom = { x, T, top, height };

    for (let p = lo; p <= hi; p++) {
      if (p % 12 === 0) {
        el("rect", { class: "row-c", x: left, y: y(p), width: T * tickW, height: rowH }, svg);
        el("text", { class: "pl", x: 2, y: y(p) + rowH - 3 }, svg).textContent = noteName(p);
      }
    }
    for (let tick = 0; tick <= T; tick += Q / 4) {
      el("line", { class: tick % Q === 0 ? "bar" : "beat", x1: x(tick), x2: x(tick), y1: top, y2: height - 4 }, svg);
      if (tick % Q === 0 && tick < T) el("text", { class: "mnum", x: x(tick) + 3, y: 11 }, svg).textContent = tick / Q + 1;
    }
    const draw = (n, cls, inset) => {
      const r = el("rect", { class: cls, x: x(n.s) + 0.5, y: y(n.p) + inset, width: Math.max(n.d * tickW - 1.5, 2),
        height: rowH - 2 * inset, rx: 2 }, svg);
      el("title", {}, r).textContent = `${noteName(n.p)} · tick ${n.s}–${n.s + n.d - 1} (${n.d}/16)`;
      return r;
    };
    geom.themeRects = th.map((n) => [n, draw(n, "th", 0)]);
    geom.varRects = vn.map((n) => [n, draw(n, n.s % (Q / 2) === 0 ? "vn skel" : "vn", 2)]);
    geom.head = el("line", { class: "head", x1: x(0), x2: x(0), y1: top, y2: height - 4, visibility: "hidden" }, svg);
  }

  function setPlayhead(tick, layer) {
    if (!geom) return;
    if (tick == null) {
      geom.head.setAttribute("visibility", "hidden");
      [...geom.themeRects, ...geom.varRects].forEach(([, r]) => r.classList.remove("on"));
      return;
    }
    geom.head.setAttribute("visibility", "visible");
    geom.head.setAttribute("x1", geom.x(tick));
    geom.head.setAttribute("x2", geom.x(tick));
    const rects = layer === "theme" ? geom.themeRects : geom.varRects;
    const other = layer === "theme" ? geom.varRects : geom.themeRects;
    rects.forEach(([n, r]) => r.classList.toggle("on", tick >= n.s && tick < n.s + n.d));
    other.forEach(([, r]) => r.classList.remove("on"));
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
    const t = theme(), v = variation();
    const show = (id, val, digits) => { $(id).textContent = val == null || Number.isNaN(val) ? "–" : val.toFixed(digits); };
    show("mJ", v && v.m.J, 1);
    show("mMus", v && v.m.musicality, 2);
    show("mMel", v && v.m.melody, 2);
    show("mMatch", v && v.m.match, 2);
    show("mDen", v && v.m.density, 2);
    show("mDu", v && v.m.du, 0);
    show("mRh", v && v.m.rh, 2);
    show("mLp", v && v.m.lp, 2);
    show("mRs", v && v.m.rs, 2);
    const tv = t.tv || {};
    $("tDu").textContent = tv.du != null ? tv.du.toFixed(0) : "–";
    $("tRh").textContent = tv.rh != null ? tv.rh.toFixed(2) : "–";
    $("tLp").textContent = tv.lp != null ? tv.lp.toFixed(2) : "–";
    $("tRs").textContent = tv.rs != null ? tv.rs.toFixed(2) : "–";
    const tn = triples(t.theme);
    $("mDenTheme").textContent = (tn.length / t.measures).toFixed(2);
    $("mMusTheme").textContent = themeMusicality(t);
    stop();
    drawRoll();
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

  const varPart = () => {
    const v = variation();
    const tauPart = state.method === "exact" ? `, τ=${fmt(tauValue())}` : "";
    return v ? { notes: v.n, layer: "var",
      label: `Variation (${shortName[state.method]}, K=${state.K}, λ=${fmt(lamValue())}${tauPart})` } : null;
  };
  const themePart = () => ({ notes: theme().theme, layer: "theme", label: "Theme" });
  $("playTheme").addEventListener("click", () => play([themePart()]));
  $("playVar").addEventListener("click", () => { const p = varPart(); if (p) play([p]); });
  $("playBoth").addEventListener("click", () => { const p = varPart(); if (p) play([{ ...themePart(), gap: Q / 2 }, p]); });
  $("stop").addEventListener("click", stop);

  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "SELECT" || e.target.tagName === "INPUT" && e.target.type !== "range") return;
    if (e.code === "Space") {
      e.preventDefault();
      if (playing) stop(); else { const p = varPart(); if (p) play([p]); }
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
  window.addEventListener("resize", () => { if (!playing) drawRoll(); });

  update();
})();
