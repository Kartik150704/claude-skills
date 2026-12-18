---
name: story-to-reel
description: Render a finished storyboard into a real vertical video (MP4) on this Mac - pulls a Kuple script-writer story (segments with voiceover, visuals, on-screen text, image prompts), voices it, generates the AI images with the agy (Antigravity) CLI, animates everything in HTML + three.js (Ken Burns, 2.5D parallax, kinetic type, word-pop captions, beat-synced cuts, brag-style effects), and assembles it with ffmpeg into a captioned, music-mixed Reel with a poster frame. Use this whenever the user has a script, story, storyboard or Kuple/content.kuple.in link and wants the actual video made, says "render this", "make the video", "generate the reel from the story", "turn the storyboard into a video", "animate this script", or asks to use agy / three.js / HTML / ffmpeg for a video, even if they don't say "skill" or name this one.
---

# story-to-reel

Storyboard in, finished Reel out. The story already exists (usually a Kuple script-writer story written with `/ig-reel`). This skill's job is production: voice, images, motion, sound, render. It does not rewrite the script; if the script has a problem, say so and let the user fix it in the story.

The bar is the one `/brag` sets: modern, slick, polished, nothing on screen or in the soundtrack that doesn't earn its place, and **every frozen frame postable**.

`SKILL_DIR` = the directory holding this file. Scripts are in `SKILL_DIR/scripts/`, the HTML runtime and template in `SKILL_DIR/assets/`, deeper docs in `SKILL_DIR/references/`.

## Pipeline

```
Kuple story → story.json → plan.md → voice.py → timeline.json
                                └→ gen_images.py (agy) → review
          scaffold.py → composition/index.html (HTML + three.js, pure function of t)
          render.mjs (Chrome, frame by frame) → out/video.mp4 (silent)
          mix.py (VO + ducked music + SFX, -14 LUFS) → out/final.mp4 + out/poster.jpg
```

Every step writes into one project folder and skips work that already exists, so a crash or a re-roll of one scene never means starting over.

```
reels/<slug>/
  story.json            the Kuple story, verbatim (source of truth for words)
  plan.md               scene treatments, LOOK, music, effects, SFX cues
  audio/seg_XX.wav      voice per segment
  timeline.json         start/duration/words of every segment, music, sfx
  images/seg_XX_K.png   generated images (+ .prompt.txt, .agy.log)
  composition/          index.html, reel-runtime.js, timeline.js, assets/
  qa/                   stills for review
  out/                  video.mp4, final.mp4, poster.jpg, credits.txt
```

## 0. Preflight (once per machine)

```bash
bash SKILL_DIR/scripts/preflight.sh
```
Reports `ffmpeg`, Google Chrome, `node`, `puppeteer-core` + `three`, `agy`, ElevenLabs key. **Ask before installing anything.** Fixes: `brew install ffmpeg`, `npm install --prefix SKILL_DIR` (puppeteer-core and three into the skill folder only). Captions are drawn in HTML, so plain ffmpeg is enough.

## 1. Pull the story

Script-writer MCP `get_story` with `format: "json"`. The story id is the last UUID in a `content.kuple.in/projects/<project>/stories/<story>` link. Save the response verbatim to `reels/<slug>/story.json`. Keep `version` as `expected_version` if you ever write back.

Read the main story for global direction (hook, loop, CTA, visual system) and every segment for `voiceover`, `script` (shot + `ON SCREEN:` card), `image_prompt`, `notes`. `notes` often carry honesty/legal constraints ("no logo", "use real footage for body change"); treat them as binding.

If the script came in chat instead, write the same shape into `story.json` yourself.

## 2. Plan (`plan.md`)

One **treatment** per segment:

| Treatment | When | Built with |
|---|---|---|
| `photo` | a person, place or object, something a camera would shoot | agy image + Ken Burns or 2.5D parallax |
| `graphic` | ideas, lists, chains, numbers, hook card, CTA | HTML/CSS kinetic type and shapes, no AI image |
| `three` | one hero moment that earns depth (chain snapping together, 3D word) | three.js scene |
| `mixed` | photo with a graphic layer on top | both |

Write the table into `plan.md` as markdown with columns `seg | treatment | shots | effect | transition` — `gen_images.py` reads the `treatment` and `shots` columns.

- **Frame changes every beat**; beats over ~2.5s get a second move or a second shot.
- **At most 1–2 `three` moments** per 30s. Depth is a spice.
- **One visual system**: one display font, one accent colour, one recurring motif. Write a `LOOK:` line (3 hex colours, fonts, grain yes/no, motion personality). `gen_images.py` appends it to every image prompt.
- Pick a **tone** from `references/effects.md`; it sets pacing and transition style.
- Pick **music** and **SFX** now (`references/audio.md`); note the tempo so cuts land on beats.
- On-screen cards come from the story. Free to invent: motion, framing, transitions, jokes. Not free: numbers, results, quotes.

**CHECKPOINT:** show the user the table and LOOK line; proceed on approval.

## 3. Voice → timeline

