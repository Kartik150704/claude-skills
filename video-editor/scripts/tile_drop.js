// Builds the "tile drop" effect in EffectCraft: an image breaks into 3x3 tiles that fall away,
// the middle one last, and the view zooms through its gap into the next image.
//   osascript -l JavaScript tile_drop.js /full/path/config.json
//   node tile_drop.js /full/path/config.json
// Options are documented in references/tile-drop.md.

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
  if (!configPath) throw new Error('Usage: tile_drop.js /full/path/config.json');
  var host = makeHost();
  var o = pick(JSON.parse(host.read(configPath)), { images: 0, out: 0, project: 0, appendTo: 0, video: 0, overwrite: false,
    name: 'Tile Drop', width: 0, height: 0, fps: 0, subjectSize: 0.8, push: 1.05, speed: 1,
    gap: 0.06, spin: 12, order: 0, endHold: 1, motionBlur: true, background: '#000000', cli: 0 }, 'config');

  if (!Array.isArray(o.images) || o.images.length < 2) throw new Error('"images" must list at least two images');
  var images = o.images.map(function (x) {
    var im = pick(typeof x === 'string' ? { file: x } : x, { file: 0, subject: 0, scale: 1, seconds: 0 }, 'image');
    if (!im.file || !host.exists(im.file)) throw new Error('Image not found: ' + im.file);
    return im;
  });
  if (!(o.speed > 0)) throw new Error('"speed" must be above 0');
  if (!(o.gap >= 0 && o.gap < 0.5)) throw new Error('"gap" must be from 0 to below 0.5');
  o.order = o.order || [7, 9, 8, 4, 6, 1, 3, 2];
  if (o.order.slice().sort().join() !== '1,2,3,4,6,7,8,9') {
    throw new Error('"order" must list tiles 1, 2, 3, 4, 6, 7, 8 and 9 once each (5 is the middle and always falls last)');
  }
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
  var W = target ? target.size[0] : o.width || 1920, H = target ? target.size[1] : o.height || 1080;
  var fps = target ? target.frameRate : o.fps || 30;
  var frames = function (seconds) { return Math.max(1, Math.round(seconds / o.speed * fps)); };
  var time = function (f) { return Math.round(f / fps * 1e6) / 1e6; };
  var tw = W / 3, th = H / 3, n = images.length;

  // One gravity for every tile: the time to fall grows with the square root of the distance.
  var far = H + th * 0.5;
  function fall(row) {
    var distance = H - (row + 0.5) * th + th;
    return { distance: distance, frames: Math.max(2, Math.round(frames(0.55) * Math.sqrt(distance / far))) };
  }

  // Timing. Each image: appears in the gap, zooms to full, holds, cracks, falls.
  var zoomed = 0;
  images.forEach(function (im, i) {
    im.name = o.name + ' Image ' + (i + 1);
    im.full = zoomed;
    if (i === 0) im.appear = 0;
    if (i === n - 1) { im.end = zoomed + frames(im.seconds || o.endHold); return; }
    im.crack = zoomed + frames(im.seconds || 0.5);
    var first = im.crack + frames(0.3);
    im.drops = o.order.map(function (_, k) { return first + Math.round(k * 0.083 / o.speed * fps); });
    im.middle = im.drops[7] + frames(0.45);
    im.end = im.middle + fall(1).frames;
    images[i + 1].appear = im.middle;
    images[i + 1].zoom = im.middle + frames(0.2);
    zoomed = images[i + 1].zoom + frames(0.6);
    im.end = Math.max(im.end, im.drops[7] + fall(0).frames);
  });
  var end = images[n - 1].end;

  // Trial import: learn item ids (they repeat on the real run) and image sizes.
  var open = [step('file.import', { paths: images.map(function (im) { return im.file; }) })];
  images.forEach(function (im) {
    open.push(step('comp.new', { name: im.name, width: W, height: H, frameRate: fps, duration: time(im.end - im.appear + 1), background: o.background }));
  });
  open.push(step('comp.new', { name: o.name, width: W, height: H, frameRate: fps, duration: time(end), background: o.background }));
  var base = o.project ? ['--project', o.project] : ['--empty'], probe = tmp + '/probe.ecproj';
  var got = runSteps(open, base.concat(['--save-as', probe])), imported = got[0].result;
  if (imported.errors.length || imported.items.length !== n) throw new Error('Import failed: ' + JSON.stringify(imported.errors));
  var mainId = got[n + 1].result.comp, sizes = {}, soft = [];
  itemsOf(probe).forEach(function (x) { sizes[x.id] = x.size; });

  var steps = open.slice(), starts = {};
  // Keys are given in frames of the comp and stored in layer time.
  function at(layer, f) { return time(f - (starts[layer] || 0)); }
  function keys(layer, path, list, interpolation) {
    list.forEach(function (x) { steps.push(step('prop.addKey', { layer: layer, path: path, time: at(layer, x[0]), value: x[1] })); });
    steps.push(step('keys.interpolation', Object.assign({
      keys: list.map(function (x) { return { layer: layer, prop: path, time: at(layer, x[0]) }; }) }, interpolation)));
  }
  function ease(layer, path, f, side, speed, influence) {
    steps.push(step('keys.setEase', { layer: layer, path: path, time: at(layer, f), side: side, speed: speed, influence: influence }));
  }
  function add(layer, id, start, from, to) {
    starts[layer] = start;
    steps.push(step('layer.addItem', { item: id, time: time(start) }));
    steps.push(step('layer.rename', { name: layer }));
    steps.push(step('layer.timing', { layers: [layer], 'in': time(from), out: time(to) }));
    if (o.motionBlur) steps.push(step('layer.setSwitch', { layers: [layer], 'switch': 'motionBlur', value: true }));
  }

  // Each image sits in its own comp, so its nine tiles share one source and one slow push-in.
  images.forEach(function (im, i) {
    im.comp = got[i + 1].result.comp;
    var id = imported.items[i], w = sizes[id][0], h = sizes[id][1];
    var scale = (im.subject ? o.subjectSize * Math.min(W, H) / (w * im.subject) : Math.max(W / w, H / h)) * im.scale * 100;
    if (scale * o.push > 160) soft.push(im.file);
    steps.push(step('comp.open', { comp: im.comp }));
    steps.push(step('layer.addItem', { item: id, time: 0 }));
    steps.push(step('layer.rename', { name: 'Picture' }));
    starts.Picture = 0;
    keys('Picture', 'transform/scale', [[0, [scale, scale, 100]], [im.end - im.appear, [scale * o.push, scale * o.push, 100]]], { interpolation: 'linear' });
  });

  steps.push(step('comp.open', { comp: mainId }));
  if (o.motionBlur) steps.push(step('comp.setSwitch', { 'switch': 'motionBlur', value: true }));

  // Whole images go in first, so every tile sits above the image it reveals.
  var small = 100 / 3 * (1 - o.gap), SCALE = 'transform/scale', POS = 'transform/position';
  images.forEach(function (im, i) {
    var L = 'Image ' + (i + 1);
    add(L, im.comp, im.appear, im.appear, i === n - 1 ? im.end : im.crack + 1);
    if (!i) return;
    keys(L, SCALE, [[im.zoom, [small, small, 100]], [im.full, [100, 100, 100]]], { interpolation: 'bezier' });
    ease(L, SCALE, im.zoom, 'out', 0, 55);
    ease(L, SCALE, im.full, 'in', 0, 40);
  });

  images.slice(0, -1).forEach(function (im, i) {
    var order = o.order.concat([5]);   // the middle tile is added last, so it stays in front
    order.forEach(function (tile, k) {
      var row = Math.floor((tile - 1) / 3), col = (tile - 1) % 3, L = 'Image ' + (i + 1) + ' Tile ' + tile;
      var x = (col + 0.5) * tw, y = (row + 0.5) * th, f = fall(row), middle = tile === 5;
      var go = middle ? im.middle : im.drops[k], land = go + f.frames;
      add(L, im.comp, im.appear, im.crack + 1, land);
      steps.push(step('layer.addMask', { layer: L, shape: 'rect', rect: [col * tw, row * th, tw, th] }));
      steps.push(step('prop.set', { layer: L, path: 'transform/anchor', value: [x, y] }));

      var tight = 100 * (1 - o.gap), cracked = im.crack + frames(0.15);
      keys(L, SCALE, [[im.crack, [100, 100, 100]], [cracked, [tight, tight, 100]]], { interpolation: 'bezier' });
      ease(L, SCALE, im.crack, 'out', 0, 20);
      ease(L, SCALE, cracked, 'in', 0, 75);

      // Constant acceleration: start still, end at twice the average speed.
      var drift = middle ? 0 : (col - 1) * tw * 0.12;
      keys(L, POS, [[go, [x, y]], [land, [x + drift, y + f.distance]]], { interpolation: 'bezier', spatial: 'linear' });
      var travel = Math.sqrt(drift * drift + f.distance * f.distance);
      ease(L, POS, go, 'out', 0, 33.333);
      ease(L, POS, land, 'in', 2 * travel / (time(land) - time(go)), 33.333);

      var turn = middle ? o.spin * 0.35 : o.spin * (col === 1 ? (row ? 0.6 : -0.6) : (col - 1)) * (1 + (tile % 2) * 0.4);
      keys(L, 'transform/rotation', [[go, 0], [land, turn]], { interpolation: 'bezier' });
      ease(L, 'transform/rotation', go, 'out', 0, 33.333);
      ease(L, 'transform/rotation', land, 'in', 2 * turn / (time(land) - time(go)), 33.333);
    });
  });

  if (target) {
    steps.push(step('comp.open', { comp: target.id }));
    steps.push(step('comp.settings', { duration: Math.round((target.duration + time(end)) * 1e6) / 1e6 }));
    steps.push(step('layer.addItem', { item: mainId, time: target.duration, index: 1 }));
  }

  // Trial build, so that a failure never touches the real project.
  runSteps(steps, base);
  var file = o.project || o.out, comp = target ? target.name : o.name;
  runSteps(steps, o.project ? base.concat(['--save']) : base.concat(['--save-as', o.out]));
  if (o.video) host.exec([cli, 'render', '--project', file, '--comp', comp, '--format', 'h264', '--out', o.video]);

  var offset = target ? target.duration : 0, moments = [];
  images.forEach(function (im, i) {
    moments.push(im.full);
    if (i < n - 1) moments.push(im.crack + frames(0.15), im.drops[3], im.drops[7], im.middle, im.middle + frames(0.25), images[i + 1].zoom + frames(0.3));
  });
  return JSON.stringify({ project: file, comp: o.name, appendedTo: target ? target.name : null, video: o.video || null,
    startsAt: offset, lasts: time(end), enlargedImages: soft,
    checkTimes: moments.map(function (f) { return Math.round((offset + f / fps + 0.0001) * 1e4) / 1e4; }) }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
