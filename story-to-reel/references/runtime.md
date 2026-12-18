# reel-runtime.js API

`composition/index.html` loads `timeline.js` (sets `window.TIMELINE`) and `reel-runtime.js` (sets `window.Reel`), then your module script declares scenes. The renderer calls `Reel.ready()` once and `Reel.seek(t)` per frame.

**Purity contract:** everything visible must be computed from `t`. No CSS `animation`/`transition`, no rAF loops, no `Date.now()`, no `Math.random()` (use `Reel.hash(n)` / `Reel.noise1(t)`). Async setup (textures, three.js) goes into `window.READY = (async () => {...})()` so `ready()` waits for it.

Preview in a browser: serve `composition/` (e.g. `python3 -m http.server -d composition`) and open `index.html` (real-time loop, space pauses, arrows step a frame), `?t=7.5` to start at a time, `?safe=1` for the safe-zone box.

## Timeline

- `Reel.TL` – the timeline: `{duration, width, height, fps, segments:[{i, start, dur, text, words:[{w,s,e}], on_screen:[...]}]}`. Word times are absolute seconds.
- `Reel.seg(i)` – segment i (1-based).
- `Reel.wordTime(i, "thing", nth=0)` – absolute time the word is spoken in segment i. Use it to land a reveal on the spoken word ("confidence" pops exactly when it's said).

## Scenes

```js
Reel.scene("#s3", { seg: 3 }, (t, local, p, s) => { ... });       // one segment
Reel.scene("#s5", { seg: [5, 7], pre: .2, post: .3 }, fn);         // span segments 5-7, visible 0.2s early / 0.3s late (for transitions)
Reel.scene("#overlay", { start: 10.6, end: 26.9, z: 5 }, fn);      // explicit times
Reel.onFrame(t => { ... });                                         // every frame (overlays, grain, chain HUD)
```
`local` = seconds since scene start, `p` = 0..1 through the scene. Visibility is display toggled; DOM order decides stacking (put later scenes later in the HTML, overlays last).

## Motion helpers

| Helper | Use |
|---|---|
| `prog(t, a, b)` | 0..1 between times a and b, clamped |
| `ease.outCubic / outExpo / outBack / inOutCubic / outElastic ...` | shape a progress value |
| `env(t, start, end, in=.35, out=.25)` | `{in, out, v}` enter/exit envelope |
| `lerp(a, b, p)`, `clamp(x)` | basics |
| `kenBurns(img, p, "in"/"out"/"left"/"right"/"up"/"down"/"punch", amt)` | photo move across the scene |
| `revealWords(el, t, start, {style:"rise"/"pop"/"blur"/"type", stagger, dur})` | kinetic headline; splits words once |
| `countUp(el, t, start, dur, from, to, fmt)` | numbers counting up |
| `shake(t, at, amp, dur)` | `{x, y}` px offset for an impact at `at` |
| `noise1(t)`, `hash(n)` | deterministic wobble / jitter |
| `energy(t)` | 0..1 music RMS if `window.AUDIO` is set (see audio.md) |
| `css(el, {...})`, `$`, `$$` | DOM |

## Photos

```html
<section class="scene" id="s5"><img class="bg" src="assets/images/seg_05_1.png"><div class="shade"></div></section>
```
```js
Reel.scene("#s5", { seg: 5 }, (t, l, p) => Reel.kenBurns(Reel.$("#s5 .bg"), p, "punch"));
```
Two shots in one segment: two `<img>`s, switch at the halfway point (or on a spoken word), each with its own move. Alternate directions between consecutive shots so the motion reads as edited, not looping.

## 2.5D parallax (three.js, from one photo)

```js
window.READY = (async () => {
  const px = await Reel.parallax(Reel.$("#s7gl"), "assets/images/seg_07_1.png", { depth: .35, focusX: .5, focusY: .45, amount: 1 });
  Reel.scene("#s7", { seg: 7 }, (t, l, p) => px.render(p));
})();
```
The subject (around focusX/focusY) bulges toward the camera while the camera dollies and drifts, giving depth without a depth map. Keep `depth` 0.2–0.45; higher smears edges. Best on a single clear subject; skip it for busy wide shots.

## three.js hero scene

```js
window.READY = (async () => {
  const chain = await Reel.three(Reel.$("#s4gl"), async (THREE, { scene, camera, renderer }) => {
    camera.position.set(0, 0, 9);
    scene.add(new THREE.AmbientLight(0xffffff, .6));
    const key = new THREE.DirectionalLight(0xffffff, 2); key.position.set(3, 4, 5); scene.add(key);
    const links = [...Array(5)].map((_, i) => {
      const m = new THREE.Mesh(new THREE.TorusGeometry(.55, .16, 24, 64),
        new THREE.MeshStandardMaterial({ color: 0xffcc33, metalness: .9, roughness: .25 }));
      m.position.x = (i - 2) * 1.0; m.rotation.y = i % 2 ? Math.PI / 2 : 0; scene.add(m); return m;
    });
    return (t, p) => links.forEach((m, i) => {
      const q = Reel.ease.outBack(Reel.prog(p, i * .1, i * .1 + .4));
      m.position.y = Reel.lerp(4, 0, q); m.rotation.z = (1 - q) * 2;
    });
  });
  Reel.scene("#s4", { seg: 4 }, (t, l, p) => chain.render(t, p));
})();
```
Rules: `MeshStandardMaterial` + one key light + ambient looks premium; `MeshBasicMaterial` looks flat. Text in 3D: render the word to a canvas texture on a plane rather than loading font JSON. Keep geometry modest (SwiftShader renders on CPU).

## Captions

`Reel.captions(el, {max: 3, gap: .35, upper: true})` groups words from the timeline, breaks at punctuation and pauses, pops each group in, and adds `.on` to the word being spoken. Style it in CSS (`#captions`, `.cw`, `.cw.on`). If a card shows the same words as the voice at the same moment, hide captions for that window (`Reel.onFrame` toggling opacity) so the viewer doesn't read the same line twice.

## Recurring overlay (e.g. a chain/progress HUD)

Put it in one element after the scenes and drive it with `Reel.onFrame`, lighting a step at `Reel.wordTime(i, word)` for each step. One persistent element reads as a system; rebuilding it per scene reads as slides.

## Transitions

Give the outgoing scene `post` and the incoming scene `pre` overlap, then animate within the overlap window `[cut - pre, cut + post]`:

- **Hard cut on the beat:** no overlap. Default, and the right answer most of the time.
- **Whip / push:** outgoing `translateX(0 → -100%)` with motion blur (`filter: blur()` peaking mid-move), incoming `100% → 0`, 0.25–0.35s, `inOutCubic`.
- **Dip:** both fade through `--bg` (old out over 0.15s, new in over 0.2s). Never both at 50% at once.
- **Zoom-through:** outgoing scales 1 → 1.6 and fades, incoming 0.85 → 1, 0.3s.
- **Flash:** `#flash` opacity 0 → .8 → 0 over 0.12s on an impact; pair with an impact SFX.
- **Match cut:** same framing / same shape in consecutive shots (the hook pose and the CTA pose), hard cut.
