---
name: story-to-reel
description: Render a finished storyboard into a real vertical video (MP4) on this Mac - pulls a Kuple script-writer story (segments with voiceover, visuals, on-screen text), voices it as ONE continuous ElevenLabs take, generates a slow calm ElevenLabs music bed, and animates it as a flat 2D minimal cartoon (SVG characters and props drawn and moved in HTML - not photos with Ken Burns), with word-synced captions, then mixes and renders a captioned Reel with a poster frame. Use this whenever the user has a script, story, storyboard or Kuple/content.kuple.in link and wants the actual video made, says "render this", "make the video", "generate the reel from the story", "turn the storyboard into a video", "animate this script", even if they don't say "skill" or name this one.
---

# story-to-reel

Storyboard in, finished Reel out. The story already exists (usually a Kuple script-writer story written with `/ig-reel`). This skill's job is production: voice, music, animation, render. It does not rewrite the script; if the script has a problem, say so and let the user fix it in the story.

The bar is the one `/brag` sets: modern, slick, professional, nothing on screen or in the soundtrack that doesn't earn its place, and **every frozen frame postable**.

`SKILL_DIR` = the directory holding this file. Scripts are in `SKILL_DIR/scripts/`, the HTML runtime and template in `SKILL_DIR/assets/`, deeper docs in `SKILL_DIR/references/`.

## What the user wants (hard defaults, learned the hard way)

These came from a user rejecting a reel as "rubbish, very bad audio, not professional". Do not regress them.

| Area | Default | Never |
|---|---|---|
| **Look** | **Animated flat 2D minimal cartoon.** Simple rounded characters (circle head, pill body, line limbs), flat props, 3-4 colour palette, lots of empty space. Characters and props are **SVG drawn in the composition and actually animated** (walk, point, lift, toss, fall), so every beat has real motion. | Photoreal AI images. A still photo with Ken Burns standing in for animation. Busy textures, gradients on everything, stock-photo vibes. |
| **Voice** | **One continuous ElevenLabs take** of the whole script (`voice.py`, default voice Amay), stability 0.7, style 0, pauses capped at ~0.3s. Segments are cut from the take by word timestamps. | One TTS call per segment (pitch/energy jumps each line). Fixed padding between lines (dead air). |
| **Music** | **Slow, calm, sparse bed** (~70 BPM piano/pads) generated with the ElevenLabs Music API (`music.py`), volume ~0.14, gentle ducking, long fades. | Upbeat 110+ BPM corporate tracks. Music loud enough to compete with the voice. Hard sidechain pumping. |
| **SFX** | Few and soft (pops, whooshes, a soft chime): only where something visibly lands. | An SFX on every cut. |

If the user explicitly asks for something else (photos, a different voice, energetic music), do that instead, but say which default you're leaving.

## Pipeline

```
Kuple story → story.json → plan.md (scenes, LOOK, character sheet)
           → voice.py (one take) → audio/voice.wav + timeline.json
           → music.py (ElevenLabs Music) → audio/music.mp3
           → composition: flat 2D SVG cartoon animation, pure function of t
             (HyperFrames via /brag:brag when the user asks for brag, else this skill's runtime)
           → render → mix (voice + calm bed + few SFX, -14 LUFS) → final.mp4 + poster.jpg
```

Every step writes into one project folder and skips work that already exists.

```
reels/<slug>/
  story.json            the Kuple story, verbatim (source of truth for words)
  plan.md               scene treatments, LOOK, character sheet, SFX cues
  audio/voice.wav       the single voice take (+ voice_raw.*, words.json)
  audio/music.mp3       the calm bed
  timeline.json         segment starts/durations/words (cut from the take), music, sfx
  composition/          index.html, runtime, timeline.js, assets/
  qa/                   stills for review
  out/                  video.mp4, final.mp4, poster.jpg, credits.txt
```

## 0. Preflight (once per machine)

