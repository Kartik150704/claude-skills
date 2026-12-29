// Builds the "word swap" effect in EffectCraft: full-screen photos hard-cut on a steady beat behind one
// big word, which stays perfectly still until it changes on the same frame as a photo.
//   osascript -l JavaScript word_swap.js /full/path/config.json
//   node word_swap.js /full/path/config.json
// Options are documented in references/word-swap.md.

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
  if (!configPath) throw new Error('Usage: word_swap.js /full/path/config.json');
  var host = makeHost();
  var o = pick(JSON.parse(host.read(configPath)), { words: 0, out: 0, project: 0, appendTo: 0, video: 0, overwrite: false,
    name: 'Word Swap', width: 0, height: 0, fps: 0, interval: 0.4, font: 0, style: 0, size: 0, tracking: -30,
    color: '#ffffff', darken: 0.22, zoom: 1, background: '#000000', cli: 0 }, 'config');

  if (!Array.isArray(o.words) || !o.words.length) throw new Error('"words" must list at least one word');
  var images = [];
  var words = o.words.map(function (x) {
    var w = pick(x, { text: 0, images: 0 }, 'word');
    if (typeof w.text !== 'string' || !w.text.trim()) throw new Error('Each word needs "text"');
    if (!Array.isArray(w.images) || !w.images.length) throw new Error('"' + w.text + '" needs at least one image');
    w.first = images.length;
    w.images.forEach(function (i) {
      var im = pick(typeof i === 'string' ? { file: i } : i, { file: 0, scale: 1, focus: [0.5, 0.5] }, 'image');
      if (!Array.isArray(im.focus) || im.focus.length !== 2 || !im.focus.every(function (v) { return v >= 0 && v <= 1; })) {
        throw new Error('"focus" must be two numbers from 0 to 1, across and down');
      }
      if (!im.file || !host.exists(im.file)) throw new Error('Image not found: ' + im.file);
      images.push(im);
    });
    w.last = images.length;
    return w;
  });
  if (!(o.interval > 0)) throw new Error('"interval" must be above 0');
  if (!(o.darken >= 0 && o.darken <= 1)) throw new Error('"darken" must be from 0 to 1');
  if (!o.out === !o.project) throw new Error('Give either "out" (new project) or "project" (existing one)');
  if (o.project && !host.exists(o.project)) throw new Error('Project not found: ' + o.project);
  if (o.appendTo && !o.project) throw new Error('"appendTo" needs "project"');
  [o.out, o.video].forEach(function (p) {
    if (p && !o.overwrite && host.exists(p)) throw new Error('Already exists (set "overwrite": true to replace it): ' + p);
  });

  var cli = o.cli || [
    host.home + '/ArtCraft/EffectCraft.app/Contents/MacOS/effectcraft-cli',
    '/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli',
    host.home + '/Applications/EffectCraft.app/Contents/MacOS/effectcraft-cli'
  ].filter(host.exists)[0];
  if (!cli) throw new Error('effectcraft-cli not found; set "cli" to its full path');

  var tmp = host.tempDir();
  try {
    return build(host, o, words, images, cli, tmp);
  } finally {
    host.removeDir(tmp);
  }
}

