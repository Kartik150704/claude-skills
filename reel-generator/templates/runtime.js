// Template runtime: data injection + deterministic seeking for frame-by-frame rendering.
// The renderer calls window.Reel.seek(t): every CSS animation is paused and set to t seconds.
(function () {
  const params = new URLSearchParams(location.search);
  window.TPL = { data: {}, ready: false };
  async function load() {
    const src = params.get("data");
    if (src) window.TPL.data = await (await fetch(src)).json();
    if (window.TPL.setup) await window.TPL.setup(window.TPL.data);
    await document.fonts.ready;
    await Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; })));
    window.TPL.ready = true;
  }
  window.Reel = {
    get ready() { return window.TPL.ready; },
    async seek(t) {
      for (const a of document.getAnimations()) { a.pause(); a.currentTime = t * 1000; }
      if (window.TPL.onSeek) window.TPL.onSeek(t);
      await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    },
  };
  window.addEventListener("DOMContentLoaded", load);
  if (!params.get("render")) {  // preview in a normal browser: just play
    window.addEventListener("load", () => document.documentElement.classList.add("preview"));
  }
})();