```bash
bash SKILL_DIR/scripts/preflight.sh
```
Reports `ffmpeg`, Google Chrome, `node`, `puppeteer-core` + `three`, `codex`/`agy`, ElevenLabs key. **Ask before installing anything.**
- On this Mac Homebrew is owned by another user, so `brew install` fails. Static binaries already exist: put `~/.local/ffmpeg-static/node_modules/ffmpeg-static/ffmpeg` and `~/.local/hf-tools/node_modules/@ffprobe-installer/darwin-arm64/ffprobe` on PATH (symlink into a scratch `bin/`).
- ElevenLabs key is Creator tier: `pcm_44100` is refused (403); scripts use `pcm_24000`.

## 1. Pull the story

Script-writer MCP `get_story` with `format: "json"`. The story id is the last UUID in a `content.kuple.in/projects/<project>/stories/<story>` link. Save the response verbatim to `reels/<slug>/story.json`. Keep `version` as `expected_version` if you ever write back.

Read the main story for global direction (hook, loop, CTA) and every segment for `voiceover`, `script` (shot + `ON SCREEN:` card), `notes`. `notes` often carry honesty/legal constraints ("no logo", "use real footage for body change"); treat them as binding. In a cartoon, an illustrative change (posture, colour, a sparkle) is fine; never draw a before/after "result" the story says needs real footage.

## 2. Plan (`plan.md`)

- **LOOK line:** background colour, 2-3 flat accent colours, ink colour, one rounded display font, line weight, motion personality ("soft springy, 0.4-0.6s eases, nothing jittery").
- **Character sheet:** the one recurring character as SVG parts (head, hair, torso, arms, legs, finger) with named pivot points, so every scene reuses the same drawing and only poses change. Consistency is what makes it look professional.
- **One scene per segment**, each with a real action: what moves, how, on which spoken word. Turn the story's shot descriptions into cartoon actions (walk in and point, dumbbell curl, push tray away, toss shirts, step out of a door). Props are simple flat shapes.
- **Recurring motif** that carries the story (e.g. a chain/domino row that lights up). One motif, reused.
- On-screen cards from the story, short, in the safe zone. Captions burned in.
- **At most 3-4 motion ideas** repeated (pop-in with overshoot, slide, stagger, draw-on line). Transitions: soft push or a flat colour wipe; never a muddy crossfade between two busy frames.

**CHECKPOINT:** show the user the scene list + LOOK; proceed on approval.

## 3. Voice: one take → timeline

