# Effects catalogue

Run `python3 scripts/render_reel.py --list-effects` to get the machine list. Any raw ffmpeg
`xfade` name (e.g. `hlwind`, `diagbr`) also works as a transition `type`.

## Transitions (the `transition.type` of a scene)

### Crisp curtains (custom, hard-edged)
| name | looks like | good for | default dur |
|---|---|---|---|
| `curtain` (alias `stage_curtain`) | solid panels close in from left and right over the scene, then open on the next one. Panel colour comes from `color` (`#0E0E0E` default; `#7A0E14` gives a theatre-red curtain) | **the hook→story switch**. It resets the viewer's eyes between chaos and calm | 0.9 s |
| `curtain_close` | the next scene slides in from both side edges and meets in the middle | a quick dramatic switch | 0.5 s |
| `curtain_open` | the current scene splits down the middle and opens to reveal the next | reveals ("and here it is…") | 0.5 s |
| `curtain_horizontal`, `curtain_close_horizontal`, `curtain_open_horizontal` | the same three, but top/bottom instead of left/right | variety, "eyelid" feel | |

**Progressive hook curtain:** if the user wants the curtains to keep closing *as the hook images change* (top and bottom panels closing smoothly while the flashes play until the screen is black, then the story starts), that is not a transition. Use `hook.closing_curtain` (see config.md) plus a short `crossfade` into the first scene.

When the user says "curtain closing effect (vertical)", they mean the vertical-edged stage curtain: use `curtain`, or `curtain_close` if they want it quicker. Don't use ffmpeg's `vertclose`. It is a soft, blurry blend that doesn't read as a curtain (it's available as `soft_curtain_close` if someone asks for it).

### Classic
| name | looks like | good for |
|---|---|---|
| `crossfade` / `dissolve` | the two shots blend | calm story moments, the default between story scenes |
| `flash_white` | dips to white | energy, memories, "click" moments |
| `dip_black` | dips to black | time passing, a sad beat |
| `slide_up` / `slide_left` … | the new shot pushes the old one off | a swipe feel, native to reels |
| `wipe_up` / `wipe_left` … | a hard-edged wipe | clean graphic changes |
| `zoom_in` | punches into the next shot | hype, a reveal on the drop |
| `circle_open` / `circle_close` | iris | retro, a focus on the subject |
| `pixelate` | pixel dissolve (closest to a "glitch") | tech, gaming |
| `blur` | horizontal blur | dreamy |
| `radial` (`clock_wipe`) | clock-hand sweep | countdowns, "years later" |
| `blinds` / `slices` | slatted reveal | stylish, fashion |
| `squeeze` | vertical squeeze | playful |
| `cut` | hard cut | beat-synced fast edits, the default |

Transitions can carry an `sfx`, e.g. a whoosh. It is timed to peak around the visual cut.

## Motions (`motion` on hook items and scenes)
| name | effect | good for |
|---|---|---|
| `punch` | starts ~15 % zoomed in and snaps back over 0.25 s | **hook flashes**: each image hits |
| `zoom_in` | slow push-in (Ken Burns) | the default for story scenes, emotional |
| `zoom_out` | slow pull-out | reveals, endings |
| `pan_left` / `pan_right` | slow sideways drift | wide or landscape photos, travel |
| `pan_up` / `pan_down` | vertical drift | tall subjects, buildings, outfits head to toe |
| `pulse` | a quick zoom bump **on every beat of the song** | making a still feel like it dances to the music |
| `shake` | handheld jitter | tension, chaos, high energy |
| `none` | static | text cards that should stay readable |

`motion_amount` sets the strength (0.05 is subtle, 0.2 is strong).

## Caption styles
- `outline`: white text with a heavy black stroke. Reads on any image. The default.
- `box`: dark text on white rounded boxes, like Instagram's classic text sticker. Cleaner and good for storytelling.

## SFX prompt ideas for ElevenLabs
Hook bed (2–4 s, `--loop`):
- "fast rhythmic ticking clock, tense, 8 ticks per second"
- "rapid camera shutter bursts, paparazzi"
- "fast heartbeat with low rumble, suspense"
- "glitchy digital stutter, rhythmic"
- "old film projector rattling fast"

Per-cut (0.5 s, keep it percussive):
- "single crisp camera shutter click" · "short glitch blip" · "tight snare hit" · "typewriter key strike"

Transition (0.8–1.5 s):
- "deep cinematic whoosh" · "riser into impact boom" · "theatre curtain swish" (good with `curtain`) · "tape stop"

Music (only when the user has no song): describe mood + instruments + tempo, e.g.
"warm nostalgic acoustic guitar, light percussion, 95 bpm, hopeful".
