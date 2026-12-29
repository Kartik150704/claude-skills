// Builds the "flash burst" effect in EffectCraft: rapid image cuts, then one closing flash of light.
//   osascript -l JavaScript flash_burst.js /full/path/config.json
//   node flash_burst.js /full/path/config.json
// Options are documented in references/flash-burst.md.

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
  if (!configPath) throw new Error('Usage: flash_burst.js /full/path/config.json');
  var host = makeHost();
  var o = pick(JSON.parse(host.read(configPath)), { images: 0, out: 0, project: 0, appendTo: 0, video: 0, overwrite: false,
    name: 'Flash Burst', width: 0, height: 0, fps: 0, subjectSize: 0.8, zoom: 1.06, speed: 1, flash: true,
    flashColor: '#ffffff', glowColor: '#fff1d6', background: '#000000', cli: 0 }, 'config');

  if (!Array.isArray(o.images) || o.images.length < 2) throw new Error('"images" must list at least two images');
  var images = o.images.map(function (x) {
    var im = pick(typeof x === 'string' ? { file: x } : x, { file: 0, subject: 0, scale: 1, seconds: 0 }, 'image');
    if (!im.file || !host.exists(im.file)) throw new Error('Image not found: ' + im.file);
    return im;
  });
  if (!(o.speed > 0)) throw new Error('"speed" must be above 0');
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
    return build(host, o, images, cli, tmp);
  } finally {
    host.removeDir(tmp);
  }
}

function build(host, o, images, cli, tmp) {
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
  var frames = function (seconds) { return Math.max(1, Math.round(seconds / o.speed * fps)); };
  var time = function (f) { return Math.round(f / fps * 1e6) / 1e6; };

  // Pace: a few slightly longer images, then quicker, with a beat on the last one.
  var n = images.length, t = 0;
  images.forEach(function (im, i) {
    im.layer = 'Image ' + (i < 9 ? '0' : '') + (i + 1);
    im.start = t;
    t += frames(im.seconds || (i < n / 3 || i === n - 1 ? 0.1 : 0.0667));
    im.end = t;
  });
  var hit = t, end = o.flash ? hit + frames(0.7) : hit;

  var open = [
    step('comp.new', { name: o.name, width: W, height: H, frameRate: fps, duration: time(end), background: o.background }),
    step('file.import', { paths: images.map(function (im) { return im.file; }) })
  ];
  var base = o.project ? ['--project', o.project] : ['--empty'];

  // Trial import: learn item ids (they repeat on the real run) and image sizes.
  var probe = tmp + '/probe.ecproj';
  var got = runSteps(open, base.concat(['--save-as', probe]));
  var compId = got[0].result.comp, imported = got[1].result;
  if (imported.errors.length || imported.items.length !== n) throw new Error('Import failed: ' + JSON.stringify(imported.errors));
  var sizes = {};
  itemsOf(probe).forEach(function (x) { sizes[x.id] = x.size; });

  var steps = open.slice(), soft = [];
  function keys(layer, path, list, interpolation) {
    list.forEach(function (x) { steps.push(step('prop.addKey', { layer: layer, path: path, time: time(x[0]), value: x[1] })); });
    steps.push(step('keys.interpolation', { interpolation: interpolation || 'linear',
      keys: list.map(function (x) { return { layer: layer, prop: path, time: time(x[0]) }; }) }));
  }

  images.forEach(function (im, i) {
    var id = imported.items[i], w = sizes[id][0], h = sizes[id][1];
    // With "subject" the subject is matched in size across images; otherwise the image covers the frame.
    var scale = (im.subject ? o.subjectSize * Math.min(W, H) / (w * im.subject) : Math.max(W / w, H / h)) * im.scale * 100;
    if (scale * o.zoom > 160) soft.push(im.file);
    steps.push(step('layer.addItem', { item: id, time: 0 }));
    steps.push(step('layer.rename', { name: im.layer }));
    keys(im.layer, 'transform/scale', [[im.start, [scale, scale, 100]], [im.end, [scale * o.zoom, scale * o.zoom, 100]]]);
    steps.push(step('layer.timing', { layers: [im.layer], 'in': time(im.start), out: time(im.end) }));
  });

  if (o.flash) {
    // Built from seconds, but kept strictly increasing so short timings never collide.
    var rise = Math.min(frames(0.0667), images[n - 1].end - images[n - 1].start), from = hit - rise;
    var at = function (list) {
      var last = -1;
      return list.map(function (x) { last = Math.max(last + 1, x[0]); return [last, x[1]]; });
    };
    var G = 'Flash Glow', R = 'effects/#1/', cx = W / 2, cy = H / 2, r = Math.max(W, H) / 1920;
    var edge = function (d) { return [cx + d * r, cy]; };
    steps.push(step('layer.newSolid', { name: G, color: '#ffffff' }));
    steps.push(step('effect.apply', { effect: 'ec.generate.gradientramp', layers: [G] }));
    [['shape', 1], ['start', [cx, cy]], ['startColor', o.glowColor], ['endColor', '#000000']].forEach(function (v) {
      steps.push(step('prop.set', { layer: G, path: R + v[0], value: v[1] }));
    });
    keys(G, R + 'end', at([[from, edge(740)], [hit, edge(1940)], [hit + frames(0.267), edge(1040)], [hit + frames(0.567), edge(290)]]));
    steps.push(step('layer.setBlendMode', { layers: [G], mode: 'Screen' }));
    keys(G, 'transform/opacity', at([[from, 0], [hit, 100], [hit + frames(0.167), 100], [hit + frames(0.567), 0]]));
    steps.push(step('layer.newSolid', { name: 'Flash White', color: o.flashColor }));
    keys('Flash White', 'transform/opacity',
      at([[hit - 1, 0], [hit, 100], [hit + frames(0.1), 100], [hit + frames(0.2), 45], [hit + frames(0.367), 0]]));
  }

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
    startsAt: offset, imagesLast: time(hit), burstLasts: time(end), flashAt: o.flash ? stamp(hit) : null, enlargedImages: soft,
    checkTimes: images.map(function (im) { return stamp(im.start); }).concat(o.flash ? [stamp(hit - 1), stamp(hit), stamp(hit + frames(0.3))] : [])
  }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