function build(host, o, words, images, cli, tmp) {
  var runs = 0;
  function runSteps(steps, extra) {
    var file = tmp + '/steps' + (runs++) + '.jsonl';
    host.write(file, steps.map(function (s) { return JSON.stringify(s); }).join('\n') + '\n');
    var r = JSON.parse(host.exec([cli, 'run', '--commands', file, '--json'].concat(extra)));
    return Array.isArray(r) ? r : r.result;
  }
  function step(command, params) { return { command: command, params: params }; }
  function itemsOf(project) { return JSON.parse(host.exec([cli, 'info', '--project', project, '--json'])).project.items; }

  var target = null;
  if (o.project) {
    var existing = itemsOf(o.project);
    if (existing.some(function (x) { return x.name === o.name; })) {
      throw new Error('The project already has an item named "' + o.name + '"; set a different "name"');
    }
    if (o.appendTo) {
      var found = existing.filter(function (x) { return x.type === 'Composition' && x.name === o.appendTo; });
      if (found.length !== 1) throw new Error('Expected one composition named "' + o.appendTo + '", found ' + found.length);
      target = found[0];
    }
  }
  // An appended burst takes the size and frame rate of the comp it joins.
  var W = target ? target.size[0] : o.width || 1920, H = target ? target.size[1] : o.height || 1080;
  var fps = target ? target.frameRate : o.fps || 30;
  var time = function (f) { return Math.round(f / fps * 1e6) / 1e6; };
  // Each cut is placed from the start, so rounding to whole frames never drifts off the beat.
  var cut = function (i) { return Math.round(i * o.interval * fps); };
  var n = images.length, end = cut(n);
  if (cut(1) < 1) throw new Error('"interval" is shorter than one frame');

  // Font: a missing style is replaced silently by EffectCraft, so check it here.
  function hasFont(family, style) {
    var r = runSteps([step('text.fonts', { query: family })], ['--empty'])[0].result;
    return r.families.some(function (f) { return f.family === family && f.styles.indexOf(style) >= 0; });
  }
  var font = o.font || 'General Sans', style = o.style || (o.font ? 'Regular' : 'Semibold');
  if (!hasFont(font, style)) {
    if (o.font || o.style) throw new Error('Font not installed: ' + font + ' ' + style);
    font = 'Inter'; style = 'SemiBold';
  }
  function textStep(name, text, size, pos) {
    return step('layer.newText', { name: name, text: text, font: font, style: style, size: size,
      tracking: o.tracking, fill: o.color, justify: 'center', position: pos });
  }

  // One size for every word: large, then reduced if the widest word would not fit.
  var size = o.size || Math.round(H * 0.315), measure = [step('comp.new', { name: 'm', width: W, height: H, frameRate: fps, duration: 1 })];
  words.forEach(function (w, i) {
    measure.push(textStep('m' + i, w.text, size, [0, 0]));
    measure.push(step('prop.setExpression', { layer: 'm' + i, path: 'transform/position', expression: '[sourceRectAtTime(0,false).width,0]' }));
    measure.push(step('prop.get', { layer: 'm' + i, path: 'transform/position' }));
  });
  var widest = Math.max.apply(null, runSteps(measure, ['--empty']).filter(function (r) { return r.command === 'prop.get'; })
    .map(function (r) { return r.result.evaluated[0]; }));
  if (widest > W * 0.86) size = Math.floor(size * W * 0.86 / widest);

  // Trial import: learn item ids (they repeat on the real run) and image sizes. A photo may be used twice.
  var files = images.map(function (im) { return im.file; }).filter(function (f, i, all) { return all.indexOf(f) === i; });
  var open = [
    step('comp.new', { name: o.name, width: W, height: H, frameRate: fps, duration: time(end), background: o.background }),
    step('file.import', { paths: files })
  ];
  var base = o.project ? ['--project', o.project] : ['--empty'], probe = tmp + '/probe.ecproj';
  var got = runSteps(open, base.concat(['--save-as', probe])), compId = got[0].result.comp, imported = got[1].result;
  if (imported.errors.length || imported.items.length !== files.length) throw new Error('Import failed: ' + JSON.stringify(imported.errors));
  var sizes = {}, soft = [], steps = open.slice();
  itemsOf(probe).forEach(function (x) { sizes[x.id] = x.size; });

  images.forEach(function (im, i) {
    var id = imported.items[files.indexOf(im.file)], L = 'Photo ' + (i < 9 ? '0' : '') + (i + 1), from = time(cut(i)), to = time(cut(i + 1));
    var scale = Math.max(W / sizes[id][0], H / sizes[id][1]) * im.scale * 100;
    if (scale * o.zoom > 160) soft.push(im.file);
    steps.push(step('layer.addItem', { item: id, time: 0 }));
    steps.push(step('layer.rename', { name: L }));
    steps.push(step('prop.set', { layer: L, path: 'transform/scale', value: [scale, scale, 100] }));
    // Move the focus point towards the centre, but never so far that an edge of the photo shows.
    var place = [W, H].map(function (side, a) {
      var length = sizes[id][a] * scale / 100, room = Math.max(0, (length - side) / 2);
      return side / 2 + Math.max(-room, Math.min(room, (0.5 - im.focus[a]) * length));
    });
    steps.push(step('prop.set', { layer: L, path: 'transform/position', value: place }));
    if (o.zoom !== 1) {
      [[from, scale], [to, scale * o.zoom]].forEach(function (k) {
        steps.push(step('prop.addKey', { layer: L, path: 'transform/scale', time: k[0], value: [k[1], k[1], 100] }));
      });
    }
    steps.push(step('layer.timing', { layers: [L], 'in': from, out: to }));
  });
  if (o.darken) {
    steps.push(step('layer.newSolid', { name: 'Darken', color: '#000000' }));
    steps.push(step('prop.set', { layer: 'Darken', path: 'transform/opacity', value: o.darken * 100 }));
  }
  words.forEach(function (w, i) {
    var L = 'Word ' + (i + 1);
    steps.push(textStep(L, w.text, size, [W / 2, H / 2 + size * 0.2]));
    steps.push(step('layer.timing', { layers: [L], 'in': time(cut(w.first)), out: time(cut(w.last)) }));
  });

  if (target) {
    steps.push(step('comp.open', { comp: target.id }));
    steps.push(step('comp.settings', { duration: Math.round((target.duration + time(end)) * 1e6) / 1e6 }));
    steps.push(step('layer.addItem', { item: compId, time: target.duration, index: 1 }));
  }

  // Trial build, so that a failure never touches the real project.
  runSteps(steps, base);
  var file = o.project || o.out, comp = target ? target.name : o.name;
  runSteps(steps, o.project ? base.concat(['--save']) : base.concat(['--save-as', o.out]));
  if (o.video) host.exec([cli, 'render', '--project', file, '--comp', comp, '--format', 'h264', '--out', o.video]);

  var offset = target ? target.duration : 0;
  var stamp = function (f) { return Math.round((offset + f / fps + 0.0001) * 1e4) / 1e4; };
  return JSON.stringify({ project: file, comp: o.name, appendedTo: target ? target.name : null, video: o.video || null,
    startsAt: offset, lasts: time(end), framesPerPhoto: cut(1), font: font + ' ' + style, size: size, enlargedImages: soft,
    checkTimes: images.map(function (_, i) { return stamp(cut(i)); }) }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
