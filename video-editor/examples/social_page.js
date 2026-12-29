function art(K) {
  function glyph(cx, cy, s, col, w) { var r = s / 2, q = s * 0.29, L = cx - r, T = cy - r, X = cx + r, Y = cy + r;
    K.line('M' + (L + q) + ' ' + T + ' L' + (X - q) + ' ' + T + ' Q' + X + ' ' + T + ' ' + X + ' ' + (T + q) + ' L' + X + ' ' + (Y - q) + ' Q' + X + ' ' + Y + ' ' + (X - q) + ' ' + Y + ' L' + (L + q) + ' ' + Y + ' Q' + L + ' ' + Y + ' ' + L + ' ' + (Y - q) + ' L' + L + ' ' + (T + q) + ' Q' + L + ' ' + T + ' ' + (L + q) + ' ' + T + ' Z', col, w);
    K.oval(cx, cy, s * 0.235, s * 0.235, 'none', { stroke: col, strokeWidth: w }); K.oval(cx + s * 0.27, cy - s * 0.27, w * 0.72, w * 0.72, col); }
  K.doc('instagram', 512, 512, function () {
    var d = K.squircle(50, 46, 412, 412);
    K.path(d, K.lin(-60, ['#5b51d8', '#a033b8', '#dd2a7b']), { effects: [K.shadow(8, 10, 34)] });
    K.clip(d, [K.oval(150, 480, 400, 400, K.rad([[0, '#ffd34f'], [0.22, '#ffb03b', 1], [0.5, '#f7503a', 0.9], [0.78, '#dd2a7b', 0.45], [1, '#dd2a7b', 0]]))]);
    K.path(d, 'none', { stroke: K.down([[0, '#ffffff', 0.6], [0.4, '#ffffff', 0.08], [1, '#ffffff', 0.2]]), strokeWidth: 3 });
    glyph(256, 252, 236, '#ffffff', 24);
  }, 2);
  K.doc('tip-instagram', 300, 110, function () {
    var d = 'M42 16 L258 16 Q284 16 284 42 Q284 68 258 68 L166 68 L150 86 L134 68 L42 68 Q16 68 16 42 Q16 16 42 16 Z';
    K.path(d, '#2b2b31', { opacity: 96, effects: [K.shadow(6, 12, 45)] }); K.path(d, 'none', { stroke: '#ffffff', strokeWidth: 1.5, opacity: 30 }); K.text(150, 52, 'Instagram', 30, '#ffffff', 'Helvetica Neue');
  }, 3);
  K.doc('ig-window', 1500, 860, function () {                       // browser window; page parts that move are separate
    K.rect(0, 0, 1500, 860, 16, '#0c1014'); K.path('M16 0 L1484 0 Q1500 0 1500 16 L1500 54 L0 54 L0 16 Q0 0 16 0 Z', K.down(['#34353b', '#2a2b30']));
    [['#ff5f57', 26], ['#febc2e', 48], ['#28c840', 70]].forEach(function (c) { K.oval(c[1], 27, 6.8, 6.8, c[0]); });
    K.rect(480, 12, 540, 30, 9, '#1c1d21'); K.line('M108 27 L116 19 M108 27 L116 35', '#a9abb3', 2); K.line('M146 19 L154 27 L146 35', '#5d5f67', 2);
    K.rect(506, 24, 9, 8, 2, '#9a9ca5'); K.line('M508 24 L508 21 Q510.500 17 513 21 L513 24', '#9a9ca5', 1.5);
    K.line('M76 54 L76 860', '#23272c', 1.5);
    var w = '#f3f5f7'; glyph(38, 100, 26, w, 2.6);
    K.line('M26 188 L26 174 L38 163 L50 174 L50 188 L42 188 L42 179 L34 179 L34 188 Z', w, 2.4);
    K.oval(36, 236, 9.5, 9.5, 'none', { stroke: w, strokeWidth: 2.4 }); K.line('M43 243 L50 250', w, 2.4);
    K.oval(38, 300, 12, 12, 'none', { stroke: w, strokeWidth: 2.4 }); K.path('M44 294 L40 303 L32 306 L36 297 Z', w);
    K.rect(26, 350, 24, 24, 7, 'none', { stroke: w, strokeWidth: 2.4 }); K.path('M35 357 L44 362 L35 367 Z', w);
    K.line('M26 414 L50 414 L38 436 L34 424 Z M34 424 L50 414', w, 2.4);
    K.line('M38 498 C20 486 24 474 31 474 Q36 474 38 479 Q40 474 45 474 C52 474 56 486 38 498 Z', w, 2.4);
    K.rect(26, 536, 24, 24, 7, 'none', { stroke: w, strokeWidth: 2.4 }); K.line('M38 542 L38 554 M32 548 L44 548', w, 2.4);
    K.line('M26 820 L50 820 M26 828 L50 828 M26 812 L50 812', w, 2.4);
    K.line('M326 338 L1246 338', '#23272c', 1.5);
    [[478, 0], [786, 1], [1094, 2]].forEach(function (g) { var x = g[0], c = g[1] ? '#8b9198' : w;
      if (g[1] === 0) { K.rect(x - 10, 343, 20, 20, 2, 'none', { stroke: c, strokeWidth: 1.8 }); K.line('M' + (x - 3) + ' 343 L' + (x - 3) + ' 363 M' + (x + 4) + ' 343 L' + (x + 4) + ' 363 M' + (x - 10) + ' 350 L' + (x + 10) + ' 350 M' + (x - 10) + ' 357 L' + (x + 10) + ' 357', c, 1.6); }
      if (g[1] === 1) { K.rect(x - 10, 343, 20, 20, 5, 'none', { stroke: c, strokeWidth: 1.8 }); K.path('M' + (x - 3) + ' 348 L' + (x + 5) + ' 353 L' + (x - 3) + ' 358 Z', c); }
      if (g[1] === 2) { K.rect(x - 10, 343, 20, 20, 5, 'none', { stroke: c, strokeWidth: 1.8 }); K.oval(x, 351, 3.4, 3.4, 'none', { stroke: c, strokeWidth: 1.6 }); K.line('M' + (x - 6) + ' 361 Q' + x + ' 354 ' + (x + 6) + ' 361', c, 1.6); } });
    K.line('M448 338 L508 338', w, 2.4);
    K.rect(792, 167, 130, 50, 13, '#25292e'); K.text(857, 199, 'Message', 20, w, 'Helvetica Neue Bold');
    [946, 955, 964].forEach(function (x) { K.oval(x, 192, 2.4, 2.4, w); });
    K.rect(0.75, 0.75, 1498.5, 858.5, 16, 'none', { stroke: '#ffffff', strokeWidth: 1.5, opacity: 22 });
  }, 3);
  K.doc('ig-avatar', 200, 200, function () {
    K.oval(100, 100, 94, 94, K.lin(45, ['#ffd34f', '#f7503a', '#dd2a7b', '#8a3ac8'])); K.oval(100, 100, 87, 87, '#0c1014'); K.oval(100, 100, 81, 81, K.lin(-60, ['#8a2be2', '#2a0f6b']));
    K.path('M99 66 Q80 54 58 60 L58 132 Q80 126 99 138 Z', K.lin(0, ['#ffffff', '#e4d8ff'])); K.path('M101 66 Q120 54 142 60 L142 132 Q120 126 101 138 Z', K.lin(0, ['#d9c9ff', '#ffffff']));
    K.path('M91 82 L117 97 L91 112 Z', '#dd2a7b', { effects: [K.shadow(2, 3, 35)] });
  }, 4);
  K.doc('ig-follow', 220, 70, function () { K.rect(10, 10, 200, 50, 13, K.down(['#5b6bff', '#4150f7'])); K.text(110, 42.5, 'Follow', 21, '#ffffff', 'Helvetica Neue Bold'); }, 6);
  K.doc('ig-following', 220, 70, function () { K.rect(10, 10, 200, 50, 13, '#25292e'); K.text(98, 42.5, 'Following', 21, '#f3f5f7', 'Helvetica Neue Bold'); K.line('M156 35.500 L162 41.500 L173 29.500', '#f3f5f7', 3); }, 6);
  K.doc('ig-heart', 120, 120, function () { K.path('M60 104 C6 68 14 22 40 22 Q54 22 60 38 Q66 22 80 22 C106 22 114 68 60 104 Z', K.lin(-60, ['#ff7a4d', '#ff2f74', '#c22be0']), { effects: [K.shadow(4, 6, 30)] }); }, 3);
}
