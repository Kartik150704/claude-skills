# Animated text effects

> For whole **sentences** that write themselves word by word (build, punch, captions, stack, camera_type, cinematic, assemble), see `kinetic.md`. This file covers per-word and label effects.

Animated text is rendered by `scripts/text_fx.py` and placed on any scene (or over the hook) with a
`texts` list. Each text element is laid out glyph by glyph. Every frame, its effects change each
glyph and the block as a whole, so **effects stack**: put several names in a list and they combine.

Run `python3 scripts/text_fx.py list` for the live list, which includes custom effects.

## A text element

```json
{"text": "I almost quit.", "start": 0.4, "end": 3.6,
 "in": "typewriter", "loop": ["glow"], "out": "typewriter_back",
 "font": "typewriter", "size": 118, "color": "#FFFFFF", "style": "outline", "position": "center",
 "options": {"cps": 11},
 "sfx": [{"file": "audio/key.mp3", "on": "in"}, {"file": "audio/ding.mp3", "on": "in_end", "volume": 0.5}]}
```

| field | default | meaning |
|---|---|---|
| `text` | – | the words. `\n` forces a line break. Long lines wrap automatically and shrink to fit |
| `start` / `end` | `0` / scene end | seconds from the start of the scene clip. Also accepts `"beat:N"`, the N-th song beat after the scene becomes visible (1-based) |
| `in` / `loop` / `out` | – | effect name or list of names. `in` runs over `in_dur`, `loop` runs for the whole life, and `out` runs over the last `out_dur` seconds |
| `in_dur` / `out_dur` | per effect | phase lengths. Typewriter derives `in_dur` from `cps`. Otherwise the defaults are 0.6 for `in` and 0.4 for `out` |
| `on_beats` | `false` | each unit of the `in` effect (word, char or line) lands on the next song beat, starting at `start`. Use it with `word_pop`, `karaoke`, `highlight` and `stamp` |
| `unit_dur` | `0.22` | how long each unit animates when `on_beats` is on |
| `font` | Arial Black | a path, or a short name: `impact`, `black`, `bold`, `rounded`, `condensed`, `typewriter`, `courier`, `american_typewriter`, `serif`, `serif_italic`, `didot`, `futura`, `marker`, `hand`, `mono` |
| `size` | `W*0.09` (≈97) | font size in px at 1080 wide. Labels look good at 36–44, captions at 60–80, headlines at 110–160, single words at 200–300 |
| `color` | `#FFFFFF` | text colour |
| `style` | `outline` | `outline` (black stroke), `plain`, `shadow` (soft drop shadow) or `box` (rounded box behind each line that grows as typewriter types; set `box_color` and `box_text_color`) |
| `stroke` / `stroke_color` | auto / black | outline width and colour |
| `position` | `center` | `top`, `upper`, `center`, `lower`, `bottom`, or a number from 0 to 1 (vertical centre as a fraction of the height) |
| `align` | `center` | `left`, `center` or `right` |
| `max_width` / `line_spacing` | `0.84` / `1.18` | |
| `uppercase` | `false` | |
| `options` | – | effect options, such as `cps`, `amp`, `glow`, `highlight_color` or `from`. See the tables below |
| `sfx` | – | a file, or a list of `{"file", "on", "volume", "jitter", "offset"}` |
| `seed` | auto | changes the randomness of scramble, glitch and jitter |

### Sound on text (`sfx`)
`on` decides when the sound plays:
- `"in"` (the default): on every event of the entrance effect. That is each typed character for `typewriter`, each word for `word_pop`, each letter for `letter_drop` and `scramble`, each line for `highlight` and `mask_up`, and once on the impact for `slam`
- `"out"`: on every event of the exit (each deleted character for `typewriter_back`)
- `"loop"`: on each glitch burst, for `glitch`
- `"start"`, `"in_end"` (the moment the entrance finishes, e.g. a typewriter ding or a slam boom), `"out_start"`, `"end"`
- a list of seconds, e.g. `[0.5, 1.0]`, relative to the element's start

`volume` defaults to 0.8. `jitter` (default 0.25) varies the volume randomly on each hit so repeated clicks sound natural. Per-event sounds must be **short and start instantly**. Generate them with `elevenlabs_audio.py ... --trim 0.25`.

## Built-in effects

### in (entrance)
| name | unit | looks like | sfx idea |
|---|---|---|---|
| `typewriter` | char | characters appear one by one with a cursor. `cps` sets chars/s (default 16). `cursor: false` hides the cursor | key click per char + bell at `in_end` |
| `word_pop` | word | each word pops in with an overshoot. Use it with `on_beats` | pop per word |
| `fade_up` | word | staggered fade and rise (`distance`) | soft whoosh at start |
| `mask_up` | line | lines rise from behind an invisible edge. The premium title look | whoosh |
| `letter_drop` | char | letters fall and bounce into place | light tick per letter |
| `scramble` | char | random symbols resolve left to right (`chars` sets the symbol pool) | data beeps at start |
| `flicker_in` | char | letters flicker on like a failing neon sign | electric buzz |
| `slam` | block | slams in from huge (`from_scale` 3). Its event is the impact | boom at `in` |
| `pop` | block | scales up from 0 with a bounce | pop |
| `slide_in` | block | `from`: left, right, up or down | whoosh |
| `split_lines` | line | lines slide in from alternating sides | whoosh |
| `blur_in` | block | comes into focus from a blur | riser |
| `highlight` | line | a marker swipes behind each line (`highlight_color`, and `highlight_full` covers the whole line height) | marker swipe per line |
| `karaoke` | word | all words dim, then each lights up in `highlight_color` | pop or tick per word |
| `stamp` *(custom example)* | word | words thump down big and tilted, like a rubber stamp (`tilt`) | thud per word |

