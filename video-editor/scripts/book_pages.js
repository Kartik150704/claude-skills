// Page artist for the "book highlight" effect. book_highlight.js puts a SPEC in front of this file and runs it
// with the vectorcraft skill's draw.js; it is not run on its own.
// Every page is typeset around the word, so the word lands on the exact centre at the same width on every page.

function art(K) {
  var W = SPEC.width, H = SPEC.height, short = Math.min(W, H), report = [];
  // Larger than the frame, so that tilting a page never shows its edge.
  var PW = Math.ceil(W * 1.08 + H * 0.12), PH = Math.ceil(H * 1.08 + W * 0.12), CX = PW / 2, CY = PH / 2;
  var isWord = function (t) { return t.toLowerCase().replace(/[^a-z0-9\u00c0-\uffff'-]/g, '') === SPEC.word.toLowerCase(); };

  function batch(steps) {
    var out = [];
    for (var i = 0; i < steps.length; i += 200) {
      var r = K.call('command_batch', { steps: steps.slice(i, i + 200) });
      if (r.failed) throw new Error('Drawing failed: ' + JSON.stringify(r.results.filter(function (x) { return !x.ok; })[0]));
      r.results.forEach(function (x) { if (x.result && x.result.warning) K.warnings.push(x.result.warning); out.push(x.result); });
    }
    return out;
  }
  function textStep(x, y, text, size, font, style, color) {
    return { id: 'text.create', params: { x: x, y: y, text: text, size: size, font: font, style: style, color: color, justify: 'left' } };
  }

  // Widths at 100 px, measured by VectorCraft itself so they match what it draws.
  var widths = {};
  function measure(list) {                                              // list of [font, style, text]
    var todo = list.filter(function (q, i) { q.key = q.join('|'); return !(q.key in widths) && list.findIndex(function (z) { return z.join('|') === q.join('|'); }) === i; });
    if (!todo.length) return;
    K.call('run_command', { command: 'file.new', params: { name: 'measure', width: 100, height: 100, units: 'Pixels' } });
    batch(todo.map(function (q) { return textStep(0, 0, q[2], 100, q[0], q[1], '#000000'); }))
      .forEach(function (r, i) { widths[todo[i].join('|')] = r.bounds.width; });
  }
  function wide(font, style, text) { return widths[[font, style, text].join('|')] / 100; }

  // "*bold*" and "_italic_" mark single words; a blank line starts a paragraph.
  function parse(text, p, main) {
    var out = [];
    text.split(/\n+/).forEach(function (para) {
      para.trim().split(/\s+/).filter(Boolean).forEach(function (t, i) {
        var m = /^([*_])(.+)\1([.,;:)]*)$/.exec(t), style = p.style;
        if (m) { style = m[1] === '*' ? p.bold : p.italic; t = m[2] + m[3]; }
        out.push({ t: t, style: style, start: i === 0, main: main });
      });
    });
    return out;
  }

  // Greedy line breaking. indent > 0 is a paragraph indent, < 0 a hanging one (dictionaries).
  function flow(tokens, colW, size, p) {
    var space = wide(p.font, p.style, 'n n') * size - 2 * wide(p.font, p.style, 'n') * size, lines = [], cur = null;
    tokens.forEach(function (k) {
      var w = wide(p.font, k.style, k.t) * size;
      if (!cur || k.start || cur.x0 + cur.w + space + w > colW) {
        if (cur) cur.last = !!k.start;
        var x0 = p.indent * size * (k.start ? 1 : 0); if (p.indent < 0) x0 = k.start ? 0 : -p.indent * size;
        cur = { items: [], w: 0, x0: x0 }; lines.push(cur);
      }
      cur.w += (cur.items.length ? space : 0) + w; cur.items.push({ k: k, w: w });
    });
    if (cur) cur.last = true;
    lines.forEach(function (l) {
      var n = l.items.length - 1, gap = space, spare = colW - l.x0 - l.w;
      l.loose = l.last || !n ? 0 : spare / n / space; if (l.loose && l.loose < 1.6) gap += spare / n;   // justify, unless it would tear holes
      var x = l.x0; l.items.forEach(function (i) { i.x = x; x += i.w + gap; });
    });
    return lines;
  }

  function filler(p, n, seed) {                                         // enough neutral sentences, starting anywhere
    var out = [], s = SPEC.filler; while (out.length < n) { out = out.concat(parse(s[seed++ % s.length], p, false)); }
    return out;
  }
  function needs(tokens, p) { return tokens.map(function (k) { return [p.font, k.style, k.t]; }).concat([[p.font, p.style, 'n n'], [p.font, p.style, 'n']]); }

  function pageArt(p, idx) {
    var heading = p.kind === 'heading', main = parse(p.text, p, true), found = main.map(function (k, i) { return isWord(k.t) ? i : -1; }).filter(function (i) { return i >= 0; });
    if (!heading && !found.length) throw new Error('Page ' + (idx + 1) + ' has no "' + SPEC.word + '" standing as its own word');
    var target = heading ? null : main[found[Math.floor((found.length - 1) / 2)]];
    // Punctuation stuck to the word is drawn beside it, so only the word itself is centred and marked.
    var shown = heading ? (p.heading || SPEC.word.toUpperCase()) : target.t.replace(/^[^a-zA-Z0-9\u00c0-\uffff]+|[^a-zA-Z0-9\u00c0-\uffff]+$/g, '');
    var lead = heading ? '' : target.t.slice(0, target.t.indexOf(shown)), shownStyle = heading ? p.bold : target.style;
    var before = p.before ? parse(p.before, p, false) : filler(p, 170, idx * 2), after = p.after ? parse(p.after, p, false) : filler(p, 170, idx * 2 + 3);
    if (p.fold === 'right') main.concat(after).forEach(function (k) { k.start = false; });   // short last lines would leave holes at this margin
    if (!p.before) before.forEach(function (k, i) { k.start = i > 0 && k.start; });
    measure(needs(before.concat(main, after), p).concat([[p.font, shownStyle, shown], [p.font, shownStyle, lead || 'n']]));

    var size = SPEC.wordWidth / wide(p.font, shownStyle, shown), body = heading ? size * p.body : size, leading = body * p.leading, colW = heading ? Math.min(p.col * body, W * 0.8) : p.col * body;
    var caps = shown === shown.toUpperCase() && shown !== shown.toLowerCase(), base = CY + size * (caps ? 0.35 : 0.24);
    var runs = [];                                                     // each run is one line: { y, steps }
    function setLines(lines, x, y) {
      lines.forEach(function (l, i) {
        var yy = y + i * leading; if (yy < -leading || yy > PH + leading) return;
        var steps = l.items.filter(function (t) { return x + t.x < PW + 20 && x + t.x + t.w > -20; }).map(function (t) { return textStep(x + t.x, yy, t.k.t, body, p.font, t.k.style, p.ink); });
        if (steps.length) runs.push({ y: yy, steps: steps });
      });
    }

    var left;
    if (heading) {
      left = CX - colW / 2;
      runs.push({ y: base, steps: [textStep(CX - SPEC.wordWidth / 2, base, shown, size, p.font, shownStyle, p.ink)] });
      var label = p.label || 'CHAPTER ' + ['ONE', 'TWO', 'THREE', 'FOUR', 'FIVE', 'SIX', 'SEVEN', 'EIGHT', 'NINE', 'TEN'][(idx + 2) % 10], ls = body * 0.62;
      measure([[p.font, p.style, label.split('').join('\u2009')]]);
      runs.push({ y: base - size * 1.5, steps: [textStep(CX - wide(p.font, p.style, label.split('').join('\u2009')) * ls / 2, base - size * 1.5, label.split('').join('\u2009'), ls, p.font, p.style, p.ink)] });
      main[0].start = false;
      setLines(flow(main.concat(after), colW, body, p), left, base + size * 1.55);
    } else {
      // Try slightly different line lengths until the word falls where this page wants it, without gappy lines.
      var best = null, up = Math.ceil(CY / leading) + 1, off = lead ? wide(p.font, shownStyle, lead) * size : 0, all = before.concat(main, after);
      for (var d = 0; d < 34; d++) {
        var cw = colW * (0.84 + d * 0.01), lines = flow(all, cw, body, p), hit = null;
        lines.forEach(function (l, i) { l.items.forEach(function (t) { if (t.k === target) hit = { line: i, t: t }; }); });
        var mid = hit.t.x + off + SPEC.wordWidth / 2, loose = 0;
        for (var li = Math.max(0, hit.line - 2); li <= hit.line + 2 && li < lines.length; li++) loose += lines[li].loose * (li === hit.line ? 2 : 1);
        var cost = Math.abs(mid / cw - p.at) * 2 + loose * 0.08 + (hit.line < up && !p.before ? 1 : 0);
        if (!best || cost < best.cost) best = { cost: cost, lines: lines, line: hit.line, mid: mid, colW: cw };
      }
      colW = best.colW;
      left = CX - best.mid; setLines(best.lines, left, base - best.line * leading);
      if (p.columns) [-1, 1].forEach(function (s) {
        var x = left + s * (colW + body * 1.5); if (x > PW || x + colW < 0) return;
        var own = s < 0 ? p.before : p.after, t = own ? parse([own, own, own].join('\n'), p, false) : filler(p, 260, idx + 7 + s * 2); measure(needs(t, p)); setLines(flow(t, colW, body, p), x, base - 12 * leading);
      });
    }

    K.doc('page-' + (idx < 9 ? '0' : '') + (idx + 1), PW, PH, function () {
      // Paper: lamp from the top left, a little darker away from it.
      K.rect(0, 0, PW, PH, 0, K.rad([[0, p.paper[0]], [0.55, p.paper[1]], [1, p.paper[2]]], [PW * 0.36, PH * 0.3], [PW * 1.05, PH * 1.1]), { name: 'Paper' });
      if (p.columns) [left - body * 0.75, left + colW + body * 0.75].forEach(function (x) { K.line('M' + x + ' 0 L' + x + ' ' + PH, p.ink, Math.max(1.5, body * 0.018), { opacity: 55 }); });
      // Fold between two pages, where the margin is in view.
      if (p.fold) { var fx = p.fold === 'left' ? left - body * 2.1 : left + colW + body * 2.1, dir = p.fold === 'left' ? 1 : -1, reach = body * 3.4;
        var ramp = [[0, '#2a1a0c', 0.78], [0.1, '#3a2614', 0.46], [0.4, '#5b4226', 0.16], [1, '#5b4226', 0]];
        K.rect(dir > 0 ? fx : fx - reach, 0, reach, PH, 0, K.lin(dir > 0 ? 0 : 180, ramp), { name: 'Fold shade', blend: 'Multiply' });
        K.rect(dir > 0 ? fx - PW : fx, 0, PW, PH, 0, K.lin(dir > 0 ? 180 : 0, [[0, '#4a3620', 0.7], [0.12, '#6b5231', 0.3], [0.45, '#6b5231', 0.1], [1, '#6b5231', 0.04]]), { name: 'Facing page', blend: 'Multiply' }); }
      if (heading) { var ry = base + size * 0.48, rw = SPEC.wordWidth * 0.2;
        K.line('M' + (CX - rw) + ' ' + ry + ' L' + (CX + rw) + ' ' + ry, p.ink, Math.max(1.5, size * 0.014), { opacity: 75 }); }
      // Ink. Lines away from the word fall gently out of focus, as in a close-up photo.
      runs.forEach(function (r) {
        var ids = batch(r.steps).map(function (x) { return x.id; }), g = K.group(ids, 'Line'), far = Math.max(0, Math.abs(r.y - base) / (H / 2) - 0.22);
        K.call('run_command', { command: 'object.setProps', params: { ids: [g], opacity: 93 } });
        if (far > 0) K.call('run_command', { command: 'effect.apply', params: { ids: [g], effect: 'blur.gaussian', params: { radius: +(short * 0.0062 * SPEC.focus * Math.pow(far, 1.3)).toFixed(2) } } });
      });
      if (SPEC.grain) K.rect(0, 0, PW, PH, 0, '#808080', { name: 'Paper grain', blend: 'Soft Light', opacity: SPEC.grain, effects: [{ effect: 'texture.grain', params: { intensity: 60, contrast: 60, grainType: 'soft' } }] });
    }, SPEC.scale);

    // Highlighter: two passes of a chisel tip, a little uneven, darker where they overlap and at the ends.
    var above = size * (caps ? 0.86 : 0.8), below = size * (caps ? 0.17 : 0.27), mh = above + below, mw = SPEC.wordWidth + size * 0.28, pad = Math.ceil(size * 0.3);
    var MW = Math.ceil(mw + pad * 2), MH = Math.ceil(mh + pad * 2);
    K.doc('marker-' + (idx < 9 ? '0' : '') + (idx + 1), MW, MH, function () {
      var r = function (k) { var v = Math.sin((idx + 1) * 12.9898 + k * 78.233) * 43758.5453; return (v - Math.floor(v) - 0.5) * size; };
      var x0 = pad, x1 = pad + mw, y0 = pad, y1 = pad + mh, tilt = r(1) * 0.05;
      function stroke(a, b, k) {
        return 'M' + [x0 + r(k) * 0.12, a + tilt].join(' ') + ' C' + [x0 + mw * 0.3, a + tilt * 0.4 + r(k + 1) * 0.045, x0 + mw * 0.7, a - tilt * 0.3 + r(k + 2) * 0.045, x1 + r(k + 3) * 0.12, a - tilt].join(' ') +
          ' Q' + [x1 + size * 0.05, (a + b) / 2, x1 + r(k + 4) * 0.12, b - tilt].join(' ') + ' C' + [x0 + mw * 0.7, b - tilt * 0.3 + r(k + 5) * 0.045, x0 + mw * 0.3, b + tilt * 0.4 + r(k + 6) * 0.045, x0 + r(k + 7) * 0.12, b + tilt].join(' ') + ' Q' + [x0 - size * 0.05, (a + b) / 2, x0 + r(k) * 0.12, a + tilt].join(' ') + ' Z';
      }
      var one = stroke(y0, y0 + mh * 0.6, 10), two = stroke(y0 + mh * 0.5, y1, 30);
      K.path(one, SPEC.marker, { name: 'First pass', opacity: 92 }); K.path(two, SPEC.marker, { name: 'Second pass', opacity: 92 });
      [one, two].forEach(function (d) { K.path(d, K.lin(0, [[0, SPEC.markerEdge, 0.55], [0.06, SPEC.markerEdge, 0.05], [0.93, SPEC.markerEdge, 0], [1, SPEC.markerEdge, 0.6]])); });
    }, SPEC.scale);
    // Offset of the marker's middle from the word's middle (the page centre).
    report.push({ index: idx, size: Math.round(size), markerY: +(base - above + mh / 2 - CY).toFixed(2), markerWidth: MW, markerHeight: MH });
  }

  SPEC.pages.forEach(function (p, i) { if (i % SPEC.workers === SPEC.worker) pageArt(p, i); });

  // One fixed light over every page: the camera stays put while the books change.
  if (SPEC.worker === 0) K.doc('light', W, H, function () {
    K.rect(0, 0, W, H, 0, K.rad([[0, '#1c0f04', 0], [0.42, '#1c0f04', 0.02], [0.75, '#1c0f04', 0.3], [1, '#120903', 0.72]], [W / 2, H / 2], [W / 2 + Math.sqrt(W * W + H * H) / 2 * 1.02, H / 2]));
  }, 1);
  K.warnings = K.warnings.filter(function (m, i, a) { return a.indexOf(m) === i; });
  K.warnings.push('REPORT ' + JSON.stringify({ pages: report, pageWidth: PW, pageHeight: PH }));
}
