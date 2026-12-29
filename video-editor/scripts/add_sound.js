// Mixes sounds and voice lines into an EffectCraft comp, each on its own layer, timed to the picture.
//   osascript -l JavaScript add_sound.js /full/path/config.json
//   node add_sound.js /full/path/config.json
// Options are documented in references/sound-and-voice.md.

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

function main(configPath) {
  if (!configPath) throw new Error('Usage: add_sound.js /full/path/config.json');
  var host = makeHost();
  var o = pick(JSON.parse(host.read(configPath)), { project: 0, comp: 0, out: 0, video: 0, overwrite: false, duration: 0, cues: 0, cli: 0 }, 'config');
  if (!o.project || !host.exists(o.project)) throw new Error('Project not found: ' + o.project);
  if (!o.comp) throw new Error('"comp" must name the composition to add sound to');
  if (!o.out) throw new Error('"out" must name the project to save');
  if (!Array.isArray(o.cues) || !o.cues.length) throw new Error('"cues" must list at least one sound');
  [o.out, o.video].forEach(function (p) {
    if (p && !o.overwrite && host.exists(p)) throw new Error('Already exists (set "overwrite": true to replace it): ' + p);
  });
  var cli = o.cli || [
    host.home + '/ArtCraft/EffectCraft.app/Contents/MacOS/effectcraft-cli',
    '/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli',
    host.home + '/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli'
  ].filter(host.exists)[0];
  if (!cli) throw new Error('effectcraft-cli not found; set "cli" to its full path');

  var items = JSON.parse(host.exec([cli, 'info', '--project', o.project, '--json'])).project.items;
  var found = items.filter(function (x) { return x.type === 'Composition' && x.name === o.comp; });
  if (found.length !== 1) throw new Error('Expected one composition named "' + o.comp + '", found ' + found.length);
  var comp = found[0], fps = comp.frameRate, end = o.duration || comp.duration;
  var snap = function (t) { return Math.round(Math.round(t * fps) / fps * 1e6) / 1e6; };

  // One cue can play at several moments; each becomes a layer.
  var layers = [], files = [], names = {};
  o.cues.forEach(function (x) {
    var c = pick(x, { name: 0, file: 0, at: 0, from: 0, to: 0, level: 0 }, 'cue');
    if (!c.name) throw new Error('Each cue needs a "name"');
    if (!c.file || !host.exists(c.file)) throw new Error('Sound not found: ' + c.file);
    if (files.indexOf(c.file) < 0) files.push(c.file);
    var times = Array.isArray(c.at) ? c.at : [c.at];
    times.forEach(function (at, i) {
      var name = 'Sound ' + c.name + (times.length > 1 ? ' ' + (i + 1) : '');
      if (names[name]) throw new Error('Two cues are named "' + c.name + '"');
      names[name] = true;
      if (!(at >= 0 && at < end)) throw new Error('"' + c.name + '" starts at ' + at + 's, outside the ' + end + 's video');
      if (c.from > at) throw new Error('"' + c.name + '": "from" cannot be later than "at"; trim the sound file instead');
      layers.push({ name: name, file: c.file, at: at, from: c.from, to: c.to, level: c.level });
    });
  });

  var tmp = host.tempDir();
  try {
    var runs = 0;
    var run = function (steps, extra) {
      var file = tmp + '/steps' + (runs++) + '.jsonl';
      host.write(file, steps.map(function (s) { return JSON.stringify({ command: s[0], params: s[1] }); }).join('\n') + '\n');
      var r = JSON.parse(host.exec([cli, 'run', '--commands', file, '--json', '--project', o.project].concat(extra)));
      return Array.isArray(r) ? r : r.result;
    };
    var steps = [['comp.open', { comp: comp.id }]];
    if (o.duration) steps.push(['comp.settings', { duration: o.duration }]);
    steps.push(['file.import', { paths: files }]);
    var got = run(steps, []), imported = got[got.length - 1].result;   // trial import, to learn the item ids
    if (imported.errors.length || imported.items.length !== files.length) throw new Error('Import failed: ' + JSON.stringify(imported.errors));

    layers.forEach(function (l) {
      steps.push(['layer.addItem', { item: imported.items[files.indexOf(l.file)], time: snap(l.at - l.from) }]);
      steps.push(['layer.rename', { name: l.name }]);
      if (l.from || l.to) steps.push(['layer.timing', { layers: [l.name], 'in': snap(l.at), out: snap(Math.min(end, l.at + (l.to || 1e6) - l.from)) }]);
      var path = 'audio/levels';
      if (!Array.isArray(l.level)) { steps.push(['prop.set', { layer: l.name, path: path, value: [l.level, l.level] }]); return; }
      var keys = l.level.map(function (k) { return { t: snap(k[0] + l.from), v: [k[1], k[1]] }; });
      keys.forEach(function (k) { steps.push(['prop.addKey', { layer: l.name, path: path, time: k.t, value: k.v }]); });
      steps.push(['keys.interpolation', { interpolation: 'linear', keys: keys.map(function (k) { return { layer: l.name, prop: path, time: k.t }; }) }]);
    });
    if (layers.some(function (l) { return l.to && l.to <= l.from; })) throw new Error('"to" must be later than "from"');
    run(steps, ['--save-as', o.out]);
  } finally {
    host.removeDir(tmp);
  }
  if (o.video) host.exec([cli, 'render', '--project', o.out, '--comp', o.comp, '--format', 'h264', '--audio', 'on', '--out', o.video]);
  return JSON.stringify({ project: o.out, comp: o.comp, video: o.video || null, lasts: end, soundLayers: layers.length }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
