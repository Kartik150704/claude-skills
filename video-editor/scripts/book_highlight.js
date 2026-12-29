// Builds the "book highlight" effect: one word stays locked in the centre, highlighted, while the book page
// around it changes again and again. Pages are typeset in VectorCraft (book_pages.js) and cut in EffectCraft.
//   osascript -l JavaScript book_highlight.js /full/path/config.json          (macOS only: draw.js needs osascript)
// Options are documented in references/book-highlight.md.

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

function pick(given, known, what) {
  var o = {};
  Object.keys(given).forEach(function (k) { if (!(k in known)) throw new Error('Unknown ' + what + ' option: ' + k); });
  Object.keys(known).forEach(function (k) { o[k] = k in given ? given[k] : known[k]; });
  return o;
}

// The looks. col: line length in ems; at: where in its line the word falls (0-1); fold: side of the book's fold.
var CREAM = ['#fbf4e2', '#f2e8cf', '#d9c8a4'], WHITE = ['#fdfcf8', '#f4f1ea', '#d8d2c6'], OLD = ['#f1dfb6', '#e4cd9b', '#bb9b62'],
    IVORY = ['#f8efdc', '#ecdfc4', '#cdb990'], NEWS = ['#efebe1', '#e3ddcf', '#c2b9a5'], ROSE = ['#f8ece0', '#eedccb', '#d0b59c'];
var STYLES = {
  novel:      { font: 'Baskerville', paper: CREAM, ink: '#1f1812', leading: 1.42, col: 25, at: 0.42, tilt: -1.6 },
  modern:     { font: 'Georgia', paper: WHITE, ink: '#1a1a1c', leading: 1.5, col: 24, at: 0.12, tilt: 1.2, fold: 'left' },
  antique:    { font: 'Hoefler Text', bold: 'Black', paper: OLD, ink: '#33200f', leading: 1.34, col: 26, at: 0.55, tilt: 2.4 },
  chapter:    { font: 'Didot', kind: 'heading', paper: WHITE, ink: '#161414', leading: 1.5, col: 27, body: 0.5, tilt: -0.8 },
  textbook:   { font: 'Times New Roman', paper: WHITE, ink: '#151517', leading: 1.3, col: 27, at: 0.88, tilt: -2.2, fold: 'right' },
  typewriter: { font: 'American Typewriter', paper: IVORY, ink: '#2a2622', leading: 1.6, col: 27, at: 0.45, tilt: 1.8 },
  dictionary: { font: 'Times New Roman', paper: ROSE, ink: '#1b1512', leading: 1.22, col: 15, at: 0.08, tilt: 0.9, indent: -1, columns: true },
  essay:      { font: 'Palatino', paper: CREAM, ink: '#221a14', leading: 1.48, col: 25, at: 0.6, tilt: -2.8 },
  newspaper:  { font: 'Charter', style: 'Roman', bold: 'Black', paper: NEWS, ink: '#242321', leading: 1.26, col: 14, at: 0.5, tilt: 2, columns: true },
  poster:     { font: 'Big Caslon', style: 'Medium', bold: 'Medium', kind: 'heading', paper: OLD, ink: '#2c190b', leading: 1.42, col: 26, body: 0.46, tilt: 1.4 },
  journal:    { font: 'Cochin', paper: IVORY, ink: '#2a1d17', leading: 1.42, col: 26, at: 0.3, tilt: -1.2 },
  classic:    { font: 'Bodoni 72', bold: 'Bold', italic: 'Book Italic', style: 'Book', paper: CREAM, ink: '#17120f', leading: 1.36, col: 26, at: 0.5, tilt: 0 }
};
// Neutral sentences that fill the page around each passage. Original text, safe to publish.
var FILLER = [
  'The lamp had burned low by the time she turned the page, and for a while nobody in the room said anything at all. Outside, the rain had settled into a steady rhythm against the glass.',
  'It is easy to forget how slowly such ideas travel. A letter took three weeks to cross the sea, and an argument could last for most of a lifetime before anyone thought to settle it.',
  'He kept a small notebook in his coat and wrote in it whenever the train stopped. Most of the entries were short, and a few of them were only a time and the name of a station.',
  'What we notice first is seldom what matters most. The eye goes to movement, then to colour, and only later, if there is patience left, to the quiet shape that holds the rest together.',
  'By evening the market had emptied and the last of the carts rolled down towards the river. Someone was singing two streets away, and the sound carried further than it should have.',
  'Several of these observations were later repeated under better conditions, with much the same result. The difference was small, but it appeared every time, and it always pointed the same way.',
  'There were houses on that road which had stood empty for years, and the children knew each of them by a different story. None of the stories agreed, which made them easier to believe.'
];

