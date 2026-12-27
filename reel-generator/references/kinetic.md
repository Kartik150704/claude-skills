# Sentence styles: kinetic typography (`scripts/kinetic.py`)

Use these whenever a **sentence** should write itself on screen: story lines, hooks, punchlines, quotes, CTAs. A text element with `"sentence": "<style>"` uses this engine. Without it, the element uses the per-word effects in `text-effects.md`. Both kinds can sit in the same scene's `texts` list, e.g. a small label plus a sentence.

## The two main photo effects (use these first when the scene has an image)

**1. `quick_words`: fast words over a masked photo.** Words snap in one by one (5.5 words/s), and the line re-centres as it grows. White text with a soft shadow. Give the scene a `mask` so the photo dims and blurs behind the text as it starts:
```json
{"image": "images/sunset.jpg", "motion": "zoom_in", "beats": 7,
 "mask": {"dim": 0.55, "blur": 10, "start": 0.35, "fade": 0.35},
 "texts": [{"sentence": "quick_words", "text": "Nobody believed I could *actually* do this.", "start": 0.4,
            "sfx": {"file": "audio/tick.mp3", "on": "words"}}]}
```

**2. `image_text`: the photo inside the letters.** Big Impact capitals write in word by word, cut out of the scene's own photo, over a heavily darkened copy of it (mask `dim` 0.8–0.9). The letters follow the photo's zoom. `"reveal": true` zooms through the letters into the full photo at the end (`reveal_hold` 0.5, `reveal_dur` 0.8, `reveal_zoom` 30; sfx `on: "reveal"`). `fill_edge: "#FFFFFF"` adds a thin outline when the photo is busy. Use 1–3 short words and split lines with `/`:
```json
{"image": "images/city.jpg", "motion": "zoom_in", "beats": 8,
 "mask": {"dim": 0.85, "blur": 6, "start": 0, "fade": 0.01, "vignette": false},
 "texts": [{"sentence": "image_text", "text": "DREAM / BIGGER", "size": 300, "reveal": true,
            "sfx": [{"file": "audio/pop.mp3", "on": "words"}, {"file": "audio/whoosh.mp3", "on": "reveal"}]}]}
```
Any other style can also fill its letters with an image via `"fill_image": "path.jpg"` (add `"fill_grade": "dark_soft"` or `"dark"` for the moody trend look).