### loop (emphasis, stays on while the text is visible)
| name | looks like |
|---|---|
| `wave` | letters bob in a travelling wave (`amp`, `speed`) |
| `bounce` | words hop one after another, once per beat when a song is set |
| `pulse` | the block thumps on every beat when a song is set (`amp` 0.06) |
| `shake` | handheld jitter (`amp` 7) |
| `jitter` | each letter wobbles, a hand-drawn "boil" |
| `float` | gentle up and down drift |
| `glow` | neon glow (`glow` radius 18, `glow_color`) |
| `glitch` | RGB split and slice bursts every `glitch_every` s. Use `sfx` with `on: "loop"` |
| `rainbow` | hue cycling per letter |
| `cursor_blink` | blinking cursor after the text (typewriter already has one) |

### out (exit)
`fade_out`, `typewriter_back` (backspace from the end; alias `delete`), `scramble_out`, `drop_out` (letters tumble away), `slide_out` (`to`), `zoom_out` (blows up toward the camera), `word_out`, `mask_down`, `blur_out`.

## Good combinations
- **Confession / story opener:** `typewriter` + `typewriter_back`, with the `typewriter` font, key click per char and a ding at `in_end`
- **Beat drop headline:** `word_pop` + `on_beats` + `pulse` + `zoom_out`, pop per word
- **Tech / hacker:** `scramble` + `glitch` + `glow` + `scramble_out`, with the `mono` font and green text
- **Pattern interrupt:** `slam` + `shake`, `impact` font at 250–300 px, boom on `in_end`
- **Key insight:** `["fade_up", "highlight"]`, plain dark text on a light background, marker swipe per line
- **CTA:** `mask_up` + `["glow", "float"]` with the `serif` font, then a `karaoke` line ("like · save · share") with `on_beats`
- **Small label or kicker above the main line:** `fade_up` / `fade_out`, size 38, `position: 0.12`, style `plain`, a muted colour

## Creating a new effect on the go
When the user describes an effect that isn't listed, write it. Don't refuse, and don't approximate with the wrong one.

1. Create `scripts/custom_effects/<name>.py`. Use `custom_effects/stamp.py` as the template. Any `.py` there loads automatically. A reel can also load effects from its own folder with `"text_effects_dirs": ["fx"]`.
2. Register it with `@effect(name, kind, unit=..., window=..., dur=..., events=..., reverse=..., desc=...)`:
   - `kind`: `in`, `loop` or `out`
   - `unit`: `char`, `word`, `line` or `block`. This is what `el.u(g)` staggers over
   - `window`: the fraction of the phase each unit animates (`0` = an instant switch, like typewriter)
   - `events`: `"units"` (sfx per unit), `"end"`, `"start"` or `"none"`
3. The function `fn(G, S, el)` runs every frame. Change state; don't draw:
   - each glyph `g` in `G` has `alpha`, `dx`, `dy`, `scale`, `rot` (degrees), `color` (an RGB tuple), `draw` (a character to show instead), `clip` (a y value below which the glyph is hidden) and `pivot` (the scale centre, e.g. `(g.wcx, g.cy)` for the word centre)
   - read-only glyph fields: `ch`, `x`, `y`, `w`, `ci` (char index without spaces), `wi` (word index), `li` (line index), `space`, `wcx`, `lcx`, `cy`
   - `S` is the block state: `alpha`, `dx`, `dy`, `scale`, `rot`, `blur`, `glow`, `glow_color`, `rgb_split`, `slices`, `cursor`, `highlight` (a dict of line → 0..1)
   - `el.u(g)` is this glyph's unit progress (0..1). `el.p` is the phase progress (in/out) or seconds (loop). `el.lt` is the seconds since the element started. Also `el.beats` (beat times relative to the element), `el.period`, `el.opt(key, default)`, `el.rng(salt)` (deterministic randomness per frame), `el.W`, `el.H`, `el.size`, `el.lh`, `el.nc`, `el.nw` and `el.nl`
   - use `ease.out_cubic`, `ease.out_back`, `ease.out_bounce`, `ease.out_elastic`, `ease.in_cubic` and `ease.in_out` for natural motion
4. Preview it in about a second, without a reel:
   `python3 scripts/text_fx.py preview --text "HELLO" --in my_effect --loop glow --sfx audio/pop.mp3 --out /tmp/p.mp4`
   Then grab frames with `ffmpeg -ss 0.3 -i /tmp/p.mp4 -frames:v 1 f.jpg` and look at them.
5. Use it in `reel.json` like any built-in effect.
