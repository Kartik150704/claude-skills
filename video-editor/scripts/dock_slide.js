// Builds the "dock slide" effect in EffectCraft: the camera rushes along a dock of app icons, stops on one,
// the icon hops, and its badge counts up.
//   osascript -l JavaScript dock_slide.js /full/path/config.json
// macOS only (it measures the pictures with sips).
// Options are documented in references/dock-slide.md.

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
  if (!configPath) throw new Error('Usage: dock_slide.js /full/path/config.json');
  var host = makeHost(), o = pick(JSON.parse(host.read(configPath)), { icons: 0, stopAt: 0, iconBody: 0.795, badges: 0, wallpaper: 0, focus: [0.5, 0.7], running: [], cursor: 0,
    out: 0, video: 0, overwrite: false, name: 'Dock Slide', glass: '#2a2533', cli: 0 }, 'config');
  if (!Array.isArray(o.icons) || o.icons.length < 5) throw new Error('"icons" must list at least 5 square PNG files, left to right');
  var base = function (p) { return p.split('/').pop(); }, bare = function (p) { return base(p).replace(/\.[^.]+$/, ''); };
  var names = o.icons.map(bare), stop = names.indexOf(o.stopAt);
  if (stop < 0) throw new Error('"stopAt" must be one of: ' + names.join(', '));
  if (stop < 3 || stop > names.length - 3) throw new Error('Put at least 3 icons before the one it stops on, and 2 after it');
  names.forEach(function (n, i) { if (names.indexOf(n) !== i) throw new Error('Two icons are named ' + n); });
  o.running.forEach(function (n) { if (names.indexOf(n) < 0) throw new Error('"running" names an unknown icon: ' + n); });
  if (o.badges && o.badges.length !== 2) throw new Error('"badges" must be [before, after]');
  if (!/\.(png|jpe?g)$/i.test(o.wallpaper || '')) throw new Error('"wallpaper" must be a PNG or JPEG (EffectCraft cannot open HEIC; convert it with sips)');
  var files = o.icons.concat(o.badges || [], [o.wallpaper], o.cursor ? [o.cursor] : []); checkFiles(host, o, files);
  var size = function (p) { var m = host.exec(['sips', '-g', 'pixelWidth', '-g', 'pixelHeight', p]).match(/\d+(?=\s*$|\n)/g); return [+m[m.length - 2], +m[m.length - 1]]; };
  var F = 30, END = 5, cli = findCli(host, o.cli), B = builder(host, cli, F), s = B.step, set = B.set, keys = B.keys, T = B.T;

  // World units: icons sit 380 apart on y = 0, and 1 unit is 1 pixel at camera scale 100.
  var GAP = 380, X = stop * GAP, last = (names.length - 1) * GAP, x0 = Math.min(640, X - 900), wp = size(o.wallpaper);
  var need = [x0 - 1300, Math.max(X + 1250, x0 + 1300), -960, 640], fx = o.focus[0], fy = o.focus[1], fY = -160;
  var k = Math.max((X - need[0]) / (fx * wp[0]), (need[1] - X) / ((1 - fx) * wp[0]), (fY - need[2]) / (fy * wp[1]), (need[3] - fY) / ((1 - fy) * wp[1]));
  if (!isFinite(k) || k <= 0) throw new Error('"focus" values must be between 0 and 1');
  var wx = X + (0.5 - fx) * wp[0] * k, wy = fY + (0.5 - fy) * wp[1] * k;

  // Frosted glass: a blurred copy of the wallpaper behind the dock, in its own small comp, cut to the dock's outline.
  var dw = last + 560, dcx = last / 2, dcy = 10, gw = Math.round(dw / 4), gh = 100;
  s('comp.new', { name: 'Frosted Glass', width: gw, height: gh, frameRate: F, duration: END, background: '#000000' });
  s('file.import', { paths: files });
  s('layer.addItem', { item: base(o.wallpaper), time: 0 }); s('layer.rename', { name: 'Blurred' });
  set('Blurred', T + 'position', [(wx - dcx) / 4 + gw / 2, (wy - dcy) / 4 + gh / 2, 0]); set('Blurred', T + 'scale', [k * 25, k * 25, 100]);
  s('effect.apply', { effect: 'Gaussian Blur', layers: ['Blurred'] }); set('Blurred', 'effects/#1/blurriness', 26);

  s('comp.new', { name: o.name, width: 1920, height: 1080, frameRate: F, duration: END, background: '#000000' });
  s('comp.setSwitch', { 'switch': 'motionBlur', value: true });
  s('layer.newNull', { name: 'Camera' }); set('Camera', T + 'anchor', [0, 0, 0]); set('Camera', T + 'position', [960, 540, 0]);
  function own(n, x, y, sc, parent) { s('layer.setParent', { layers: [n], parent: parent || 'Camera' }); set(n, T + 'position', [x, y, 0]); set(n, T + 'scale', [sc, sc, 100]); set(n, T + 'rotation', 0); s('layer.setSwitch', { layers: [n], 'switch': 'motionBlur', value: true }); }
  function put(item, n, x, y, sc, parent) { s('layer.addItem', { item: item, time: 0 }); s('layer.rename', { name: n }); own(n, x, y, sc, parent); }
  function shape(kind, n, x, y, w, h, fill, opacity, stroke) { s('layer.newShape', { kind: kind, name: n, size: [w, h], fill: fill || '#ffffff', stroke: stroke || fill, strokeWidth: stroke ? 3 : 0 }); own(n, x, y, 100); set(n, T + 'opacity', opacity); if (kind === 'rounded') set(n, 'contents/group/contents/rect/roundness', 96); }
  put(base(o.wallpaper), 'Wallpaper', wx, wy, k * 100);
  put('Frosted Glass', 'Glass', dcx, dcy, 400); s('layer.addMask', { layer: 'Glass', shape: 'rounded', rect: [0, 0, gw, gh], roundness: 24 });
  shape('rounded', 'Dock tint', dcx, dcy, dw, 400, o.glass, 50);
  o.running.forEach(function (n) { shape('ellipse', 'Dot ' + n, names.indexOf(n) * GAP, 184, 16, 16, '#ffffff', 80); });
  var px = o.icons.map(function (p) { return size(p)[0]; });
  names.forEach(function (n, i) { put(base(o.icons[i]), n, i * GAP, 0, 293 / (px[i] * o.iconBody) * 100); });

  // The ride: quick start, long glide, slight overshoot, settle. Then the icon hops twice.
  keys('Camera', T + 'anchor', [[0, [x0, -150, 0], 0, 38], [1.85, [X + 46, -215, 0], 82, 30], [2.3, [X, -220, 0], 60]], { sp: true });
  keys('Camera', T + 'scale', [[0, [76, 76, 100], 0, 50], [2.05, [104, 104, 100], 75, 40], [END, [110, 110, 100], 40]]);
  var I = names[stop], CLICK = 3.1, H = o.cursor ? CLICK + 0.1 : 2.3;                                    // with a cursor, the icon hops because it was clicked
  keys(I, T + 'position', [[H, [X, 0, 0], 0, 20], [H + 0.2, [X, -112, 0], 70, 70], [H + 0.4, [X, 0, 0], 15, 15], [H + 0.5667, [X, -48, 0], 70, 70], [H + 0.7333, [X, 0, 0], 20]], { sp: true });
  if (o.badges) {
    var side = px[stop], edge = side * (1 - o.iconBody) / 2, bs = 106 / (size(o.badges[0])[0] * 0.8) / (293 / (side * o.iconBody)) * 100;
    put(base(o.badges[0]), 'Badge before', side - edge - side * 0.014, edge + side * 0.022, bs, I); put(base(o.badges[1]), 'Badge after', side - edge - side * 0.014, edge + side * 0.022, bs, I);
    s('layer.timing', { layers: ['Badge before'], 'in': 0, out: B.q(H + 0.2) }); s('layer.timing', { layers: ['Badge after'], 'in': B.q(H + 0.2), out: END });
    keys('Badge after', T + 'scale', [[H + 0.2, [bs * 0.35, bs * 0.35, 100], 0, 20], [H + 0.3333, [bs * 1.29, bs * 1.29, 100], 60, 40], [H + 0.5333, [bs, bs, 100], 50]]);
  }
  if (o.cursor) {                                                          // curves in from the lower right, clicks the icon, then drifts off
    var cs = size(o.cursor)[0], k1 = 150 / cs * 100, tip = [cs * 0.25, cs * 0.15, 0], at = [972, 800, 0], ic = 293 / (px[stop] * o.iconBody) * 100;
    s('layer.addItem', { item: base(o.cursor), time: 0 }); s('layer.rename', { name: 'Cursor' }); set('Cursor', T + 'anchor', tip); s('layer.setSwitch', { layers: ['Cursor'], 'switch': 'motionBlur', value: true });
    var path = [[1.9667, [1560, 1190, 0], 50, 25, null, [150, -250, 0]], [CLICK - 0.1333, at, 72, 40, [190, -30, 0], [0, 0, 0]], [CLICK + 0.3, at, 50, 45, [0, 0, 0], [20, 30, 0]], [CLICK + 1.2, [1090, 900, 0], 65, 0, [-40, -20, 0], null]];
    keys('Cursor', T + 'position', path, { sp: true });
    path.forEach(function (k) { var p = { layer: 'Cursor', path: T + 'position', time: B.q(k[0]), 'break': true }; if (k[4]) p['in'] = k[4]; if (k[5]) p.out = k[5]; s('keys.setSpatialTangents', p); });
    keys('Cursor', T + 'scale', [[CLICK - 0.1, [k1, k1, 100], 50, 40], [CLICK, [k1 * 0.83, k1 * 0.83, 100], 60, 40], [CLICK + 0.1667, [k1, k1, 100], 60]]);
    keys(I, T + 'scale', [[CLICK - 0.0667, [ic, ic, 100], 50, 40], [CLICK, [ic * 0.9, ic * 0.9, 100], 60, 40], [CLICK + 0.1333, [ic, ic, 100], 60]]);
  }
  B.run(['--empty', '--save-as', o.out]);
  render(host, cli, o, o.name, false);
  return JSON.stringify({ project: o.out, comp: o.name, video: o.video || null, lasts: END, fastest: 0.65, stops: 2.3, click: o.cursor ? CLICK : null, badge: o.badges ? B.q(H + 0.2) : null, lands: [B.q(H + 0.4), B.q(H + 0.7333)], zoomPoint: [960, 780],
    wallpaperScale: Math.round(k * 100) + '%', checkTimes: [0, 0.65, 1.85, 2.6333, 4.9] }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
