// reel-runtime.js - seekable timeline runtime for story-to-reel compositions.
// Every frame is a pure function of t. The renderer calls Reel.seek(t) and screenshots.
// In a normal browser (no ?render=1) it plays in real time for previewing.
(function () {
  const Q = new URLSearchParams(location.search);
  const TL = window.TIMELINE || { duration: 10, segments: [], width: 1080, height: 1920, fps: 30 };
  const scenes = [];      // {id, start, end, el, update, pre, post}
  const globals = [];     // update(t) every frame (captions, grain, overlays)
  const threes = [];

  // ---------- math / easing ----------
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, p) => a + (b - a) * p;
  const prog = (t, a, b) => clamp((t - a) / (b - a));            // 0..1 between a and b
  const ease = {
    linear: p => p,
    inQuad: p => p * p, outQuad: p => 1 - (1 - p) * (1 - p),
    inOutQuad: p => (p < .5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2),
    outCubic: p => 1 - Math.pow(1 - p, 3), inCubic: p => p * p * p,
    inOutCubic: p => (p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2),
    outExpo: p => (p === 1 ? 1 : 1 - Math.pow(2, -10 * p)),
    inExpo: p => (p === 0 ? 0 : Math.pow(2, 10 * p - 10)),
    outBack: p => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2); },
    outElastic: p => (p === 0 || p === 1 ? p : Math.pow(2, -10 * p) * Math.sin((p * 10 - .75) * (2 * Math.PI / 3)) + 1),
  };
  // seeded noise: same t -> same value
  const hash = n => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
  const noise1 = t => { const i = Math.floor(t), f = t - i, u = f * f * (3 - 2 * f); return lerp(hash(i), hash(i + 1), u) * 2 - 1; };

  // ---------- helpers ----------
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const css = (el, o) => { if (!el) return; for (const k in o) el.style[k] = o[k]; };

  // enter/hold/exit envelope: returns {in, out, v} where v = visible amount 0..1
  function env(t, start, end, inDur = .35, outDur = .25) {
    const i = prog(t, start, start + inDur), o = 1 - prog(t, end - outDur, end);
    return { in: i, out: o, v: Math.min(i, o) };
  }

  // Ken Burns: move = "in" | "out" | "left" | "right" | "up" | "down" | "punch"
  function kenBurns(el, p, move = "in", amt = 0.12) {
    let s = 1.05, x = 0, y = 0;
    const e = ease.inOutQuad(p);
    if (move === "in") s = lerp(1.04, 1.04 + amt, e);
    if (move === "out") s = lerp(1.04 + amt, 1.04, e);
    if (move === "left") { s = 1.12; x = lerp(4, -4, e); }
    if (move === "right") { s = 1.12; x = lerp(-4, 4, e); }
    if (move === "up") { s = 1.12; y = lerp(4, -4, e); }
    if (move === "down") { s = 1.12; y = lerp(-4, 4, e); }
    if (move === "punch") s = 1.04 + amt * 1.6 * ease.outExpo(clamp(p * 3)) - amt * 0.4 * e;
    css(el, { transform: `translate(${x}%, ${y}%) scale(${s})` });
  }

  // split text into word spans once; returns spans
  function splitWords(el) {
    if (!el) return [];
    if (el._words) return el._words;
    const words = el.textContent.trim().split(/\s+/);
    el.innerHTML = words.map(w => `<span class="w"><span class="wi">${w}</span></span>`).join(" ");
    el._words = $$(".wi", el);
    return el._words;
  }
  // stagger words up into place. style: "rise" | "pop" | "blur" | "type"
  function revealWords(el, t, start, { stagger = .06, dur = .35, style = "rise" } = {}) {
    splitWords(el).forEach((w, i) => {
      const p = prog(t, start + i * stagger, start + i * stagger + dur);
      if (style === "type") return css(w, { opacity: p > 0 ? 1 : 0 });
      if (style === "pop") return css(w, { opacity: clamp(p * 3), transform: `scale(${lerp(.4, 1, ease.outBack(p))})` });
      if (style === "blur") return css(w, { opacity: p, filter: `blur(${(1 - p) * 14}px)`, transform: `scale(${lerp(1.15, 1, ease.outCubic(p))})` });
      css(w, { opacity: clamp(p * 2), transform: `translateY(${(1 - ease.outCubic(p)) * 110}%)` });
    });
  }
  // count a number up: el.textContent formatted
  function countUp(el, t, start, dur, from, to, fmt = v => Math.round(v).toLocaleString()) {
    if (el) el.textContent = fmt(lerp(from, to, ease.outExpo(prog(t, start, start + dur))));
  }
  // shake offset in px for an impact at time `at`
  function shake(t, at, amp = 18, dur = .3) {
    const p = prog(t, at, at + dur); if (p <= 0 || p >= 1) return { x: 0, y: 0 };
    const k = amp * (1 - p); return { x: noise1(t * 60) * k, y: noise1(t * 60 + 9) * k };
  }

  // ---------- 2.5D parallax from one image (three.js) ----------
  // Fake depth: a subdivided plane displaced by a radial/vertical depth guess,
  // camera dollies + orbits slightly. Good for person/object photos.
  async function parallax(canvas, src, opts = {}) {
    const THREE = await loadThree();
    const r = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, alpha: true });
    r.setSize(canvas.width, canvas.height, false);
    const scene = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(40, canvas.width / canvas.height, .1, 100);
    const tex = await new THREE.TextureLoader().loadAsync(src);
    tex.colorSpace = THREE.SRGBColorSpace;
    const aspect = tex.image.width / tex.image.height;
    const h = 2 * Math.tan(THREE.MathUtils.degToRad(20)) * 3.2, w = h * aspect;
    const g = new THREE.PlaneGeometry(w * 1.15, h * 1.15, 120, 200);
    const pos = g.attributes.position, cx = opts.focusX ?? 0.5, cy = opts.focusY ?? 0.45;
    for (let i = 0; i < pos.count; i++) {
      const u = pos.getX(i) / (w * 1.15) + .5, v = pos.getY(i) / (h * 1.15) + .5;
      const d = Math.exp(-(((u - cx) ** 2) / .06 + ((v - cy) ** 2) / .12)); // subject bulges forward
      pos.setZ(i, d * (opts.depth ?? .35) - (1 - v) * .05);
    }
    g.computeVertexNormals();
    scene.add(new THREE.Mesh(g, new THREE.MeshBasicMaterial({ map: tex })));
    const o = { renderer: r, scene, camera: cam, THREE,
      render(p) {                       // p = 0..1 through the shot
        const e = ease.inOutQuad(p), amt = opts.amount ?? 1;
        cam.position.set(lerp(-.18, .18, e) * amt, lerp(.06, -.06, e) * amt, lerp(3.2, 2.75, e));
        cam.lookAt(0, 0, 0); r.render(scene, cam);
      } };
    threes.push(o); return o;
  }

  // generic three.js scene: setup(THREE, {renderer, scene, camera}) returns render(t, p)
  async function three(canvas, setup) {
    const THREE = await loadThree();
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true, alpha: true });
    renderer.setSize(canvas.width, canvas.height, false);
    renderer.setPixelRatio(1);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(45, canvas.width / canvas.height, .1, 200);
    const render = await setup(THREE, { renderer, scene, camera });
    const o = { renderer, scene, camera, THREE, render: (t, p) => { render(t, p); renderer.render(scene, camera); } };
    threes.push(o); return o;
  }
  let _three;
  function loadThree() { return _three || (_three = import("./assets/three.module.min.js")); }

  // ---------- captions (word-synced from timeline words) ----------
  // groups of up to `max` words, broken at punctuation/pauses; current word highlighted
  function captions(el, { max = 3, gap = .35, upper = true } = {}) {
    if (!el) return;
    const words = TL.segments.flatMap(s => s.words || []);
    const groups = []; let cur = [];
    words.forEach((w, i) => {
      cur.push(w);
      const next = words[i + 1];
      if (cur.length >= max || !next || next.s - w.e > gap || /[.,!?;:]$/.test(w.w)) { groups.push(cur); cur = []; }
    });
    globals.push(t => {
      const g = groups.find((g, i) => t >= g[0].s - .05 && t < (groups[i + 1] ? Math.min(groups[i + 1][0].s - .05, g[g.length - 1].e + .6) : g[g.length - 1].e + .6));
      if (!g) { el.innerHTML = ""; return; }
      const key = g[0].s;
      if (el._key !== key) {
        el._key = key;
        el.innerHTML = g.map(w => `<span class="cw">${(upper ? w.w.toUpperCase() : w.w).replace(/[.,;:]$/, "")}</span>`).join(" ");
      }
      const p = prog(t, g[0].s - .05, g[0].s + .1);
      css(el, { transform: `translateX(-50%) scale(${lerp(.9, 1, ease.outBack(p))})`, opacity: clamp(p * 2) });
      $$(".cw", el).forEach((s, i) => s.classList.toggle("on", t >= g[i].s - .03 && t < (g[i + 1] ? g[i + 1].s : g[i].e + .6)));
    });
  }

  // ---------- scenes ----------
  // Reel.scene(selectorOrEl, {seg: 1 | [from,to], start, end, pre, post}, update(t, local, p, ctx))
  // pre/post extend visibility for transitions (seconds before/after).
  function scene(sel, o, update) {
    const el = typeof sel === "string" ? $(sel) : sel;
    let start = o.start, end = o.end;
    if (o.seg !== undefined) {
      const [a, b] = Array.isArray(o.seg) ? o.seg : [o.seg, o.seg];
      const sa = TL.segments[a - 1], sb = TL.segments[b - 1];
      start = sa.start; end = sb.start + sb.dur;
    }
    scenes.push({ el, start, end, pre: o.pre || 0, post: o.post || 0, update, z: o.z || 0 });
  }
  const seg = i => TL.segments[i - 1];
  const wordTime = (i, word, nth = 0) => {            // time a given word is spoken in segment i
    const ws = (seg(i).words || []).filter(w => w.w.toLowerCase().replace(/\W/g, "") === word.toLowerCase().replace(/\W/g, ""));
    return ws[nth] ? ws[nth].s : seg(i).start;
  };

  // ---------- audio-reactive (optional) ----------
  // window.AUDIO = {fps, rms:[...]} written by you from ffmpeg (see references/audio.md)
  const energy = t => { const A = window.AUDIO; if (!A) return 0; return A.rms[Math.min(A.rms.length - 1, Math.floor(t * A.fps))] || 0; };

  async function seek(t) {
    for (const s of scenes) {
      const on = t >= s.start - s.pre && t < s.end + s.post;
      if (s.el) s.el.style.display = on ? "" : "none";
      if (on && s.update) await s.update(t, t - s.start, clamp((t - s.start) / (s.end - s.start)), s);
    }
    for (const g of globals) await g(t);
    window.__t = t;
  }

  let _ready;
  function ready() {
    return _ready || (_ready = (async () => {
      await document.fonts.ready;
      await Promise.all($$("img").map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; })));
      if (window.READY) await window.READY;          // compositions can set window.READY = (async()=>{...})()
      await seek(0);
    })());
  }

  window.Reel = { TL, seg, wordTime, scene, onFrame: f => globals.push(f), seek, ready,
    clamp, lerp, prog, ease, env, noise1, hash, kenBurns, splitWords, revealWords, countUp, shake,
    parallax, three, captions, energy, css, $, $$ };

  // preview mode: real-time playback with scrub (space = pause, arrows = step)
  if (!Q.has("render")) {
    if (Q.has("safe")) document.documentElement.classList.add("show-safe");
    addEventListener("load", async () => {
      await ready();
      let t0 = performance.now(), paused = false, t = Number(Q.get("t") || 0);
      addEventListener("keydown", e => {
        if (e.code === "Space") paused = !paused;
        if (e.code === "ArrowRight") t += 1 / 30; if (e.code === "ArrowLeft") t -= 1 / 30;
        t0 = performance.now() - t * 1000;
      });
      t0 = performance.now() - t * 1000;
      (async function loop() {
        if (!paused) t = ((performance.now() - t0) / 1000) % TL.duration;
        await seek(t); requestAnimationFrame(loop);
      })();
    });
  }
})();
