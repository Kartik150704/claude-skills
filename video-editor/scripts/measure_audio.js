// Prints how loud a video or sound file is over time, for checking a mix without hearing it. macOS only.
//   osascript -l JavaScript measure_audio.js FILE [seconds per step, default 0.1]
// "stereo" is what headphones play; "mono" is what many phones and small speakers play.
ObjC.import('Foundation');
function run(argv) {
  var app = Application.currentApplication(); app.includeStandardAdditions = true;
  var quote = function (s) { return "'" + String(s).replace(/'/g, "'\\''") + "'"; };
  var step = parseFloat(argv[1] || '0.1'), rate = 22050;
  var dir = app.doShellScript('mktemp -d'), wav = dir + '/a.wav';
  try {
    app.doShellScript('afconvert -f WAVE -d LEI16@' + rate + ' -c 2 ' + quote(argv[0]) + ' ' + quote(wav));
    var data = $.NSData.dataWithContentsOfFile(wav), s = $.NSString.alloc.initWithDataEncoding(data, 5).js;
  } finally { app.doShellScript('rm -rf ' + quote(dir)); }
  var byte = function (i) { return s.charCodeAt(i) & 255; }, p = 12;
  while (s.substr(p, 4) !== 'data') p += 8 + (byte(p + 4) | byte(p + 5) << 8 | byte(p + 6) << 16 | byte(p + 7) << 24);
  p += 8;
  var frames = (s.length - p) >> 2, size = Math.round(rate * step), stereo = [], mono = [], peak = 0, when = 0;
  var sample = function (i) { var v = byte(i) | byte(i + 1) << 8; return (v > 32767 ? v - 65536 : v) / 32768; };
  for (var f = 0; f < frames; f += size) {
    var a = 0, b = 0;
    for (var i = f; i < Math.min(frames, f + size); i++) {
      var l = sample(p + 4 * i), r = sample(p + 4 * i + 2), m = Math.max(Math.abs(l), Math.abs(r));
      if (m > a) a = m;
      b = Math.max(b, Math.abs(l + r) / 2);
      if (m > peak) { peak = m; when = i / rate; }
    }
    stereo.push(Math.round(a * 100)); mono.push(Math.round(b * 100));
  }
  return 'peak ' + peak.toFixed(2) + ' at ' + when.toFixed(2) + 's' + (peak > 0.97 ? '  TOO LOUD: likely to distort' : '') +
    '\nstep ' + step + 's\nstereo ' + stereo.join(' ') + '\nmono   ' + mono.join(' ');
}