function main(configPath) {
  if (!configPath) throw new Error('Usage: book_highlight.js /full/path/config.json');
  if (IS_NODE) throw new Error('Run this with osascript -l JavaScript: the drawing step needs it');
  var host = makeHost(), skills = host.home + '/.claude/skills';
  var o = pick(JSON.parse(host.read(configPath)), { word: 0, pages: 0, out: 0, assets: 0, video: 0, overwrite: false, reuse: false,
    name: 'Book Highlight', width: 1920, height: 1080, fps: 30, first: 0.9, interval: 0.13, last: 1.1, swipe: true, zoom: 1.12,
    wordWidth: 0, marker: '#ffe21f', markerEdge: '#f0b400', markerOpacity: 0.95, focus: 1, grain: 28, light: 1, tilt: 1,
    drawScript: skills + '/vectorcraft/scripts/draw.js', pageScript: skills + '/video-editor/scripts/book_pages.js', cli: 0 }, 'config');
  if (typeof o.word !== 'string' || !/^\S+$/.test(o.word)) throw new Error('"word" must be one word');
  if (!Array.isArray(o.pages) || o.pages.length < 2) throw new Error('"pages" must list at least two passages');
  if (!o.out || o.out[0] !== '/') throw new Error('"out" must be the full path of the project to create');
  if (!(o.interval > 0 && o.first > 0 && o.last > 0)) throw new Error('"first", "interval" and "last" must be above 0');
  [o.drawScript, o.pageScript].forEach(function (p) { if (!host.exists(p)) throw new Error('Not found: ' + p); });
  [o.out, o.video].forEach(function (p) { if (p && !o.overwrite && host.exists(p)) throw new Error('Already exists (set "overwrite": true to replace it): ' + p); });
  var cli = o.cli || ['/ArtCraft', '/Applications'].map(function (d) { return host.home + d + '/EffectCraft.app/Contents/MacOS/effectcraft-cli'; })
    .concat('/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli').filter(host.exists)[0];
  if (!cli) throw new Error('effectcraft-cli not found; set "cli" to its full path');

  var names = Object.keys(STYLES);
  var pages = o.pages.map(function (x, i) {
    var g = pick(typeof x === 'string' ? { text: x } : x, { text: 0, look: names[i % names.length], heading: 0, label: 0, before: 0, after: 0, font: 0, tilt: null }, 'page');
    if (!STYLES[g.look]) throw new Error('Unknown look "' + g.look + '"; use one of ' + names.join(', '));
    if (!g.text) throw new Error('Page ' + (i + 1) + ' needs "text"');
    var p = { style: 'Regular', bold: 'Bold', italic: 'Italic', indent: 1.3 }, s = STYLES[g.look];
    Object.keys(s).forEach(function (k) { p[k] = s[k]; });
    ['text', 'heading', 'label', 'before', 'after', 'font'].forEach(function (k) { if (g[k]) p[k] = g[k]; });
    if (g.font) { p.style = 'Regular'; p.bold = 'Bold'; p.italic = 'Italic'; }
    if (g.tilt !== null) p.tilt = g.tilt;
    return p;
  });
  // Large enough to read as the subject, small enough to keep several lines of the page around it.
  var short = Math.min(o.width, o.height), wordWidth = o.wordWidth || Math.round(Math.min(o.width * 0.55, Math.max(short * 0.27, short * 0.068 * o.word.length)));
  var assets = o.assets || o.out.replace(/\.ecproj$/, '') + ' pages';
  var tmp = host.tempDir();
  try {
    var spec = { word: o.word, width: o.width, height: o.height, wordWidth: wordWidth, marker: o.marker, markerEdge: o.markerEdge, focus: o.focus,
      grain: o.grain, scale: 1.4, filler: FILLER, pages: pages };
    var drawn = assets + '/pages.json', report;
    if (o.reuse && host.exists(drawn)) report = JSON.parse(host.read(drawn));
    else {
      // Drawing is the slow part, so three copies of VectorCraft share the pages.
      var workers = Math.min(3, pages.length), jobs = [], q = function (s) { return "'" + String(s).replace(/'/g, "'\\''") + "'"; };
      spec.workers = workers;
      for (var w = 0; w < workers; w++) {
        spec.worker = w; host.write(tmp + '/art' + w + '.js', 'var SPEC = ' + JSON.stringify(spec) + ';\n' + host.read(o.pageScript));
        jobs.push('osascript -l JavaScript ' + [o.drawScript, tmp + '/art' + w + '.js', assets].map(q).join(' ') + ' > ' + q(tmp + '/r' + w) + ' 2> ' + q(tmp + '/e' + w) + ' &');
      }
      host.exec(['bash', '-c', jobs.join(' ') + ' wait']);
      report = { pages: [], warnings: [] };
      for (w = 0; w < workers; w++) {
        var text = host.read(tmp + '/r' + w); if (!text.trim()) throw new Error('Drawing failed: ' + host.read(tmp + '/e' + w));
        JSON.parse(text).warnings.forEach(function (m) {
          if (m.indexOf('REPORT ') !== 0) { report.warnings.push(m); return; }
          var part = JSON.parse(m.slice(7)); report.pageWidth = part.pageWidth; report.pageHeight = part.pageHeight;
          part.pages.forEach(function (x) { report.pages[x.index] = x; });
        });
      }
      host.write(drawn, JSON.stringify(report));
    }
    if (report.pages.length !== pages.length) throw new Error('The saved pages do not match this config; set "reuse" to false');
    return build(host, o, pages, report, assets, cli, tmp);
  } finally { host.removeDir(tmp); }
}

function build(host, o, pages, report, assets, cli, tmp) {
  var W = o.width, H = o.height, fps = o.fps, n = pages.length, T = 'transform/', steps = [];
  function add(command, params) { steps.push({ command: command, params: params }); }
  function sec(f) { return Math.round(f / fps * 1e6) / 1e6; }
  function runSteps(list, extra) {
    host.write(tmp + '/steps.jsonl', list.map(function (s) { return JSON.stringify(s); }).join('\n') + '\n');
    var r = JSON.parse(host.exec([cli, 'run', '--commands', tmp + '/steps.jsonl', '--json'].concat(extra))); return Array.isArray(r) ? r : r.result;
  }
  // The first page holds, the cuts then speed up a little, and the last page holds.
  var cuts = [0], t = o.first;
  for (var i = 1; i < n; i++) { cuts.push(Math.max(cuts[i - 1] + 1, Math.round(t * fps))); t += o.interval * (n > 3 ? 1.35 - 0.6 * (i - 1) / (n - 2) : 1); }
  var end = cuts[n - 1] + Math.round(o.last * fps), burst = cuts[n - 1];
  cuts.push(end);
  var two = function (i) { return (i < 9 ? '0' : '') + (i + 1); }, files = [];
  pages.forEach(function (_, i) { files.push(assets + '/page-' + two(i) + '.png', assets + '/marker-' + two(i) + '.png'); });
  files.push(assets + '/light.png');

  var open = [{ command: 'comp.new', params: { name: o.name, width: W, height: H, frameRate: fps, duration: sec(end), background: '#000000' } },
    { command: 'file.import', params: { paths: files } }];
  var got = runSteps(open, ['--empty', '--save-as', tmp + '/probe.ecproj'])[1].result;
  if (got.errors.length || got.items.length !== files.length) throw new Error('Import failed: ' + JSON.stringify(got.errors));
  var px = {}; JSON.parse(host.exec([cli, 'info', '--project', tmp + '/probe.ecproj', '--json'])).project.items.forEach(function (x) { px[x.id] = x.size; });
  steps = open.slice();
  add('layer.newNull', { name: 'Camera' });
  add('prop.set', { layer: 'Camera', path: T + 'anchor', value: [0, 0, 0] });
  add('prop.set', { layer: 'Camera', path: T + 'position', value: [W / 2, H / 2, 0] });
  function place(k, name, x, y, deg, wide) {
    var id = got.items[k], sc = wide / px[id][0] * 100;
    add('layer.addItem', { item: id, time: 0 }); add('layer.rename', { name: name });
    add('layer.setParent', { layers: [name], parent: 'Camera', compensate: false });
    add('prop.set', { layer: name, path: T + 'position', value: [x, y, 0] });
    add('prop.set', { layer: name, path: T + 'scale', value: [sc, sc, 100] });
    add('prop.set', { layer: name, path: T + 'rotation', value: deg });
  }
  var sw = o.swipe ? [Math.round(o.first * 0.3 * fps), Math.round(o.first * 0.72 * fps)] : null;
  pages.forEach(function (p, i) {
    var deg = p.tilt * o.tilt, a = deg * Math.PI / 180, r = report.pages[i], span = { 'in': sec(cuts[i]), out: sec(cuts[i + 1]) };
    place(i * 2, 'Page ' + two(i), 0, 0, deg, report.pageWidth);
    place(i * 2 + 1, 'Highlight ' + two(i), -Math.sin(a) * r.markerY, Math.cos(a) * r.markerY, deg, r.markerWidth);
    add('layer.setBlendMode', { layers: ['Highlight ' + two(i)], mode: 'Multiply' });
    add('prop.set', { layer: 'Highlight ' + two(i), path: T + 'opacity', value: o.markerOpacity * 100 });
    ['Page ', 'Highlight '].forEach(function (k) { add('layer.timing', { layers: [k + two(i)], 'in': span['in'], out: span.out }); });
    if (i === 0 && sw) {                                               // the first highlight is drawn on, left to right
      add('layer.newSolid', { name: 'Swipe', color: '#ffffff' });
      add('layer.setParent', { layers: ['Swipe'], parent: 'Camera', compensate: false });
      add('prop.set', { layer: 'Swipe', path: T + 'rotation', value: 0 });
      [[sw[0], -W / 2 - r.markerWidth / 2], [sw[1], -W / 2 + r.markerWidth / 2]].forEach(function (k) { add('prop.addKey', { layer: 'Swipe', path: T + 'position', time: sec(k[0]), value: [k[1], 0, 0] }); });
      add('keys.setEase', { layer: 'Swipe', path: T + 'position', time: sec(sw[0]), side: 'out', speed: 0, influence: 25 });
      add('keys.setEase', { layer: 'Swipe', path: T + 'position', time: sec(sw[1]), side: 'in', speed: 0, influence: 60 });
      add('layer.timing', { layers: ['Swipe'], 'in': 0, out: span.out });
      add('layer.setTrackMatte', { layers: ['Highlight 01'], matte: 'Swipe', kind: 'alpha' });
    }
  });
  // One unbroken push-in, quicker while the pages fly past.
  var z = o.zoom - 1;
  [[0, 0], [cuts[1], 0.2], [burst, 0.8], [end, 1]].forEach(function (k) { var v = 100 * (1 + z * k[1]); add('prop.addKey', { layer: 'Camera', path: T + 'scale', time: sec(k[0]), value: [v, v, 100] }); });
  if (o.light) {
    add('layer.addItem', { item: got.items[files.length - 1], time: 0 }); add('layer.rename', { name: 'Light' });
    add('prop.set', { layer: 'Light', path: T + 'scale', value: [W / px[got.items[files.length - 1]][0] * 100, H / px[got.items[files.length - 1]][1] * 100, 100] });
    add('prop.set', { layer: 'Light', path: T + 'opacity', value: Math.min(100, o.light * 100) });
  }
  runSteps(steps, ['--empty', '--save-as', o.out]);
  if (o.video) host.exec([cli, 'render', '--project', o.out, '--comp', o.name, '--format', 'h264', '--out', o.video]);
  return JSON.stringify({ project: o.out, comp: o.name, video: o.video || null, assets: assets, lasts: sec(end), swipe: sw && sw.map(sec),
    cutTimes: cuts.slice(0, n).map(sec), checkTimes: cuts.slice(0, n).map(function (c) { return Math.round((c / fps + 0.0001) * 1e4) / 1e4; }),
    textSizes: report.pages.map(function (p) { return p.size; }), warnings: report.warnings }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