```bash
python3 SKILL_DIR/scripts/voice.py reels/<slug> [--voice <id>] [--stability 0.8] [--style 0] [--max-gap 0.32] [--force]
```
- Default voice **Amay** (`w2VczpnpJO48HDyBg1xV`, the user's chosen voice), stability 0.7, `eleven_multilingual_v2`. Alternatives they tried: Jessica (`cgSgspJ2msm6clMCkdW9`), Aarush (`zls5CqZjXrhnFftrAPoh`).
- Sends the **whole script in one request** with timestamps, caps every pause at `--max-gap` in the audio itself, then cuts segment boundaries at word times. Re-running without `--force` only re-tightens (free).
- Lists like "Diet. Gym. Skin." read with long pauses: commas ("Diet, gym, skin") read tighter. Punctuation tweaks are fine; word changes go back to the user.
- If the total drifts >15% from the story estimate, tell the user; the fix is cutting words, not speeding up.

## 4. Music: slow calm bed

```bash
python3 SKILL_DIR/scripts/music.py reels/<slug> [--prompt "..."] [--volume 0.14] [--force]
```
ElevenLabs Music API (`POST /v1/music`, works on Creator tier). Default prompt: slow ~70 BPM, soft felt piano, warm pads, light brushes, steady dynamics, no vocals. Listen-check isn't possible, so keep the prompt calm and the volume low. Bundled brag tracks are all upbeat 110 BPM: don't use them as a bed for this user unless asked.

## 5. Images (optional, only if a scene truly needs one)

The default reel draws everything in SVG. If a scene needs a complex illustrated background, generate it flat-cartoon:
```bash
python3 SKILL_DIR/scripts/gen_images.py reels/<slug> [--backend codex|agy] [--segment N] [--force] [--style "..."]
```
Default backend `codex` (`codex exec` image tool, ~50s/image, 1024x1536). agy's image tool has returned HTTP 500s. Default style is flat 2D minimal cartoon. Look at every image; re-roll drift (max 2), never ship text/logos.

## 6. Compose

Two engines:
- **HyperFrames** (when the user asks for `/brag:brag`, or wants HyperFrames): follow brag's plan → brief → hyperframes `check` → render flow, with this skill's voice/music files as the audio.
- **This skill's runtime** (`scaffold.py` + `assets/reel-runtime.js`, read `references/runtime.md`): every frame is a pure function of time; `render.mjs` seeks and screenshots.

Either way:
- **Draw, don't paste.** Character and props are inline SVG; animate transforms of their parts (arm rotate around shoulder, leg swing, head bob, squash-and-stretch on landings). Idle "breathing" (±2% scale) so nothing is ever frozen.
- **Hook card up at frame 1**, with motion in frame 1.
- **Readable:** ~0.3s per word settled (2-word card ≥0.8s). Fast in, then hold.
- **Safe zone** (1080x1920): text inside y 230-1440 and x < 850.
- **Captions** for all speech, 2-4 words per group, current word highlighted, just above y=1440, from the take's word timings.
- **Loop:** last frame matches the first (same pose, same card position).

## 7. Check, render, mix

1. Stills from the middle of every scene and every transition; read every one. Fix overflow, collisions, contrast, safe-zone breaks, and anything that looks static or clip-arty.
2. Full render (silent), poster from the strongest settled moment.
3. Mix:
   ```bash
   python3 SKILL_DIR/scripts/mix.py reels/<slug> [--music <file|none>] [--music-volume 0.14] [--no-sfx]
   ```
   Uses `voice_track` (the single take) at 0s, the calm bed with 1s/2s fades and gentle ducking (ratio 2.5, slow release: no pumping), SFX at cues, loudness -14 LUFS / -1.5 dBTP.
4. Verify: duration matches, loudness ≈ -14 LUFS, Read 2-3 frames.

## 8. Cover (designed, not a grabbed frame)

Design a dedicated Instagram cover as its own 1-second HTML composition in the same look (same character, icons, palette, font), then snapshot it to `cover.jpg`:
- 1080x1920, but everything that matters inside the **centre 3:4 crop (y 240-1680)**: the profile grid shows only that.
- Big hook headline (the story's hook words, key word on the highlight colour), a small label pill above it, a short sub-line, and **one visual metaphor of the idea** (e.g. falling dominoes carrying each life-area icon), with the character pointing at the headline.
- Check both the full frame and the 3:4 crop, then bake it as frame 0 of the final video (`overlay=enable='eq(n,0)'`, audio copied).
- Tell the user to pick it via "Add from camera roll" on Instagram's cover screen; a 1-frame cover is hard to hit with the frame picker.

## 9. Deliver

Report: `final.mp4`, `cover.jpg`, `poster.jpg`, duration, voice + music, anything the user must supply. Offer to re-roll a scene. Uploading to Kuple (`set_story_final_video`) is outward-facing: only when asked.

## Re-rolls

| Change | Re-run |
|---|---|
| a voice line | edit story.json → `voice.py --force` (whole take, keeps consistency) → re-time scenes → render → mix |
| pauses too long/short | `voice.py --max-gap 0.25` (no API call) |
| music | `music.py --force --prompt "..."` → `mix.py` |
| motion / text | edit composition → stills → render → mix |

## Troubleshooting

- **Black frames in three.js:** WebGL failed headless; render.mjs passes swiftshader flags.
- **Fallback font flashes:** bundle fonts in `composition/assets/fonts/` with `@font-face`.
- **ElevenLabs 403 `output_format_not_allowed`:** use `pcm_24000` / mp3 formats on non-Pro tiers.
- **Images missing (codex):** read `images/*.codex.log`; the image is in `~/.codex/generated_images/<thread_id>/`.
