// Builds the "chat typing" effect in EffectCraft: the camera pushes into an app window, follows a message as
// it is typed, a cursor curves in and clicks send, and the message lands in the chat.
//   osascript -l JavaScript chat_typing.js /full/path/config.json
//   node chat_typing.js /full/path/config.json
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
  if (!configPath) throw new Error('Usage: chat_typing.js /full/path/config.json');
  var host = makeHost(), o = pick(JSON.parse(host.read(configPath)), { message: 0, art: 0, out: 0, video: 0, overwrite: false,
    name: 'Chat Typing', reply: 'Thinking…', typeFrom: 1.4, typeTo: 0, font: 'Inter', cli: 0 }, 'config');
  if (!o.message || /[\r\n]/.test(o.message)) throw new Error('"message" must be one line of text');
  if (o.message.length > 78) throw new Error('"message" has ' + o.message.length + ' characters; more than 78 would run into the buttons');
  if (!o.art) throw new Error('"art" must be the folder with the window pieces');
  var pieces = ['window-frame', 'chat-history', 'composer', 'placeholder', 'send-idle', 'send', 'stop', 'spark', 'cursor']
    .map(function (n) { return o.art.replace(/\/+$/, '') + '/' + n + '.png'; });
  checkFiles(host, o, pieces);
  var F = 30, A = o.typeFrom, Z = o.typeTo || A + Math.max(1.2, o.message.length * 0.068);
  if (A < 1.2 || Z <= A) throw new Error('Typing must start at 1.2s or later (the camera is still moving) and end after it starts');
  var cli = findCli(host, o.cli), B = builder(host, cli, F), s = B.step, set = B.set, ex = B.expr, keys = B.keys, T = B.T, q = B.q;
  var SEND = q(Z + 1.5667), END = q(SEND + 2.9333), EDIT = 'MESSAGE - edit this text';

  s('comp.new', { name: o.name, width: 1920, height: 1080, frameRate: F, duration: END, background: '#181818' });
  s('comp.setSwitch', { 'switch': 'motionBlur', value: true });
  s('file.import', { paths: pieces });
  s('layer.newNull', { name: 'Camera' }); set('Camera', T + 'position', [960, 540, 0]);
  s('layer.newNull', { name: 'CONTROLS' });
  for (var i = 0; i < 3; i++) s('effect.apply', { effect: 'Slider Control', layers: ['CONTROLS'] });
  function own(n) { s('layer.setParent', { layers: [n], parent: 'Camera' }); set(n, T + 'scale', [100, 100, 100]); set(n, T + 'rotation', 0); s('layer.setSwitch', { layers: [n], 'switch': 'motionBlur', value: true }); }
  function img(f, n, x, y, k) { s('layer.addItem', { item: f + '.png', time: 0 }); s('layer.rename', { name: n }); own(n); set(n, T + 'position', [x, y, 0]); set(n, T + 'scale', [100 / k, 100 / k, 100]); }
  function solid(n, x, y, w, h, c) { s('layer.newSolid', { name: n, width: w, height: h, color: c }); own(n); set(n, T + 'position', [x, y, 0]); }
  function words(n, t, x, y, c) { s('layer.newText', { name: n, text: t, font: o.font, style: 'Regular', size: 14, fill: c, tracking: -16, justify: 'left' }); own(n); set(n, T + 'anchor', [0, 0, 0]); set(n, T + 'position', [x, y, 0]); }

  // Bottom to top. Positions are in the window's own 2000 x 1125 units.
  s('layer.newText', { name: EDIT, text: o.message, font: o.font, style: 'Regular', size: 14, tracking: -16, justify: 'left' }); set(EDIT, T + 'opacity', 0);
  solid('Page', 1000, 1000, 2000, 2000, '#181818'); solid('Sidebar below', 128, 1500, 256, 1000, '#262628');
  img('chat-history', 'Chat', 999, 635, 4);
  s('layer.newShape', { kind: 'rounded', name: 'Sent bubble', size: [400, 40], fill: '#262626', stroke: '#262626', strokeWidth: 0 }); own('Sent bubble');
  words('Sent text', 'x', 900, 910, '#e6e6e6');
  img('spark', 'Spark', 671, 968, 12); words('Spark label', o.reply, 688, 972.8, '#9a9a9a');
  img('window-frame', 'Window', 1000, 562.5, 3);
  img('composer', 'Message box', 985, 1070, 5); img('placeholder', 'Placeholder', 985, 1070, 5);
  words('Typed text', 'x', 682, 1074.2, '#ececec');
  solid('Caret', 682, 1069, 6, 72, '#f0f0f0'); set('Caret', T + 'scale', [25, 25, 100]);
  img('send-idle', 'Send (idle)', 1308, 1069, 12); img('send', 'Send (ready)', 1308, 1069, 12); img('stop', 'Stop', 1308, 1069, 12);
  img('cursor', 'Cursor', 1420, 1300, 12); set('Cursor', T + 'anchor', [120, 72, 0]);
  s('layer.setSwitch', { layers: ['Typed text', 'Caret'], 'switch': 'motionBlur', value: false });   // blur doubles a jumping caret

  var MSG = "thisComp.layer('" + EDIT + "').text.sourceText", CT = "thisComp.layer('CONTROLS').effect";
  keys('CONTROLS', 'effects/#1/slider', [[A, 0], [Z, 100]], { linear: true });
  keys('CONTROLS', 'effects/#2/slider', [[0.4, 0, 50, 45], [1.6, 100, 60, 40], [Z, 100, 50, 45], [Z + 1, 0, 60]]);
  keys('CONTROLS', 'effects/#3/slider', [[0, 0], [SEND, 1]], { hold: true });
  // Same rhythm as keystrokes(). EffectCraft expressions have no substr(), so slice() it is.
  ex('Typed text', 'text/sourceText', "var s=''+" + MSG + ",w=[],t=0; for(var i=0;i<s.length;i++){var c=i?s.charAt(i-1):''; t+=0.55+((i*7919+13)%17)/17+(c==' '?0.7:0)+(c==':'||c==','||c=='.'?2.2:0); w.push(t);} var p=" + CT + "(1)(1)/100*t,n=0; while(n<w.length&&w[n]<=p+0.001)n++; " + CT + "(3)(1)>=1?'':s.slice(0,n)");
  ex('Caret', T + 'position', "var r=thisComp.layer('Typed text').sourceRectAtTime(time,false); [682+(r.width>0?r.left+r.width+1.6:0),value[1]]");
  ex('Caret', T + 'opacity', 'var v=' + CT + '(1)(1).value; (v>0&&v<100)||((time%1)<0.55)?100:0');
  ex('Placeholder', T + 'opacity', '(' + CT + '(1)(1)>0.5&&' + CT + '(3)(1)<1)?0:100');
  ex('Send (idle)', T + 'opacity', '(' + CT + '(1)(1)>0.5)?0:100');
  ex('Send (ready)', T + 'opacity', '(' + CT + '(1)(1)>0.5&&' + CT + '(3)(1)<1)?100:0');
  ex('Stop', T + 'opacity', CT + '(3)(1)>=1?100:0');

  // Camera. The follow slider hands sideways movement to the typing, averaged over time so it glides.
  keys('Camera', T + 'anchor', [[0.4, [1000, 562.5, 0], 50, 45], [1.6, [760, 1030, 0], 60, 40], [Z, [985, 1030, 0], 50, 45], [Z + 1, [985, 1040, 0], 60, 40], [SEND + 0.2833, [985, 1040, 0], 50, 45], [SEND + 1.6333, [985, 950, 0], 65]], { sp: true });
  keys('Camera', T + 'scale', [[0.4, [96, 96, 100], 50, 45], [1.6, [300, 300, 100], 60, 40], [Z, [285, 285, 100], 50, 45], [Z + 1, [250, 250, 100], 60, 40], [SEND + 0.2833, [250, 250, 100], 50, 45], [SEND + 1.6333, [185, 185, 100], 65]]);
  ex('Camera', T + 'anchor', 'var f=' + CT + "(2)(1)/100,v=value; if(f>0.0001){var L=thisComp.layer('" + EDIT + "').sourceRectAtTime(0,false).width,c=" + CT + '(1)(1),x=0,n=0; for(var k=-2;k<=8;k++){var g=1-Math.abs(k-3)/7; x+=g*c.valueAtTime(Math.max(0,time-k*0.07)); n+=g;} var p=x/n/100; v=[v[0]*(1-f)+(682+L*p+45+130*(1-p))*f,v[1]];} v');

  // Cursor: real curve handles, so the path can be bent by hand in EffectCraft.
  var path = [[Z + 0.1, [760, 1300, 0], 50, 25, null, [170, -95, 0]], [SEND - 0.2, [1309, 1070, 0], 72, 40, [80, 135, 0], [0, 0, 0]], [SEND + 0.2333, [1309, 1070, 0], 50, 45, [0, 0, 0], [4, 46, 0]], [SEND + 1.5333, [1392, 1122, 0], 65, 0, [-46, 8, 0], null]];
  keys('Cursor', T + 'position', path, { sp: true });
  path.forEach(function (k) { var p = { layer: 'Cursor', path: T + 'position', time: q(k[0]), 'break': true }; if (k[4]) p['in'] = k[4]; if (k[5]) p.out = k[5]; s('keys.setSpatialTangents', p); });
  keys('Cursor', T + 'scale', [[SEND - 0.1667, [8.333, 8.333, 100], 50, 40], [SEND - 0.0667, [6.9, 6.9, 100], 60, 40], [SEND + 0.1, [8.333, 8.333, 100], 60]]);
  keys('Send (ready)', T + 'scale', [[SEND - 0.3667, [8.333, 8.333, 100], 50, 40], [SEND - 0.2, [9, 9, 100], 60, 40], [SEND - 0.0667, [7.2, 7.2, 100], 60, 40], [SEND + 0.0333, [8.333, 8.333, 100], 60]]);
  keys('Stop', T + 'scale', [[SEND, [3, 3, 100], 50, 30], [SEND + 0.2, [9.4, 9.4, 100], 60, 40], [SEND + 0.3667, [8.333, 8.333, 100], 50]]);

  // After send: the chat scrolls up and the message rises from behind the box in a bubble as wide as its text.
  keys('Chat', T + 'position', [[SEND, [999, 635, 0], 50, 20], [SEND + 0.6, [999, 495, 0], 80]], { sp: true });
  ex('Sent text', 'text/sourceText', "''+" + MSG);
  var Y = 'function eo(p){p=Math.max(0,Math.min(1,p));return 1-Math.pow(1-p,4);} var y=1062-157*eo((time-' + SEND + ')/0.6); ', W = "var w=thisComp.layer('Sent text').sourceRectAtTime(time,false).width; ";
  ex('Sent text', T + 'position', Y + W + '[1314-16-w,y+4.9]'); ex('Sent bubble', T + 'position', Y + W + '[1314-(w+32)/2,y]');
  ex('Sent bubble', 'contents/group/contents/rect/size', W + '[w+32,40]'); set('Sent bubble', 'contents/group/contents/rect/roundness', 13);
  ['Sent text', 'Sent bubble'].forEach(function (n) { keys(n, T + 'opacity', [[SEND, 0, 50, 30], [SEND + 0.2, 100, 60]]); });
  ['Spark', 'Spark label'].forEach(function (n) { keys(n, T + 'opacity', [[SEND + 0.4667, 0, 50, 30], [SEND + 0.7667, 100, 60]]); });
  ex('Spark', T + 'rotation', 'time*60'); ex('Spark', T + 'scale', 'var k=1+0.12*Math.sin(time*7); [8.333*k,8.333*k]');
  s('expr.errors', { time: q((A + Z) / 2) }); s('expr.errors', { time: q(SEND + 1) });
  var got = B.run(['--empty', '--save-as', o.out]), bad = got.slice(-2).filter(function (r) { return r.result.count; });
  if (bad.length) throw new Error('Expression problem: ' + JSON.stringify(bad[0].result.text));

  // Name the three sliders after what they do.
  var uids = []; (function walk(x) { if (x && typeof x === 'object') { if (x.match === 'ec.control.slider') uids.push(x.uid); Object.keys(x).forEach(function (k) { walk(x[k]); }); } })(JSON.parse(host.exec([cli, 'props', '--project', o.out, o.name, 'CONTROLS', '--json'])));
  B.clear(); ['Typing %', 'Camera follows caret %', 'Message sent'].forEach(function (n, k) { s('prop.renameGroup', { layer: 'CONTROLS', prop: uids[k], name: n }); });
  B.run(['--project', o.out, '--save']);
  render(host, cli, o, o.name, false);
  var near = function (t) { return Math.round(t * 1000) / 1000; };
  return JSON.stringify({ project: o.out, comp: o.name, video: o.video || null, lasts: END, typing: [near(A), near(Z)], cursorEnters: near(Z + 0.5), click: near(SEND - 0.0667), sent: SEND,
    checkTimes: [0, 1.6, (A + Z) / 2, Z, Z + 0.7, SEND - 0.0667, SEND + 0.2, END - 0.1].map(near) }, null, 2);
}

function run(argv) { return main(argv[0]); }          // osascript
if (IS_NODE) {
  try { console.log(main(process.argv[2])); } catch (e) { console.error(e.message); process.exit(1); }
}
