// Makes one sound file with a key press for every letter of a chat_typing.js message, in time with the picture. macOS only.
//   osascript -l JavaScript typing_track.js /full/path/config.json
// Options are documented in references/chat-typing.md.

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
// When each letter appears, as a share of the typing time. Uneven on purpose: longer after spaces and punctuation.
// chat_typing.js uses the same formula in its expression, so sound and picture stay together. Change both or neither.
function keystrokes(text) {
  var sum = 0, w = text.split('').map(function (c, i) {
    var before = i ? text.charAt(i - 1) : '';
    return sum += 0.55 + ((i * 7919 + 13) % 17) / 17 + (before === ' ' ? 0.7 : 0) + (/[:,.]/.test(before) ? 2.2 : 0); });
  return w.map(function (v) { return v / sum; });
}

function main(configPath) {
  if (!configPath) throw new Error('Usage: typing_track.js /full/path/config.json');
  var host = makeHost(), o = pick(JSON.parse(host.read(configPath)), { message: 0, typing: 0, keys: 0, space: 0, out: 0, overwrite: false, fps: 30 }, 'config');
  if (!o.message || !Array.isArray(o.typing) || !(o.typing[1] > o.typing[0])) throw new Error('Needs "message" and "typing": [start, end] as printed by chat_typing.js');
  if (!Array.isArray(o.keys) || !o.keys.length) throw new Error('"keys" must list at least one {file, from, to} key press');
  if (!/\.wav$/i.test(o.out || '')) throw new Error('"out" must be a .wav file');
  if (!o.overwrite && host.exists(o.out)) throw new Error('Already exists (set "overwrite": true to replace it): ' + o.out);
  var RATE = 44100, tmp = host.tempDir(), cache = {};
  function sample(k) {                                   // one key press, mono, with a 4 ms fade at the end
    k = pick(k, { file: 0, from: 0, to: 0 }, 'key'); if (!host.exists(k.file)) throw new Error('Sound not found: ' + k.file);
    if (!cache[k.file]) {
      host.exec(['afconvert', '-f', 'WAVE', '-d', 'LEI16@' + RATE, '-c', '1', k.file, tmp + '/k.wav']);
      var s = $.NSString.alloc.initWithDataEncoding($.NSData.dataWithContentsOfFile(tmp + '/k.wav'), 5).js, b = function (i) { return s.charCodeAt(i) & 255; }, p = 12;
      while (s.substr(p, 4) !== 'data') p += 8 + (b(p + 4) | b(p + 5) << 8 | b(p + 6) << 16 | b(p + 7) << 24);
      var all = []; for (p += 8; p + 1 < s.length; p += 2) { var v = b(p) | b(p + 1) << 8; all.push((v > 32767 ? v - 65536 : v) / 32768); }
      cache[k.file] = all;
    }
    var cut = cache[k.file].slice(Math.round(k.from * RATE), k.to ? Math.round(k.to * RATE) : undefined), top = 0.001;
    if (!cut.length) throw new Error('Nothing left of ' + k.file + ' between "from" and "to"');
    cut.forEach(function (v) { top = Math.max(top, Math.abs(v)); });
    return cut.map(function (v, i) { return v / top * Math.min(1, (cut.length - i) / 176); });
  }
  try {
    var keys = o.keys.map(sample), space = o.space ? sample(o.space) : keys[0];
    var at = keystrokes(o.message).map(function (p) { return Math.ceil((o.typing[0] + p * (o.typing[1] - o.typing[0])) * o.fps - 0.01) / o.fps; });
    var mix = new Float32Array(Math.ceil((o.typing[1] + 0.5) * RATE));
    at.forEach(function (t, i) {                          // vary sample, loudness and pitch a little, so no two presses match
      var r = ((i * 48271 + 7) % 101) / 101, k = o.message.charAt(i) === ' ' ? space : keys[(i * 5 + (i % 3)) % keys.length], gain = 0.42 + 0.2 * r, speed = 0.94 + 0.12 * (((i * 7919) % 53) / 53);
      for (var n = 0, to = Math.floor(k.length / speed) - 1, start = Math.round(t * RATE); n < to && start + n < mix.length; n++) {
        var x = n * speed, j = Math.floor(x), f = x - j; mix[start + n] += gain * (k[j] * (1 - f) + (k[j + 1] || 0) * f); } });
    var le = function (v, n) { var s = ''; for (var i = 0; i < n; i++) s += String.fromCharCode(v >> 8 * i & 255); return s; }, size = mix.length * 2;
    var wav = ['RIFF' + le(36 + size, 4) + 'WAVEfmt ' + le(16, 4) + le(1, 2) + le(1, 2) + le(RATE, 4) + le(RATE * 2, 4) + le(2, 2) + le(16, 2) + 'data' + le(size, 4)], part = '';
    for (var i = 0; i < mix.length; i++) { part += le(Math.round(Math.max(-0.95, Math.min(0.95, mix[i])) * 32767) & 65535, 2); if (part.length > 60000) { wav.push(part); part = ''; } }
    if (!$(wav.join('') + part).dataUsingEncoding(5).writeToFileAtomically($(o.out), true)) throw new Error('Cannot write ' + o.out);
  } finally { host.removeDir(tmp); }
  return JSON.stringify({ sound: o.out, playsFrom: 0, presses: at.length, first: at[0], last: at[at.length - 1] }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