```bash
python3 SKILL_DIR/scripts/voice.py reels/<slug> [--voice <elevenlabs_id | say:Rishi>] [--model eleven_multilingual_v2] [--pad 0.15] [--segment N] [--force]
```
- Key from `ELEVENLABS_API_KEY` / `ELEVEN_LABS_API_KEY` in `./.env` or the environment; without one it falls back to macOS `say` (ask which the user wants).
- Uses ElevenLabs **with-timestamps**, so words have real timings (captions and word-synced reveals use them). If that fails it spreads words by length and says so.
- Writes `timeline.json`. **Durations follow the real audio**, not the story's estimates. If the total drifts >15% from the target, tell the user; the fix is cutting words, not speeding up the voice.
- Default voice: what the user used before (check memory / other projects); otherwise ask once.

## 4. Images (agy)

```bash
python3 SKILL_DIR/scripts/gen_images.py reels/<slug> [--parallel 3] [--segment N] [--force] [--agy-args "..."] [--style "..."]
```
- One image per `photo`/`mixed` segment (or `shots` from the plan). Prompt = segment `image_prompt` + LOOK + fixed rules (9:16, no text, no logos, no watermarks, same main character).
- agy is an agent CLI: the script asks it to save to an exact path, verifies the file, and falls back to the newest image it created in the working folder. How agy is allowed to run its image tool and write files depends on the user's agy setup: pass flags via `--agy-args`, and **never pass permission-bypass flags without the user's explicit OK**. On failure read `images/seg_XX_K.agy.log`.
- ~1 min per image: run with `run_in_background` and scaffold the composition meanwhile.

**Look at every image** (Read). Regenerate (`--segment N --force`, sharpen the prompt first) when the character drifts, there's text/logo, anatomy is broken, or there's no room for the card in the upper-middle safe zone. Max 2 retries, then flag. Where the story says **real footage** (e.g. body transformation), use a placeholder graphic and tell the user to drop their clip in; don't fake a result with AI.

## 5. Compose

```bash
python3 SKILL_DIR/scripts/scaffold.py reels/<slug>
```
Copies the runtime, template (as `index.html`), three.js and images into `composition/`, and writes `timeline.js`. Then write the scenes in `index.html`. **Read `references/runtime.md` first** — it has the API and the patterns.

The rule that makes rendering work: **every frame is a pure function of time.** The renderer calls `Reel.seek(t)` per frame and screenshots. No rAF loops, no CSS animations/transitions, no `Date.now()`, no unseeded randomness.

Craft rules (from /brag):
- **Hook card up at frame 1**, with motion in frame 1.
- **Readable:** text the viewer must read stays settled ~0.3s per word (2-word card ≥0.8s). Fast in, then hold.
- **Safe zone** (1080x1920): text inside y 230–1440 and x < 850. `?safe=1` shows an overlay.
- **Captions burned in** for all speech, 2–4 words per group, current word highlighted, just above y=1440.
- **Transitions:** never a plain crossfade between two busy frames. Cut on the beat, whip/push, dip through the background, or stagger out→in.
- **3–5 effects for the whole reel**, repeated, from `references/effects.md`. A new effect every beat looks like a template sampler.

## 6. Check, then render

1. Stills from the middle of every segment and every transition:
   ```bash
   node SKILL_DIR/scripts/render.mjs reels/<slug> --stills auto     # or --stills 0.5,3.2
   ```
   Read every still in `qa/`. Fix overflow, collisions, low contrast, safe-zone breaks, caption/card overlap. This is the cheap place to catch problems.
2. Full render (silent):
   ```bash
   node SKILL_DIR/scripts/render.mjs reels/<slug> --poster-at <sec>
   ```
   `--poster-at` renders frame 0 from the strongest settled moment (usually the landed hook card), so the idle thumbnail is good without changing length or sync. Also writes `out/poster.jpg`.

## 7. Mix and finish

```bash
python3 SKILL_DIR/scripts/mix.py reels/<slug> [--music <file|none>] [--music-volume 0.25] [--no-sfx]
```
VO at its timeline starts, music trimmed with fades and **sidechain-ducked under the voice**, SFX at their cues (`timeline.json` → `sfx`), loudness to **-14 LUFS / -1.5 dBTP**, muxed → `out/final.mp4`. Writes `out/credits.txt` if the music needs attribution.

Verify lightly: ffprobe duration matches the timeline, Read 2–3 frames.

## 8. Deliver

Report: `out/final.mp4`, `out/poster.jpg`, duration, segment treatments, voice and music, credit line, and anything the user must supply. Offer to re-roll a scene. Uploading to Kuple (`set_story_final_video`) is outward-facing: only when asked.

## Re-rolls

| Change | Re-run |
|---|---|
| a voice line | story.json → `voice.py --segment N --force` → stills → render → mix |
| one image | sharpen prompt → `gen_images.py --segment N --force` → render → mix |
| motion / text / effects | edit `index.html` → stills → render → mix |
| music / levels | `mix.py` only |

## Troubleshooting

- **Black frames in three.js:** WebGL failed headless. render.mjs passes swiftshader flags; the runtime's `Reel.three()` sets `preserveDrawingBuffer: true`.
- **Fallback font flashes:** use local fonts in `composition/assets/fonts/` with `@font-face`; `Reel.ready()` waits on `document.fonts.ready`.
- **Images missing:** paths must be relative to `composition/` (served over local http).
- **Slow render:** ~0.1–0.2s/frame is normal. Iterate with `--stills` and `--from/--to`.
- **agy produced nothing:** read the `.agy.log`; usually agy needed permission for its image tool or to write the file. Ask the user how to allow it.
