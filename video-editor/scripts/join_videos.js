// Joins finished EffectCraft projects into one editable project: each clip stays a live comp.
//   osascript -l JavaScript join_videos.js /full/path/config.json
//   node join_videos.js /full/path/config.json
// Options are documented in references/joining.md.

var IS_NODE = typeof process !== 'undefined' && !!process.versions && !!process.versions.node;

function makeHost() {
  if (IS_NODE) {
    var fs = require('fs'), os = require('os'), path = require('path'), cp = require('child_process');
    return {
      read: function (p) { return fs.readFileSync(p, 'utf8'); },
      write: function (p, s) { fs.writeFileSync(p, s); },
      exists: function (p) { return fs.existsSync(p); },
      tempDir: function () { return fs.mkdtempSync(path.join(os.tmpdir(), 'effect-')); },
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
    tempDir: function () { return sh('mktemp -d -t effect').trim(); },
    removeDir: function (p) { sh('rm -rf ' + quote(p)); },
    home: ObjC.unwrap($.NSHomeDirectory()),
    exec: function (args) { return sh(args.map(quote).join(' ')); }
  };
}

function pick(given, known, what) {
  var o = {};
  Object.keys(given).forEach(function (k) { if (!(k in known)) throw new Error('Unknown ' + what + ' option: ' + k); });
  Object.keys(known).forEach(function (k) { o[k] = k in given ? given[k] : known[k]; });
  return o;
}

function findCli(host, given) {
  var cli = given || [host.home + '/ArtCraft/EffectCraft.app/Contents/MacOS/effectcraft-cli', '/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli',
    host.home + '/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli'].filter(host.exists)[0];
  if (!cli) throw new Error('effectcraft-cli not found; set "cli" to its full path');
  return cli;
}
function checkFiles(host, o, inputs) {
  if (!o.out) throw new Error('"out" must name the project to save');
  inputs.forEach(function (p) { if (!p || !host.exists(p)) throw new Error('File not found: ' + p); });
  [o.out, o.video].forEach(function (p) { if (p && !o.overwrite && host.exists(p)) throw new Error('Already exists (set "overwrite": true to replace it): ' + p); });
}
// Collects steps, then runs them in one go.
function builder(host, cli, fps) {
  var steps = [], T = 'transform/';
  var B = { T: T, q: function (t) { return Math.round(Math.round(t * fps) / fps * 1e6) / 1e6; } };
  B.step = function (command, params) { steps.push({ command: command, params: params }); };
  B.set = function (layer, path, value) { B.step('prop.set', { layer: layer, path: path, value: value }); };
  B.expr = function (layer, path, expression) { B.step('prop.setExpression', { layer: layer, path: path, expression: expression }); };
  // keys: [time, value, ease in, ease out] with the eases as influence in percent. o: {sp: straight motion path, linear, hold}
  B.keys = function (layer, path, list, o) {
    o = o || {}; list = list.map(function (k) { return [B.q(k[0]), k[1], k[2], k[3]]; });
    list.forEach(function (k) { B.step('prop.addKey', { layer: layer, path: path, time: k[0], value: k[1] }); });
    var how = { interpolation: o.hold ? 'hold' : o.linear ? 'linear' : 'bezier', keys: list.map(function (k) { return { layer: layer, prop: path, time: k[0] }; }) };
    if (o.sp) how.spatial = 'linear';
    B.step('keys.interpolation', how);
    if (o.hold || o.linear) return;
    list.forEach(function (k, i) {
      if (i) B.step('keys.setEase', { layer: layer, path: path, time: k[0], side: 'in', speed: 0, influence: k[2] || 50 });
      if (i < list.length - 1) B.step('keys.setEase', { layer: layer, path: path, time: k[0], side: 'out', speed: 0, influence: k[3] || 40 });
    });
  };
  B.run = function (extra) {
    var tmp = host.tempDir();
    try {
      host.write(tmp + '/steps.jsonl', steps.map(function (s) { return JSON.stringify(s); }).join('\n') + '\n');
      var r = JSON.parse(host.exec([cli, 'run', '--commands', tmp + '/steps.jsonl', '--json'].concat(extra)));
      return Array.isArray(r) ? r : r.result;
    } finally { host.removeDir(tmp); }
  };
  B.clear = function () { steps = []; };
  return B;
}
function render(host, cli, o, comp, audio) {
  if (o.video) host.exec([cli, 'render', '--project', o.out, '--comp', comp, '--format', 'h264'].concat(audio ? ['--audio', 'on'] : [], ['--out', o.video]));
}

function main(configPath) {
  if (!configPath) throw new Error('Usage: join_videos.js /full/path/config.json');
  var host = makeHost(), o = pick(JSON.parse(host.read(configPath)), { clips: 0, out: 0, video: 0, overwrite: false, name: 'Final Video', width: 1920, height: 1080, fps: 30, fadeOut: 0.4, cli: 0 }, 'config');
  if (!Array.isArray(o.clips) || o.clips.length < 2) throw new Error('"clips" must list at least two clips');
  checkFiles(host, o, o.clips.map(function (c) { return c.project; }));
  var cli = findCli(host, o.cli), B = builder(host, cli, o.fps), s = B.step, T = B.T, q = B.q, now = 0, cards = [];
  var clips = o.clips.map(function (x, i) {
    var c = pick(x, { project: 0, comp: 0, name: 0, from: 0, to: 0, join: 'cut', zoomPoint: 0 }, 'clip');
    if (['cut', 'fade', 'push', 'card'].indexOf(c.join) < 0) throw new Error('"join" must be cut, fade, push or card');
    var found = JSON.parse(host.exec([cli, 'info', '--project', c.project, '--json'])).project.items.filter(function (y) { return y.type === 'Composition' && y.name === c.comp; });
    if (found.length !== 1) throw new Error('Expected one composition named "' + c.comp + '" in ' + c.project + ', found ' + found.length);
    c.size = found[0].size; c.whole = found[0].duration; c.to = c.to || found[0].duration;
    if (!(c.to > c.from) || c.to > found[0].duration + 0.001) throw new Error('"' + c.comp + '" is ' + found[0].duration + 's long; check "from" and "to"');
    c.name = c.name || c.comp; c.start = q(now); now += q(c.to) - q(c.from); c.end = q(now); return c;
  });
  clips.forEach(function (c, i) { if (clips.some(function (d, j) { return j < i && d.name === c.name; })) throw new Error('Two clips are called ' + c.name + '; give one a "name"'); });

  clips.forEach(function (c, i) { if (i && c.join === 'card' && clips[i - 1].whole < clips[i - 1].to + 1.4 - 0.001) throw new Error('"' + clips[i - 1].name + '" must keep playing 1.4s behind the card; set its "to" to ' + (clips[i - 1].whole - 1.4).toFixed(2) + ' or less'); });
  // Trial run, to learn the ids the imported comps get. The real run repeats the same steps, so they match.
  s('comp.new', { name: o.name, width: o.width, height: o.height, frameRate: o.fps, duration: q(now), background: '#000000' });
  clips.forEach(function (c) { s('file.importProject', { path: c.project }); });
  var got = B.run(['--empty', '--save-as', o.out]), missing = [];
  var items = JSON.parse(host.exec([cli, 'info', '--project', o.out, '--json'])).project.items;
  var main = items.filter(function (y) { return y.name === o.name && y.type === 'Composition'; })[0].id;
  clips.forEach(function (c, i) {
    var r = got[i + 1].result; missing = missing.concat(r.missingMedia || []);
    var ids = r.comps.map(function (y) { return typeof y === 'object' ? y.id : y; });
    c.id = items.filter(function (y) { return y.name === c.comp && ids.indexOf(y.id) >= 0; }).map(function (y) { return y.id; })[0];
    if (!c.id) throw new Error('Could not find "' + c.comp + '" after importing it');
  });
  if (missing.length) throw new Error('Missing pictures or sounds: ' + JSON.stringify(missing));

  B.clear(); s('comp.open', { comp: main }); s('comp.setSwitch', { 'switch': 'motionBlur', value: true });
  clips.forEach(function (c, i) {
    var next = clips[i + 1], n = c.name, over = !next || next.join === 'cut' ? 0 : next.join === 'card' ? 1.4 : 4 / o.fps;                // stay a few frames under the next clip
    s('layer.addItem', { item: c.id, time: q(c.start - c.from) }); s('layer.rename', { name: n });
    s('layer.timing', { layers: [n], 'in': c.start, out: q(Math.min(now, c.end + over, c.start - c.from + c.to + over)) });
    var off = q(c.start - c.from), fit = Math.max(o.width / c.size[0], o.height / c.size[1]) * 100, k = function (t) { return t - off; }, S = [], P = [];
    if (fit !== 100) B.set(n, T + 'scale', [fit, fit, 100]);
    if (next && next.join === 'push') {
      var z = c.zoomPoint || [c.size[0] / 2, c.size[1] / 2];
      B.set(n, T + 'anchor', [z[0], z[1], 0]); B.set(n, T + 'position', [(z[0] - c.size[0] / 2) * fit / 100 + o.width / 2, (z[1] - c.size[1] / 2) * fit / 100 + o.height / 2, 0]);
      S.push([k(c.end - 0.3), [fit, fit, 100], 50, 80], [k(c.end + 0.1333), [fit * 3.2, fit * 3.2, 100], 15]);
    }
    if (c.join === 'push') S.unshift([k(c.start), [fit * 0.8, fit * 0.8, 100], 0, 15], [k(c.start + 0.4333), [fit, fit, 100], 80, 50]);
    if (c.join === 'card') {                       // pops out of the clip before as a small card, plays, then fills the frame
      var from = clips[i - 1].zoomPoint || [o.width / 2, o.height / 2], z = function (x) { return [fit * x, fit * x, 100]; }, t0 = k(c.start), edge = n + ' edge';
      s('layer.addMask', { layer: n, shape: 'rounded', rect: [0, 0, c.size[0], c.size[1]], roundness: 44 });
      B.keys(n, 'masks/mask/expansion', [[t0 + 1.1, 0], [t0 + 1.3333, 40]], { linear: true });     // square corners again once it is full screen
      S.push([t0, z(0.03), 0, 20], [t0 + 0.3667, z(0.47), 70, 40], [t0 + 0.5333, z(0.45), 50, 50], [t0 + 0.7333, z(0.45), 50, 60], [t0 + 1.3333, z(1), 80]);
      B.keys(n, T + 'position', [[t0, [from[0], from[1], 0], 0, 20], [t0 + 0.3667, [o.width / 2, o.height * 0.46, 0], 70, 40], [t0 + 0.7333, [o.width / 2, o.height * 0.46, 0], 50, 60], [t0 + 1.3333, [o.width / 2, o.height / 2, 0], 80]], { sp: true });
      s('layer.newSolid', { name: n + ' dim', width: o.width, height: o.height, color: '#000000' });
      B.keys(n + ' dim', T + 'opacity', [[c.start, 0], [c.start + 0.3, 45], [c.start + 1.0, 45], [c.start + 1.3333, 100]], { linear: true });
      s('layer.newShape', { kind: 'rounded', name: edge, size: [c.size[0] + 8, c.size[1] + 8], fill: '#77777a', stroke: '#77777a', strokeWidth: 0 }); B.set(edge, 'contents/group/contents/rect/roundness', 48);
      s('layer.setParent', { layers: [edge], parent: n }); B.set(edge, T + 'position', [c.size[0] / 2, c.size[1] / 2, 0]); B.set(edge, T + 'scale', [100, 100, 100]); s('layer.setSwitch', { layers: [edge], 'switch': 'motionBlur', value: true });
      s('layer.timing', { layers: [n + ' dim', edge], 'in': c.start, out: q(c.start + 1.4) });
      cards.push(n);
    }
    if (S.length) { B.keys(n, T + 'scale', S); s('layer.setSwitch', { layers: [n], 'switch': 'motionBlur', value: true }); }
    if (c.join !== 'cut') P.push([k(c.start), 0], [k(c.start + (c.join === 'push' ? 4 : 8) / o.fps), 100]);
    if (!next && o.fadeOut) P.push([k(now - o.fadeOut), 100], [k(now), 0]);
    if (P.length) B.keys(n, T + 'opacity', P, { linear: true });
  });
  cards.forEach(function (n) { s('layer.arrange', { layers: [n], to: 'front' }); });
  B.run(['--project', o.out, '--save']);
  render(host, cli, o, o.name, false);
  return JSON.stringify({ project: o.out, comp: o.name, video: o.video || null, lasts: q(now), clips: clips.map(function (c) { return { name: c.name, starts: c.start, ends: c.end, offset: q(c.start - c.from) }; }) }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