**Scene `mask` fields:** `dim` (0–1, how dark; default 0.55), `blur` (sigma, default 8; 0 = none), `vignette` (default true), `start` (seconds or `"beat:N"`, when it fades in; default 0.15), `fade` (default 0.35; use 0.01 for a mask that's on from the first frame).

Tips: put the subject of the photo away from the text, or rely on the mask. For `image_text`, bright, colourful photos read best inside the letters, and very dark photos don't.

## Lockup text + text behind the subject (from the user's reference `Trending/references/text-on-photo.mp4`)

**`lockup`** is poster typography that snaps in one word at a time, in bold condensed caps (DIN Condensed Bold) with a soft shadow and no animation per word: each word simply appears, at about 3.6 words/s.
- A stacked left-aligned build: `"GIVING / UP IS / NOT IN"` (`/` = new line, `x` sets the left margin, default 0.08).
- **A lockup** around a huge accent word: `"THE / *BLOOD* / SIR"`. The `*word*` is set at `emph_scale` 2.3 in red `#D21E32` (`accent`, `emph_alpha` 0.93). Lines before it lock to its left edge and lines after it to its right edge. This is automatic when the text has `*…*` and `/` (or set `"align": "lockup"`).
- A spaced line, then the big word: `"IS NOT IN THE / *BLOOD*"` with `"align": "center", "word_gap": 2.0`.
- Options: `size` (120), `wps`, `align` (`left` / `center` / `right` / `lockup`), `word_gap`, `line_gap` (0.22 of the cap height), `tight` (true: caps-only line stacking), `on_beats`, `out` (`fade`). sfx `on`: `words`, `emph` (a boom when the big word lands), `start`, `in_end`.

**The mask effect: `"behind": true`** on any text element (lockup or any other style) puts that text **behind the photo's subject**. People, hands and held phones stay in front of the letters, as in the reference's "BLOOD" and "HONORABLE".
- The subject matte comes from Apple Vision (`scripts/subject.py` → `scripts/tools/subject_mask.swift`, compiled automatically; no installs needed). Mode `auto` = Vision foreground minus glowing screens, combined with Vision person segmentation, so a bright monitor behind someone never counts as the subject.
- The subject cutout moves exactly with the scene's `motion` (zoom or pan), so the layering holds during the Ken Burns.
- Scene option `"subject": {"mode": "auto" | "person" | "salient", "bright": 150}` or `{"matte": "path/to/mask.png"}` (your own matte, white = subject).
- **Placement matters.** Put the word where the subject covers only part of it (one or two letters, or the bottom edge), never the whole word. Check a frame and nudge `position`.
- Works on `image` scenes. On `video` scenes the text simply goes under the front text (no per-frame matte yet).
- Front and behind texts can be mixed in one scene: give only the big word `"behind": true` and keep small words in front.

```json
{"image": "images/hands_phone.jpg", "motion": "zoom_in", "motion_amount": 0.08, "beats": 6,
 "texts": [{"sentence": "lockup", "text": "THE / *BLOOD* / SIR", "position": 0.34, "size": 130, "behind": true,
            "sfx": [{"file": "audio/tick.mp3", "on": "words"}, {"file": "audio/boom.mp3", "on": "emph"}]}]}
```

## Keyboard reveal (`keyboard`): a REAL MacBook (photo plates from the user's reference video)

`keyboard` uses real frames of a MacBook Pro shot from above, taken from the user's reference `Trending/references/keyboard.mp4`. They are stored in `assets/macbook/`:
- `keys_lit.png`: keycaps visible, legends lit (averaged from 0.33–0.47 s)
- `legends_lit.png`: keyboard gone black, only the legends glowing (0.53 s)
- `dark.png`: everything off (averaged from 1.27–1.37 s)

Every key's real position on the photo is mapped: the keyboard area spans x 160–1098 and y 168–554, with 62.8 px keys (`MB_GEOM` in `kinetic.py`). The animation follows the reference's sequence:
1. Plate A (keycaps + legends), `keys_hold` 0.35 s.
2. Cut to plate B (keys go black, legends glow). sfx `on: "lights"`.
3. Legends switch off **at random, key by key** (B → C per key) over `off_dur` 0.65 s. sfx `scan` (start) and `off` (fully dark).
4. After `gap` 0.2 s, the word appears letter by letter (`cps` 11) as white legends on neighbouring QWERTY keys. CREATE lands on R-T-Y-U-I-O, drawn in SF at the reference's 17 px cap height and y = 335, with the same slight softness. sfx `keys` on each letter, `in_end` when complete.

For 9:16, the landscape shot is centred at full width, and the frame is filled by continuing the photo itself: its screen edge is stretched upward and its palm rest downward, blurred and darkening, with no letterbox bars.

```json
{"color": "#000000", "beats": 6,
 "texts": [{"sentence": "keyboard", "text": "CREATE", "lead": 0.15,
   "sfx": [{"file": "audio/scan.mp3", "on": "scan", "volume": 0.7},
           {"file": "audio/laptop_key.mp3", "on": "keys", "volume": 1.0}]}]}
```
- **Options:** `zoom` (1.0 = the whole laptop width; above 1 crops in for bigger letters but cuts the keyboard's edges), `center_x` / `center_y` (crop centre on the plate, default 629 / 361), `frame_offset`, `row` (2 = QWERTY; other rows centre the letter on the key), `start_key`, `letter_scale`, `keys_hold`, `legend_hold`, `off_dur`, `gap`, `cps` or `on_beats`, and `plates_dir` (use different plates shot the same way).
- Words of up to 13 letters fit on the QWERTY row. Spaces leave a key dark.
- Hand-drawn alternatives (use only if asked): `macbook` (synthetic top-down), `aceternity_keyboard`, `apple_keyboard`, `keyboard_rgb`.

## Styles

| style | what it looks like | best for | default sfx `on` |
|---|---|---|---|
| `build` | words write in one by one; the sentence **re-centres smoothly** as it grows and wraps. Each word's entrance is set by `word_in` | story lines, confessions, the default | `words` (a tick per word) |
| `punch` (`one_word`) | one huge word at a time (or `chunk` words), each replacing the last with a punch. Emphasis words tilt and kick the camera | hooks, pattern interrupts, hype | `words` (pop) + `emph` (boom) |
| `captions` | pages of 3 words (`chunk`, or split with `|`); a highlight box **slides to the active word** | talking-head subtitles, fast explainer lines | `words` |
| `stack` | each word on its own line (short words merged), every line sized to the same width; words whip in from alternating sides; the **camera pulls back** as the stack grows; emphasis lines slam | quotes, statements, poster-style lines | `words` (swish) + `emph` (boom) |
| `quick_words` | **main 1:** fast snap-in words with reflow over a masked photo | any line over a photo | `words` |
| `image_text` | **main 2:** photo visible through big letters, optional zoom-through reveal | titles and punchlines over a photo | `words` (+ `reveal`) |
| `camera_type` *(not recommended, the user found it weak; only use it on request)* | typed letter by letter at a huge size while the **camera follows the cursor**, then pulls back to reveal the full sentence | dramatic reveals, "plot twist" lines, with `~strike~` | `chars` (key per letter), plus `strike`, `in_end` (ding) and `pull` (whoosh) |
| `cinematic` | letters resolve out of a blur, lift and scale down while wide tracking tightens | trailer titles, "Three years later…", elegant serif lines | `start` (riser / shimmer) |
| `assemble` | letters fly in from random places, spinning, and lock into the sentence | payoffs, "it finally worked" | `start` (whoosh) + `in_end` (boom); `lock` = each letter landing |

## Markup inside `text`
- `*word*` or `*several words*`: emphasis, shown in the `accent` colour. `emph_style` sets the look: `color` (default), `box` (accent box behind it with dark text) or `underline` (an accent line draws under it). `emph_font` gives emphasis a different font, e.g. `serif_italic`, which looks great mixed with `black`. `emph_scale` makes emphasis words bigger (default 1.0)
- `**word**`: big emphasis (x `emph_big`, default 1.5), and the camera kicks when it lands
- `~word~`: struck through in red (`strike_color`) right after it appears. Follow it with the replacement: `I want to ~quit~ *win*`
- `/`: forced line break. `|`: page break for `punch` and `captions`

## Fields

| field | default | meaning |
|---|---|---|
| `sentence` | – | style name (see the table above) |
| `text` | – | the sentence, with markup |
| `start` / `end` | `0` / scene end | seconds from the scene clip start, or `"beat:N"` |
| `wps` | `3.0` | words per second for word-based styles. Punctuation adds `pause` (0.22 s) |
| `cps` | `15` | chars per second (`camera_type`), or letter rate (`cinematic` and `assemble`, default 20) |
| `on_beats` + `beats_per_word` | – / `1` | each word lands on the beat (`0.5` = two words per beat) |
| `word_times` | – | explicit list of seconds, one per word, e.g. from voiceover word timestamps |
| `word_in` | per style | word entrance for `build`, `quick_words`, `image_text`, `punch`, `captions` and `stack`: `snap` (instant with a tiny settle), `rise`, `slide_up`, `pop`, `punch`, `blur`, `whip` (motion-blur trail), `whip_alt` (alternating sides), `drop`, `zoom`, `type` (letters type within each word), `fade` |
| `word_dur` | ~0.3 | length of each word's entrance |
| `out` | `fade` | exit: `fade`, `blur`, `up` (words lift away in sequence), `drop`, `scatter`, `zoom`, `cut` or `none`. `out_dur` defaults to 0.45 |
| `font` / `emph_font` | Arial Black | short names: `black`, `impact`, `bold`, `rounded`, `condensed`, `helvetica`, `serif`, `serif_italic`, `italic`, `times_italic`, `didot`, `futura`, `typewriter`, `american_typewriter`, `mono`, `hand`, `marker` |
| `size` | per style | build 124, punch 190, captions 86, stack 150 (per-line sizes are auto-fitted), camera_type 150, cinematic 104, assemble 112 |
| `color` / `accent` | white / `#FFD400` | |
| `style` | `outline` | `outline`, `plain` or `shadow`. Use `plain` with dark text on light backgrounds |
| `position` | per style | `top`, `upper`, `center`, `lower`, `bottom` or 0–1 |
| `max_width` | `0.84` | wrap width as a fraction of the screen |
| `push` | ~0.04 | slow camera push-in over the element's life (0 = static) |
| `impact` | `true` | camera kick on `**big**` emphasis (and on all emphasis in `punch` and `stack`) |
| `glow` / `glow_color` | – | neon glow around the whole sentence |
| `chunk` | 1 (punch), 3 (captions) | words per page |
| `active_style` / `active_color` | `box` / accent | for `captions`: `box` or `color` |
| `reflow` / `shift_dur` | `true` / `0.28` | for `build`: re-centre as it grows / the slide time |
| `zoom`, `hold`, `pull_dur`, `world_width` | 1 / 0.3 / 0.8 / 1.7 | for `camera_type`: zoom while typing, pause before the pull-back, pull-back time, wrap width in screen widths |
| `tracking`, `order` | 0.35 / `left` | for `cinematic` and `assemble`: starting letter spread; `random` reveal order |
| `stack_width`, `merge_short`, `fill`, `emph_slam` | 0.8 / 3 / 0.72 / true | for `stack` |
| `sfx` | – | a file, or a list of `{"file", "on", "volume", "jitter", "offset"}`. `on` is one of `words`, `chars`, `emph`, `strike`, `pages`, `start`, `in_end`, `out_start`, `end`, `pull` (camera_type), `lock` (assemble), or a list of seconds |
| `no_fit` | `false` | timing is compressed automatically so the sentence finishes, and stays readable, before the exit. Set this to stop that |

## Recipes
- **Story line:** `{"sentence": "build", "text": "I was *this close* to quitting.", "word_in": "rise", "sfx": {"file": "audio/tick.mp3", "on": "words"}}`
- **Hook on the beat:** `{"sentence": "punch", "text": "Stop. Scrolling. This *will* change **everything**", "on_beats": true, "beats_per_word": 0.5, "sfx": [{"file": "audio/pop.mp3"}, {"file": "audio/boom.mp3", "on": "emph"}]}`
- **Plot twist (only on request):** `{"sentence": "camera_type", "text": "I wanted to ~quit~ ... then I chose to *win.*", "font": "typewriter", "size": 170, "sfx": [{"file": "audio/key.mp3", "on": "chars"}, {"file": "audio/ding.mp3", "on": "in_end", "volume": 0.5}]}`
- **Quote poster:** `{"sentence": "stack", "text": "I almost *gave up* on my dream **TWICE**", "accent": "#FF4FA3", "sfx": [{"file": "audio/swish.mp3"}, {"file": "audio/boom.mp3", "on": "emph"}]}`
- **Mixed fonts:** `{"sentence": "build", "text": "the *real* secret", "font": "black", "emph_font": "serif_italic", "emph_scale": 1.2}`
- **Light-background highlight:** `{"sentence": "build", "text": "Nobody tells you about *the hard part.*", "word_in": "whip", "style": "plain", "color": "#111111", "emph_style": "box"}`

## Preview one style quickly
`python3 scripts/kinetic.py preview --style stack --text "I almost *gave up*" --sfx audio/swish.mp3 --out /tmp/k.mp4 [--spec '{"accent": "#FF4FA3"}']`

## Adding a new sentence style
Subclass `Style` in `kinetic.py` (or in a file in `custom_effects/` that does `import kinetic` and adds the class to `kinetic.STYLES`). Implement `setup()` (compute `self.T`, the reveal time per unit, plus layouts with `el.layout(words)`) and `frame(t)`. `frame(t)` returns `(ops, camera)`: `ops` are dicts such as `{"text", "font", "size", "color", "x", "y", "dx", "dy", "scale", "rot", "alpha", "blur", "ghosts", "pivot", "plain"}`, `{"kind": "rect", "box", "color", "radius"}` or `{"kind": "line", "pts", "color", "width"}` in world coordinates. `camera` is `None` or `(focus_x, focus_y, zoom)`. Reuse `word_in()` for word entrances and `word_op()` for emphasis handling.
