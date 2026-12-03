---
name: video-generator
description: Turn a story or topic into an engaging narrated video (reel/short/long). Works for character stories (uses or GENERATES character reference sheets in characters/) and for narrative/explainer videos with no fixed cast (psychology, facts, history, motivation, horror, mystery). Writes a Hinglish (or other language) storytelling script, voices it with ElevenLabs (default voice Aarush), generates 2-4 Codex images per scene for rich visuals, adds background music and reel-style captions, and assembles an MP4. Use when the user wants a video, reel, short, storyboard, or narrated slideshow from a story, idea or topic.
---

# Video Generator (v2)

Story / topic → script with multi-shot scenes → ElevenLabs voiceover + music → Codex images (several per scene) → captioned MP4.

All code is in `scripts/pipeline.py` next to this file (`SKILL_DIR` = this directory). Run every command from the project root (the folder with `characters/` and `.env`).

## Defaults (use unless the user says otherwise)

| Setting | Default |
|---|---|
| Language | **Hinglish**: casual spoken Hindi + English mix. `narration` = Roman-script Hinglish (used for captions), `tts` = same line with Hindi words in Devanagari and English words in Latin (TTS pronounces it better) plus v3 audio tags |
| Voice | ElevenLabs **Aarush – Intense Horror Storyteller** (`zls5CqZjXrhnFftrAPoh`), model `eleven_v3` |
| Visual density | **2–4 shots per scene**, a new image every ~3–4 s of narration |
| Music | ElevenLabs Music, instrumental, matched to the genre, ducked under the voice |
| Captions | burned in, 3–4 words at a time, uppercase, names/keywords highlighted yellow |
| Aspect | 16:9 (ask if it's for Reels/Shorts → 9:16) |
| Style | ask, or pick one that fits the genre (see below) |

API key: `ELEVEN_LABS_API_KEY` in `.env` at the project root. Tools: `codex` (image generation enabled), `ffmpeg-full` (`brew install ffmpeg-full`; needed for captions). If a tool is missing, install it.

## Folder layout

```
characters/<Name>/        reference images (+ description.md); make-character writes <name>_sheet.png here
projects/<slug>/
  story.md                original story / topic notes, verbatim
  script.json             source of truth
  audio/scene_XX.wav      voice per scene (+ .mp3 raw), audio/music.mp3
  images/scene_XX_K.png   shot K of scene XX (+ .prompt.txt, .codex.log)
  video/final.mp4         finished video, video/final.srt, video/captions.ass
```

## Workflow

### 1. Pick the mode and collect inputs
- **Character story**: recurring named characters (office drama, romance, comedy series, kids' story).
- **Narrative / explainer**: a topic or idea told as a story (psychology facts, "why your brain…", history, true crime, motivation, horror). Usually no fixed cast. Use anonymous people, symbolic imagery and situations. If a recurring face would help (a narrator-host, or "Aman" as the everyman example), create one with `make-character`.

Ask only for what's missing: the story or topic, approximate length (reel ≈ 45–90 s, long ≈ 3–8 min), aspect, and art style. Don't ask about language or voice; use the defaults.

### 2. Characters: use existing ones or generate them
```
python3 SKILL_DIR/scripts/pipeline.py characters
```
- Look at every reference image with Read and write a **concrete visual description** (age, build, face, hair, skin tone, signature outfit and colors, distinctive features), plus a one-line **personality** (how they move, react and dress, and their quirks). Weak characters produce weak videos, so give each one a clear visual hook and an attitude.
- **Generating a new character** (the user has no images, or asks for one):
  ```
  python3 SKILL_DIR/scripts/pipeline.py make-character <Name> --desc "<look + outfit + personality>" [--style "..."] [--ref photo.jpg]
  ```
  This writes `characters/<Name>/<name>_sheet.png` (a turnaround plus a 6-expression model sheet) and `description.md`. Run several in parallel (background Bash). **Show each sheet to the user (Read) and get approval** before using it. Redo with `--force` and a sharper `--desc` if it's bland.
  Write `--desc` like a character designer: silhouette, signature item, palette, one odd detail. For example: *"28, lanky, oversized round glasses that slide down his nose, always in a mustard hoodie over a formal shirt, nervous half-smile"*.

### 3. Write the script (`projects/<slug>/script.json`)

```json
{
  "title": "Office Triangle – Part 1",
  "mode": "characters",
  "style": "warm hand-drawn 2D animated illustration, Indian slice-of-life, clean ink outlines, golden office light",
  "world": "modern glass corporate office in Gurgaon, open-plan desks, plants, chai cups, evening sun",
  "aspect": "16:9",
  "language": "hinglish",
  "voice": {"provider": "elevenlabs", "voice_id": "zls5CqZjXrhnFftrAPoh", "name": "Aarush", "model": "eleven_v3"},
  "music": {"prompt": "playful quirky Indian rom-com score, pizzicato, tabla, ukulele, instrumental", "volume": 0.3},
  "captions": {"words": 4, "highlight": ["Rohan", "Raghav", "Shruti", "IIT"]},
  "characters": {
    "Rohan": {"description": "late 20s, messy wavy hair, stubble, beige rolled-sleeve shirt, blue lanyard, brown backpack",
              "personality": "quiet genius, overthinks, shy smile", "refs": ["characters/rohan.png"]}
  },
  "scenes": [
    {
      "id": 1,
      "narration": "Ek office. Ek new joinee. Aur do ladke... jo kuch bhi karenge.",
      "tts": "[mysterious] एक office. एक new joinee. और दो लड़के... जो कुछ भी करेंगे।",
      "shots": [
        {"visual": "...", "shot": "extreme wide establishing, low angle", "characters": [], "mood": "golden sunrise"},
        {"visual": "...", "shot": "close-up", "characters": ["Rohan"], "motion": "punch", "weight": 1.5}
      ]
    }
  ]
}
```
- `voice` may also be a plain macOS `say` voice name (offline fallback). Other ElevenLabs voices can be found with `pipeline.py voices --search "hindi storyteller"`.
- Optional per-shot fields: `mood`, `weight` (relative screen time, default 1), `motion` (`in|out|left|right|up|punch`, auto-cycled when omitted).
- `music` is optional. Omit it for no music.

**Writing the narration (engagement rules):**
- **Hook in the first 3 seconds**: a question, a bold claim or a tension line. Never open with "Once upon a time".
- Short spoken sentences, 1–3 per scene (~6–15 s). Use pauses (`...`), punchlines, rhetorical questions and "aap"/"tum" direct address.
- Build open loops ("lekin asli twist toh abhi baaki hai...") and pay them off. End on a payoff plus a CTA, or a cliffhanger for series.
- `tts` can carry eleven_v3 audio tags: `[mysterious] [excited] [whispers] [laughs] [sighs] [dramatic] [chuckles] [pause]`. Use 1–2 per scene, never in `narration`.
- Narrative/psychology videos: hook with the effect ("Kya aapne notice kiya…"), give a name to the concept, show one relatable everyday example as a mini-story, a surprising fact or study (only if real, no made-up stats), a takeaway, then a CTA.

**Writing the shots (visual rules):**
- Don't write generic shots. Every `visual` names **who, doing what, with what expression, where, and with which props**. Bad: "Rohan at his desk". Good: "Rohan hunched at a cluttered desk at 7am, the only lit monitor in a dark office, three empty chai cups, sticky notes everywhere, eyes narrowed in focus, a bug-fix breakthrough smile starting".
- Each scene's shots should **progress** like film editing: establish → action → reaction/close-up → detail/insert. Vary scale (extreme wide / wide / medium / close-up / extreme close-up on eyes, hands, an object), angle (low, high, over-the-shoulder, POV, top-down) and lighting.
- Use **insert shots** for texture: an Uber app showing surge (no readable text), car keys falling, a coffee cup steaming.
- Max 3 characters per shot. Prefer 1–2 for cleaner faces.
- For narrative mode, use visual metaphors (a brain as a maze, a man shrinking under a giant phone, a mirror reflection that disagrees), cinematic real-life situations, and dramatic lighting.
- Never ask for text, captions or speech bubbles in an image.

**Style presets** (pick by genre): office/comedy → "warm hand-drawn 2D animated illustration, clean ink outlines"; psychology/explainer → "cinematic semi-realistic digital painting, moody teal-orange lighting, film grain"; horror/mystery → "dark cinematic illustration, deep shadows, single cold light source, fog"; kids → "soft 3D Pixar-like render, bright pastel palette".

**CHECKPOINT:** show the user a compact table (scene #, narration, the shot list summarised) and get approval or edits.

### 4. Voice + music
```
python3 SKILL_DIR/scripts/pipeline.py voice projects/<slug>            # [--scene 3 --force]
python3 SKILL_DIR/scripts/pipeline.py music projects/<slug>            # optional
```
Writes `audio/scene_XX.wav` and records `duration` per scene. To spot-check, transcribe a clip with ElevenLabs STT (`POST /v1/speech-to-text`, `model_id=scribe_v1`) and confirm the audio tags weren't read aloud.

### 5. Images (Codex)
```
python3 SKILL_DIR/scripts/pipeline.py images projects/<slug> [--parallel 4] [--scene N] [--shot K] [--force]
```
Each shot takes about 1–2 minutes, so run it in the background (`run_in_background`) and start voice/music meanwhile. Then **Read every image** and check:
- the character matches the reference (face, hair, outfit, colors)
- the expression and acting match the moment, and the composition isn't generic
- no text, watermarks or anatomy errors

Fix bad shots by sharpening the `visual` and re-running with `--scene N --shot K --force` (max 2 retries, then flag it).

**CHECKPOINT:** tell the user the images are ready and which ones were regenerated.

### 6. Assemble
```
python3 SKILL_DIR/scripts/pipeline.py assemble projects/<slug> [--no-captions] [--no-music] [--no-motion] [--pad 0.5]
```
Each shot gets its own Ken Burns move (zoom/pan cycle, or `motion` per shot) and is timed within its scene's narration. The narration track, the ducked music, loudness normalisation (-14 LUFS) and the burned captions are all done in one pass. Output: `video/final.mp4` and `video/final.srt`. Extract a few frames with ffmpeg and Read them to verify the captions.

### 7. Report
The path, duration, scene/shot count, voice used, and how to tweak: edit `script.json`, then re-run `voice --scene N --force` / `images --scene N --shot K --force`, then `assemble`.

## Status / resuming
`python3 SKILL_DIR/scripts/pipeline.py status projects/<slug>`. Every step skips existing outputs, so re-run after any interruption.

## Troubleshooting
- **Codex image gen unavailable**: `codex features list | grep image_generation`; enable it with `codex features enable image_generation`; log in with `codex login`.
- **Image not saved to the path**: the script falls back to the newest PNG under `~/.codex/generated_images/`. Otherwise read the shot's `.codex.log`.
- **Character drift**: add a sharper `description` and `personality`, use a clean front-facing sheet (`make-character`), and keep 1–2 characters per shot.
- **Captions skipped**: plain `ffmpeg` lacks libass. `brew install ffmpeg-full` (the script auto-detects `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg`).
- **Voice reads tags aloud / wrong language**: tags only work on `eleven_v3`. For other models remove the tags. Keep the Hindi parts of `tts` in Devanagari.
- **ElevenLabs 401/quota**: check `ELEVEN_LABS_API_KEY` in `.env` and the account's credits.
