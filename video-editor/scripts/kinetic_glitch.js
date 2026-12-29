// Builds the "kinetic glitch" text effect in EffectCraft.
//   osascript -l JavaScript kinetic_glitch.js /full/path/config.json
//   node kinetic_glitch.js /full/path/config.json
// Options are documented in references/kinetic-glitch.md.

var IS_NODE = typeof process !== 'undefined' && !!process.versions && !!process.versions.node;

function makeHost() {
  if (IS_NODE) {
    var fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');
    return {
      read: function (p) { return fs.readFileSync(p, 'utf8'); },
      write: function (p, s) { fs.writeFileSync(p, s); },
      exists: function (p) { return fs.existsSync(p); },
      tempDir: function () { return fs.mkdtempSync(path.join(os.tmpdir(), 'kinetic-')); },
      removeDir: function (p) { fs.rmSync(p, { recursive: true, force: true }); },
      home: os.homedir(),
      exec: function (args) { return cp.execFileSync(args[0], args.slice(1), { encoding: 'utf8', maxBuffer: 1 << 28 }); }
    };
  }
  ObjC.import('Foundation');
  var app = Application.currentApplication();
  app.includeStandardAdditions = true;
  var quote = function (s) { return "'" + String(s).replace(/'/g, "'\\''") + "'"; };
  var sh = function (c) { return app.doShellScript(c, { alteringLineEndings: false }); };
  var fm = $.NSFileManager.defaultManager;
  return {
    read: function (p) {
      var s = $.NSString.stringWithContentsOfFileEncodingError($(p), $.NSUTF8StringEncoding, null);
      if (s.isNil()) throw new Error('Cannot read ' + p);
      return ObjC.unwrap(s);
    },
    write: function (p, s) {
      if (!$(s).writeToFileAtomicallyEncodingError($(p), true, $.NSUTF8StringEncoding, null)) throw new Error('Cannot write ' + p);
    },
    exists: function (p) { return fm.fileExistsAtPath($(p)); },
    tempDir: function () { return sh('mktemp -d -t kinetic').trim(); },
    removeDir: function (p) { sh('rm -rf ' + quote(p)); },
    home: ObjC.unwrap($.NSHomeDirectory()),
    exec: function (args) { return sh(args.map(quote).join(' ')); }
  };
}

function main(configPath) {
  if (!configPath) throw new Error('Usage: kinetic_glitch.js /full/path/config.json');
  var host = makeHost();
  var given = JSON.parse(host.read(configPath));
  var known = { lines: 0, out: 0, project: 0, video: 0, overwrite: false, name: 'Kinetic Glitch', width: 1920, height: 1080,
    fps: 30, font: 0, style: 0, size: 0, tracking: -40, color: '#ffffff', background: '#000000',
    glitchColors: ['#ff1744', '#00e5ff'], glitch: 1, speed: 1, hold: 0.6, endHold: 1, cli: 0, stepsOnly: false };
  var o = {};
  Object.keys(given).forEach(function (k) { if (!(k in known)) throw new Error('Unknown option: ' + k); });
  Object.keys(known).forEach(function (k) { o[k] = k in given ? given[k] : known[k]; });

  if (!Array.isArray(o.lines) || !o.lines.length) throw new Error('"lines" must list at least one line of text');
  var lines = o.lines.map(function (t) { return String(t).trim().replace(/\s+/g, ' '); });
  if (lines.some(function (t) { return !t; })) throw new Error('"lines" contains an empty line');
  if (!(o.speed > 0) || !(o.fps > 0) || !(o.glitch >= 0)) throw new Error('"speed" and "fps" must be above 0, "glitch" 0 or more');
  if (!o.stepsOnly) {
    if (!o.out === !o.project) throw new Error('Give either "out" (new project) or "project" (existing one)');
    if (o.project && !host.exists(o.project)) throw new Error('Project not found: ' + o.project);
    [o.out, o.video].forEach(function (p) {
      if (p && !o.overwrite && host.exists(p)) throw new Error('Already exists (set "overwrite": true to replace it): ' + p);
    });
  }

  var cli = o.cli || [
    host.home + '/ArtCraft/EffectCraft.app/Contents/MacOS/effectcraft-cli',
    '/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli',
    host.home + '/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli'
  ].filter(host.exists)[0];
  if (!cli) throw new Error('effectcraft-cli not found; set "cli" to its full path');

  if (o.project && !o.stepsOnly) {
    var items = JSON.parse(host.exec([cli, "info", "--project", o.project, "--json"])).project.items;
    if (items.some(function (x) { return x.name === o.name; })) throw new Error("The project already has an item named \"" + o.name + "\"; set a different \"name\"");
  }

  var tmp = host.tempDir();
  try {
    return build(host, o, lines, cli, tmp);
  } finally {
    host.removeDir(tmp);
  }
}

function build(host, o, lines, cli, tmp) {
  var W = o.width, H = o.height, runs = 0;

  function runSteps(steps, extra) {
    var file = tmp + '/steps' + (runs++) + '.jsonl';
    host.write(file, steps.map(function (s) { return JSON.stringify(s); }).join('\n') + '\n');
    return JSON.parse(host.exec([cli, 'run', '--commands', file, '--json'].concat(extra)));
  }
  function step(command, params) { return { command: command, params: params }; }

  // Font: a missing style is replaced silently by EffectCraft, so check it here.
  function hasFont(family, style) {
    var r = runSteps([step('text.fonts', { query: family })], ['--empty'])[0].result;
    return r.families.some(function (f) { return f.family === family && f.styles.indexOf(style) >= 0; });
  }
  var font = o.font || 'General Sans', style = o.style || (o.font ? 'Regular' : 'Medium');
  if (!hasFont(font, style)) {
    if (o.font) throw new Error('Font not installed: ' + font + ' ' + style);
    font = 'Inter'; style = 'SemiBold';
  }

  var compParams = { name: o.name, width: W, height: H, frameRate: o.fps, background: o.background };
  function comp(duration) {
    var p = JSON.parse(JSON.stringify(compParams)); p.duration = duration; return step('comp.new', p);
  }
  function textStep(name, text, size, fill, pos) {
    return step('layer.newText', { name: name, text: text, font: font, style: style, size: size,
      tracking: o.tracking, fill: fill, justify: 'center', position: pos });
  }

  // Measure each line and its first word at the requested size.
  function measure(size) {
    var steps = [comp(1)];
    lines.forEach(function (t, i) {
      [t, t.split(' ')[0]].forEach(function (s, j) {
        var n = 'm' + i + '_' + j;
        steps.push(textStep(n, s, size, '#ffffff', [0, 0]));
        steps.push(step('prop.setExpression', { layer: n, path: 'transform/position', expression: '[sourceRectAtTime(0,false).width,0]' }));
        steps.push(step('prop.get', { layer: n, path: 'transform/position' }));
      });
    });
    var w = runSteps(steps, ['--empty']).filter(function (r) { return r.command === 'prop.get'; })
      .map(function (r) { return r.result.evaluated[0]; });
    return lines.map(function (_, i) { return { line: w[2 * i], first: w[2 * i + 1] }; });
  }
  var size = o.size || Math.round(80 * H / 1080);
  var widths = measure(size);
  var widest = Math.max.apply(null, widths.map(function (w) { return w.line; }));
  if (widest > W * 0.8) {
    size = Math.floor(size * W * 0.8 / widest);
    widths = measure(size);
  }

  var frames = function (seconds) { return Math.max(1, Math.round(seconds / o.speed * o.fps)); };
  var time = function (f) { return Math.round(f / o.fps * 1e6) / 1e6; };
  var k = W / 1920, g = o.glitch * size / 80;
  var baseline = H / 2 + size * 0.275;

  // Timing, in frames.
  var t = frames(0.2);
  var plan = lines.map(function (text, i) {
    var words = text.split(' '), first = i === 0, last = i === lines.length - 1;
    var gaps = first ? [0.267, 0.2, 0.333] : [0.2, 0.267, 0.133];
    var pops = [t], ends = [], chars = 0;
    words.forEach(function (w, n) {
      if (n) pops.push(pops[n - 1] + frames(gaps[(n - 1) % 3]));
      chars += w.length + (n < words.length - 1 ? 1 : 0);
      ends.push(chars);
    });
    var landed = pops[pops.length - 1];
    var p = { text: text, name: 'Line ' + (i + 1), first: first, last: last, pops: pops, ends: ends, landed: landed, start: t,
      settle: Math.max(t + frames(first ? 1 : 1.067), landed + frames(0.2)), w: widths[i] };
    if (last) {
      p.end = p.settle + frames(o.endHold);
    } else {
      p.leave = p.settle + frames(o.hold);
      p.end = p.leave + frames(0.633);
    }
    t = p.end;
    return p;
  });
  var duration = time(t);

  var steps = [comp(duration)];
  var POS = 'transform/position';
  var ON = 'text/animators/animator/', OFF = 'text/animators/animator#2/';

  function keys(layer, path, list, interpolation) {
    list.forEach(function (x) { steps.push(step('prop.addKey', { layer: layer, path: path, time: time(x[0]), value: x[1] })); });
    steps.push(step('keys.interpolation', Object.assign({
      keys: list.map(function (x) { return { layer: layer, prop: path, time: time(x[0]) }; }) }, interpolation)));
  }
  function ease(layer, path, frame, side, speed, influence) {
    steps.push(step('keys.setEase', { layer: layer, path: path, time: time(frame), side: side, speed: speed, influence: influence }));
  }
  function wordsOn(layer, p) {
    var total = p.ends[p.ends.length - 1];
    steps.push(step('layer.addTextAnimator', { layer: layer, properties: ['opacity'], name: 'Words On' }));
    steps.push(step('prop.set', { layer: layer, path: ON + 'properties/opacity', value: 0 }));
    steps.push(step('prop.set', { layer: layer, path: ON + 'selectors/rangeSelector/advanced/units', value: 1 }));
    steps.push(step('prop.set', { layer: layer, path: ON + 'selectors/rangeSelector/end', value: total }));
    keys(layer, ON + 'selectors/rangeSelector/start',
      [[0, 0]].concat(p.pops.map(function (f, n) { return [f, p.ends[n]]; })), { interpolation: 'hold' });
  }
  function trim(layer, a, b) { steps.push(step('layer.timing', { layers: [layer], 'in': time(a), out: time(b) })); }

  plan.forEach(function (p) {
    var L = p.name, glitchy = !p.first && g > 0;
    var tick = Math.max(1, frames(0.0667));
    var second = p.landed - p.start >= 8 * tick;
    var burstEnd = (second ? p.landed : p.start) + 6 * tick;

    // Coloured copies go in first so the white line sits on top of them.
    var ghosts = glitchy ? [L + ' Glitch Red', L + ' Glitch Cyan'] : [];
    ghosts.forEach(function (n, j) {
      steps.push(textStep(n, p.text, size, o.glitchColors[j], [0, 0]));
      steps.push(step('layer.setBlendMode', { layers: [n], mode: 'Screen' }));
      wordsOn(n, p);
    });

    steps.push(textStep(L, p.text, size, o.color, [W / 2, baseline]));
    wordsOn(L, p);

    // The first line pivots on its first word, so the punch-in scales from there.
    var pivot = p.first ? (p.w.line - p.w.first) / 2 : 0;
    var lift = p.first ? size * 0.34 : 0;
    var y = baseline - lift;
    var rest = W / 2 - pivot;
    var drift = p.last ? 0 : 8 * k;
    var from = p.first ? W / 2 + 40 * k
      : Math.min(W / 2 + 655 * k, W * 0.95 + p.w.line / 2 - p.w.first);
    from = Math.max(from, rest + drift + 60 * k);
    var path = [[p.start, [from, y]], [p.settle, [rest + drift, y]]];
    if (!p.last) path.push([p.leave, [rest - drift, y]], [p.end, [rest - drift - 272 * k, y]]);
    if (p.first) steps.push(step('prop.set', { layer: L, path: 'transform/anchor', value: [-pivot, -lift] }));
    // Linear spatial path: the automatic curve overshoots keys and slides text backwards.
    keys(L, POS, path, { interpolation: 'bezier', spatial: 'linear' });

    var rate = function (a, b) { return Math.abs(path[b][1][0] - path[a][1][0]) / (time(path[b][0]) - time(path[a][0])); };
    var driftRate = p.last ? 0 : rate(1, 2);
    if (p.first) ease(L, POS, p.start, 'out', rate(0, 1) * 0.14, 45);
    else ease(L, POS, p.start, 'out', rate(0, 1) * 3.34, 15);
    ease(L, POS, p.settle, 'in', Math.min(driftRate, rate(0, 1) * 0.5), p.first ? 60 : 65);
    if (!p.last) {
      ease(L, POS, p.settle, 'out', driftRate, 33);
      ease(L, POS, p.leave, 'in', driftRate, 33);
      ease(L, POS, p.leave, 'out', rate(2, 3) * 0.07, 60);
      ease(L, POS, p.end, 'in', rate(2, 3) * 3.03, 20);

      // Drop words from the front, keeping the last two until the cut.
      var drops = Math.max(0, p.pops.length - 2), off = [[p.start, 0]];
      for (var n = 0; n < drops; n++) {
        var f = p.end - tick * (drops - n);
        if (f > p.leave) off.push([f, p.ends[n]]);
      }
      steps.push(step('layer.addTextAnimator', { layer: L, properties: ['opacity'], name: 'Words Off' }));
      steps.push(step('prop.set', { layer: L, path: OFF + 'properties/opacity', value: 0 }));
      steps.push(step('prop.set', { layer: L, path: OFF + 'selectors/rangeSelector/advanced/units', value: 1 }));
      keys(L, OFF + 'selectors/rangeSelector/end', off, { interpolation: 'hold' });
    }

    if (p.first) {
      var small = p.start + frames(0.3), S = 'transform/scale';
      keys(L, S, [[p.start, [145, 145, 100]], [small, [100, 100, 100]]], { interpolation: 'bezier' });
      ease(L, S, p.start, 'out', -45 / (time(small) - time(p.start)) * 2.67, 15);
      ease(L, S, small, 'in', 0, 70);
    }
    trim(L, p.start, p.end);

    if (!glitchy) return;
    var at = function (a, b) {
      var out = a.map(function (v, n) { return [p.start + n * tick, v]; });
      return second ? out.concat(b.map(function (v, n) { return [p.landed + n * tick, v]; })) : out;
    };
    var scaled = function (list) { return list.map(function (x) { return [x[0], [x[1][0] * g, x[1][1] * g]]; }); };
    var jumps = [
      at([[-34, 0], [22, -5], [-46, 4], [14, 0], [-24, -3], [-8, 0]], [[-26, 3], [12, 0], [-5, 0]]),
      at([[30, 0], [-26, 6], [40, -4], [-14, 0], [20, 3], [8, 0]], [[24, -3], [-14, 0], [5, 0]])
    ];
    steps.push(step('layer.setParent', { layers: ghosts, parent: L, compensate: false }));
    ghosts.forEach(function (n, j) {
      keys(n, POS, scaled(jumps[j]), { interpolation: 'hold', spatial: 'linear' });
      var vis = [[p.start, 100], [p.start + 6 * tick, 0]];
      if (second) vis.push([p.landed, 100], [p.landed + 3 * tick, 0]);
      keys(n, 'transform/opacity', vis, { interpolation: 'hold' });
      trim(n, p.start, Math.min(burstEnd, p.end));
    });

    // Flicker: coloured copies lead by a frame, then the white text dips once.
    var blink = Math.max(1, Math.round(tick / 2));
    keys(L, 'transform/opacity', [[p.start, 0], [p.start + blink, 100], [p.start + 2 * tick, 30], [p.start + 2 * tick + blink, 100]],
      { interpolation: 'hold' });

    var X = L + ' Glitch Slices', FX = 'effects/#1/';
    steps.push(step('layer.newAdjustment', { name: X }));
    steps.push(step('effect.apply', { effect: 'ec.distort.wavewarp', layers: [X] }));
    [['waveType', 1], ['direction', 0], ['speed', 0]].forEach(function (v) {
      steps.push(step('prop.set', { layer: X, path: FX + v[0], value: v[1] }));
    });
    keys(X, FX + 'height', at([40, -18, 55, 0, 22, 0], [30, -12, 0]).map(function (x) { return [x[0], x[1] * g]; }), { interpolation: 'hold' });
    keys(X, FX + 'width', at([46, 90, 34, 34, 70, 70], [52, 100, 100]).map(function (x) { return [x[0], Math.max(1, x[1] * size / 80)]; }),
      { interpolation: 'hold' });
    trim(X, p.start, Math.min(burstEnd, p.end));
  });

  if (o.stepsOnly) return JSON.stringify(steps);

  // Trial build: every line must only ever move left.
  var checks = [];
  plan.forEach(function (p) {
    for (var f = p.start; f < p.end; f++) checks.push(step('prop.get', { layer: p.name, path: POS, time: f / o.fps + 0.0001 }));
  });
  var base = o.project ? ['--project', o.project] : ['--empty'];
  var got = runSteps(steps.concat(checks), base).slice(steps.length), prev = {}, worst = 0;
  got.forEach(function (r, n) {
    var name = checks[n].params.layer, v = r.result.evaluated || r.result.value;
    if (name in prev) worst = Math.max(worst, v[0] - prev[name]);
    prev[name] = v[0];
  });
  if (worst > 0.05) throw new Error('Text would move right by ' + worst.toFixed(2) + ' px in one frame; nothing was saved');

  var target = o.project || o.out;
  runSteps(steps, o.project ? base.concat(['--save']) : base.concat(['--save-as', o.out]));
  if (o.video) host.exec([cli, 'render', '--project', target, '--comp', o.name, '--format', 'h264', '--out', o.video]);

  var moments = [];
  plan.forEach(function (p) {
    p.pops.forEach(function (f) { moments.push(f); });
    moments.push(p.settle);
    if (!p.last) moments.push(p.end - 1);
  });
  return JSON.stringify({ project: target, comp: o.name, video: o.video || null, duration: duration, font: font + ' ' + style,
    size: size, framesChecked: got.length, movesRight: false,
    checkTimes: moments.map(function (f) { return Math.round((f / o.fps + 0.0001) * 1e4) / 1e4; }) }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
