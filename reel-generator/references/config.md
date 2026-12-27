# reel.json schema

All paths are relative to the config file. Fields marked with * are optional.

## Top level

| field | default | meaning |
|---|---|---|
| `output` | `reel.mp4` | output MP4 path. Intermediate files go in `<output dir>/.reel_build/` |
| `size`* | `[1080, 1920]` | width and height |
| `fps`* | `30` | frame rate |
| `font`* | Arial Black / Impact | path to a .ttf/.ttc used for cards and captions |
| `caption_style`* | `outline` | `outline` (white text, black stroke) or `box` (dark text on white rounded boxes, IG style) |
| `caption_position`* | `bottom` | `top`, `center` or `bottom` (lower third) |
| `keep_build`* | `false` | keep intermediate clips for debugging |
| `text_effects_dirs`* | – | extra folders of custom text-effect `.py` files (relative to the config) |
| `hook`* | – | see below |
| `scenes` | – | list of scenes (the opening and story sections) |
| `audio`* | – | see below |

## hook

| field | default | meaning |
|---|---|---|
| `items` | – | list of `{"image": path}`, `{"video": path, "video_start": s}` or `{"text": "WORD", "bg"*, "fg"*}` |
| `item_duration`* | `0.3` | seconds per flash (snapped to whole frames). 0.2 is frantic, 0.45 is readable |
| `motion`* | `punch` | motion applied to every flash (see effects.md). `punch` gives each flash an impact |
| `motion_amount`* | `0.15` | strength of the motion |
| `flash`* | `false` | insert 2 white frames between flashes (strobe feel) |
| `overlay_text`* | – | one caption shown over the whole hook, e.g. "wait for it…" |
| `overlay_style`* / `overlay_position`* | `box` / `top` | style and position of that caption. Keep it at `top` when hook items are text cards |
| `bed_sfx`* | – | background sound under the hook. It loops if it's too short and is cut at the transition |
| `cut_sfx`* | – | short sound played at every flash |
| `bed_volume`* / `cut_volume`* | `1.0` / `0.8` | |
| `texts`* | – | animated text elements over the whole hook (see text-effects.md). Times are relative to the hook start |
| `closing_curtain`* | – | `true` or `{"color", "hold", "ease", "steps"}`. Black panels close smoothly from top and bottom over the whole hook (one continuous motion, not per flash), shut exactly as the last flash ends, then hold black for `hold` s (default 0.4). `ease` > 1 starts slow and speeds up. `"steps": true` switches to a per-flash stepped close. Pair it with a short `crossfade` (0.3 s) into the first scene so the story fades up from black |

## scenes[]

| field | default | meaning |
|---|---|---|
| `section`* | – | label only (`opening`, `story`, `cta`). Shown in the timeline |
| `image` / `video` / `text` / `color` | – | the visual. `text` makes a full-screen card (`bg`, `fg`, `subtext`, `uppercase` optional). `color` is a plain background (`"#111"`) or a vertical gradient (`"#111,#333"`), good for animated-text scenes |
| `mask`* | – | darken / blur / vignette the background so text over a photo reads: `{"dim": 0.55, "blur": 8, "vignette": true, "start": 0.15, "fade": 0.35}`. `start` takes seconds or `"beat:N"` |
| `subject`* | auto | for texts with `"behind": true`: `{"mode": "auto" | "person" | "salient", "bright": 150}` or `{"matte": "mask.png"}` |
| `texts`* | – | animated text elements: typewriter, word pop, scramble, glitch … with per-letter/word sfx. Full schema in `text-effects.md` |
| `duration`* | `2.5` | seconds (clip length including transition overlap) |
| `beats`* | – | length in song beats. Overrides `duration` when a song is set |
| `motion`* | `zoom_in` for images | see effects.md. Ignored for video |
| `motion_amount`* | `0.10` | zoom/pan strength |
| `captions`* | – | `["line 1", "line 2"]` spread evenly, or `[{"text", "start", "end"}]` with times in seconds relative to the scene |
| `caption_style`* / `caption_position`* | top-level values | per-scene override |
| `transition`* | `cut` | transition **into** this scene: a string like `"crossfade"`, or `{"type", "duration"*, "sfx"*, "color"*}`. On the first scene it is the hook→story transition. `color` applies only to `curtain` / `curtain_horizontal` |
| `video_start`* | `0` | in-point for video scenes |

## audio

| field | default | meaning |
|---|---|---|
| `song`* | – | music file for the story section |
| `song_start`* | `0` | where in the song to start (skip quiet intros and start on the drop) |
| `song_enters`* | `after_hook` | `after_hook`: the song starts exactly at the transition, giving maximum contrast. `start`: the song plays from 0, ducked under the hook. **`scene:N`**: the song drops in when scene N becomes visible (e.g. right after a keyboard reveal). Everything before it stays on a steady grid at the song's tempo |
| `duck_under_hook`* | `0.3` | song volume during the hook when `song_enters` is `start` |
| `song_volume`* | `1.0` | |
| `beat_bed`* | – | a plain beat under everything before the song: `"synth"` (a kick/hat/clap pattern at the song's exact tempo) or an audio file (looped; cut it to a whole number of bars so the loop is seamless). It ends when the song enters. **With `song_enters: scene:N`, a file bed also sets the beat grid (its own tempo and phase) for everything before the song**, so cuts and text land on its kicks |
| `beat_bed_volume`* | `0.45` | |
| `beat_bed_fade`* | `0.06` | fade-out of the bed in seconds, finishing exactly at its stop point (1.0–1.5 = smooth) |
| `beat_bed_tail`* | `0` | let the bed's fade run this many seconds past the stop point |
| `beat_bed_until`* | song entry | `scene:N`: the bed stops when scene N begins, so the gap until the song is silent (e.g. a quiet keyboard reveal) |
| `song_until`* | – | `scene:N`: the song stops (with a `fade_out`) the moment scene N begins, e.g. music under the intro, silence for a keyboard reveal |
| `song_fade_in`* | `0.04` | seconds for the song to fade in at its entry (1.5–2.5 = a smooth drop-in) |
| `sync_to_beats`* | `true` | snap scene cuts to detected beats |
| `fade_out`* | `1.0` | song fade at the end, in seconds |
| `transition_sfx_volume`* | `0.9` | volume of transition `sfx` sounds |

## Timing model

- Hook length = items × item_duration, plus flash frames.
- A transition of duration `d` overlaps the two clips by `d`. The "visual cut" is at the midpoint.
- With beat sync on, each scene's visual cut moves to the nearest beat that leaves the scene at least 0.6 s on screen.
- `--dry-run` prints the timeline (also saved to `.reel_build/timeline.json`) without rendering. Use it to check scene lengths before a full render.
