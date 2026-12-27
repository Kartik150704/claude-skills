---
name: reel-generator
description: Make vertical Instagram Reels / TikTok / YouTube Shorts as finished MP4s. The format is a rapid-fire hook (images or words flashing every ~0.3 s over a sound effect), then a calmer story told over a song with captions, cuts and motion synced to the beat, then more story built around a reference image. Generates sound effects with ElevenLabs, creates text cards when images are missing, and offers transitions such as a vertical stage-curtain close. Use this skill whenever the user wants to make a reel, short, story video, hook video, a "fast flashing images" intro, a beat-synced slideshow, or a captioned story video from photos, even if they never say "reel". Also use it for product-launch ad effects (keynote title cards, an evolution montage with one word held over beat cuts, a notification badge counter, a letter-to-logo morph, an AI aura glow ring, falling icon piles), and for kinetic typography (sentences that write themselves word by word with reflow, poster lockup text tucked behind the subject of a photo (text-behind-person mask effect), a realistic top-down MacBook keyboard reveal where the backlight scans off and keys light up spelling a word on the keycaps, one-word punches, active-word captions, kinetic stacks, camera-follow typing, cinematic letter reveals) and for animated text effects such as typewriter text typing out letter by letter, word-by-word pops on the beat, scramble/decode, glitch, highlight/marker, letter drop, slam, karaoke or glowing text, with a sound on every letter or word, and for inventing new text effects on request.
---

# Reel Generator

Build a 9:16 MP4 reel with this three-part structure:

```
┌── HOOK (1.5–3 s) ─────────┐┌── OPENING (3–8 s) ───────┐┌── STORY (6–20 s) ────────────┐
 6–12 flashes, ≤0.5 s each     the pace drops; the song     story continues around the
 (photos or single words)      starts; 1–3 calm scenes      reference image; captions
 fast SFX bed + tick per cut   with captions, beat-synced   land on beats; ends on payoff
└───────────────────────────┘└──────────────────────────┘└──────────────────────────────┘
          ▲ a transition effect (e.g. stage curtain) marks the switch from chaos to calm
```

The hook works because the contrast is sharp. Rapid flashing images grab attention, and then the sudden calm and the start of the song make the viewer stay. Keep that contrast strong: the hook should feel frantic and the story should breathe.

All rendering goes through `scripts/render_reel.py`. It reads a JSON config and handles the ffmpeg work: motion, captions, transitions, beat sync and audio mixing. Your job is the creative direction. Choose the story, the hook items, the captions, the effects and the sounds, then write the config.

## Recipes (whole reels) and the user's working rules

**Recipes** are complete, approved reels saved as templates in `recipes/`. `python3 scripts/effects.py recipes` lists them; `effects.py recipe year_recap path/reel.json --set LINE="..."` writes a full config and prints the prep steps.
- `year_recap`: the 2026 founder recap. Year digits with a photo inside, one per beat, on black → dark 0.15 s photo flashes with a typewriter line ("As an entrepreneur, / my work is...") → real MacBook keyboard typing the keyword (silent) → the song hits and the products play as browser tabs.

**Rules learned from this user (follow them by default):**
- **Match references exactly.** When given a reference video, study it frame by frame (OCR with `scripts/tools/bin/ocr`, frame grids, cut detection) and reproduce it. Use real footage or plates from it when the user asks for "real".
- **Real over drawn.** Prefer real photos, real site screenshots, real logos and real recordings to hand-drawn imitations. Use HTML templates for designed product scenes.
- **Photos:** convert HEIC with `sips`, fix rotation, use the dark trend grade (`grade: dark`), keep flashes at **0.15 s** with no repeated photos, and remove any photo the user asks to drop.
- **Text over photos:** either the photo inside the letters on pure black (`fill_image`, no background photo, no shake), or a typewriter line in white highlight boxes over dark flashes. Keep text inside the frame and on the intended number of lines.
- **Audio plan:** follow the user's exact layout (e.g. beat file until a scene, silent keyboard reveal, then the song suddenly from 0:00). Fade the beat out smoothly (`beat_bed_fade` ≈ 1.2 s) and never cut sound abruptly unless asked. Measure levels per section after rendering, and say so if you couldn't listen.
- **Sounds must be audible on phones:** check that an SFX has midrange or high-end content (pure 808 sub-bass is inaudible on laptop and phone speakers). When the user asks for sounds "from the internet", use Mixkit (free licence; read the category page HTML for `assets.mixkit.co/.../<id>-preview.mp3`).
- **Never let a shot sit still** and never repeat the same transition back to back. Vary the switches (click, typed URL, ⌃⇥, swipe, zoom).
- **Don't guess facts** about the user's products. Take names, taglines and URLs from the sites (`<title>`, meta description) and ask when unsure.
- After any approved effect or reel, **save it**: an effect preset in `effects/`, a whole reel in `recipes/`, and commit.

## HTML templates for designed scenes
When the user wants a scene to look designed or premium (product cards, UI, mockups), build it as an HTML template (`templates/<name>/index.html`) and use a scene with `"html": {"template": ..., "data": {...}}`. The `product` template is a phone mockup with the live site scrolling. **`browser_tour`** shows several products as tabs of one desktop browser with varied tab-switch transitions (click, typed URL, ⌃⇥ slide, swipe, zoom). Prefer it when showing more than one product, and never repeat the same transition back to back. Read `references/html-templates.md`. Capture product screens with `scripts/html/capture_site.mjs`.

## Never let a shot sit still
Trend reels keep moving. After rendering, check for frozen stretches (frames barely changing for over 0.5 s) and fix them: `unit_punch` (a camera kick on every word or letter landing, 0.05–0.12), `push` (a slow creep-in, 0.05–0.35), scene `motion_amount` 0.15–0.25 on photos, `push_cut` 0.08–0.12 plus `shake` 4–8 on montage flashes. Keep big text inside the frame at peak zoom.

## Dark trend grade
Real photos in trend reels are usually graded dark and moody. Use `"grade": "dark"` on `montage` effects, `"fill_grade"` on photo-filled text, or `python3 scripts/grade.py in.jpg out.jpg --look dark` for any image (looks: `dark`, `dark_soft`). iPhone HEIC photos must be converted first: `sips -s format jpeg in.HEIC --out out.jpg`.

## Effects library (saved, ready-to-use effects)

Every effect the user has approved is saved as a preset in `effects/` (a scene template, its parameters and its sound prompts). **When the user names one of these effects, or asks for "the keyboard effect", "the lockup", "text behind", "the montage", "the badge" and so on, start from the preset** instead of rebuilding it:

```bash
python3 scripts/effects.py list                                      # names + titles
python3 scripts/effects.py show text_behind_subject                  # full preset
python3 scripts/effects.py add keyboard_reveal reels/<slug>/reel.json --set WORD=CREATE --sounds
```
`add` appends the filled scene to the reel config. `--sounds` generates any missing `audio/<name>.mp3` with ElevenLabs. Presets: `keyboard_reveal`, `lockup_text`, `text_behind_subject`, `quick_words_photo`, `image_in_letters`, `word_by_word`, `keynote_card`, `evolution_montage`, `badge_counter`, `logo_morph`, `aura_glow`, `falling_pile`, `year_reveal`, `typewriter_over_flashes`, `product_card`, `browser_tour` (see `effects/README.md`). When a new effect gets the user's approval, save it here as a new preset JSON too.

## 0. Preflight (once per session)

```bash
which ffmpeg && python3 -c "import PIL" || pip3 install --user pillow
```

Text is drawn with Pillow because many ffmpeg builds have no `drawtext`. The ElevenLabs key is read from `ELEVENLABS_API_KEY` in the environment or the nearest `.env` (the current directory and its parents). Don't print the key.

## 1. Understand the reel

Work out the following from the request. Ask only for what is missing and actually matters:

- **Story:** what happens? It can be one sentence, such as "how I went from 0 to 10k followers" or "my grandmother's recipe".
- **Hook items:** a folder of images, or words and phrases to flash. If there are neither, write 6–10 punchy words that tease the story ("WAIT", "3 YEARS", "ONE PHOTO", "CHANGED", "EVERYTHING").
- **Reference image:** the key image the story is told around, such as the product, the person or the place.
- **Song:** an audio file from the user. If there is none, offer ElevenLabs music generation. As a last resort, use the synthetic beat and say that you did.
- **Captions:** yes or no, and the lines. Captions are optional. A reel that is only song and visuals is fine if the user wants that.

Keep each reel in its own folder, e.g. `reels/<slug>/` containing `images/`, `audio/`, `reel.json` and `out/`.

## 2. Ask about effects

The user expects to choose effects. If you can ask questions (for example with an AskUserQuestion tool) and they haven't already said what they want, ask **one** short round. Keep it to 2–3 questions with concrete options, and put your recommendation first:

When the reel has animated text, add a question about the text style (e.g. Typewriter ★ · Word pop on beats · Scramble/glitch · Slam), or offer a combination, and say they can describe any effect they like.

1. **Hook → story transition**: Stage curtain (vertical) ★ · Curtain close · Flash white · Zoom in · Hard cut
2. **Scene-to-scene transitions**: Crossfade ★ · Slide up · Curtain open · Flash white · Hard cuts on the beat
3. **Motion on story scenes**: Slow zoom (Ken Burns) ★ · Beat pulse · Pans · Shake (high energy)

Optionally also ask about hook speed (0.2 / 0.3 ★ / 0.45 s per flash).

`references/effects.md` describes every effect and when it fits. Read it when the user asks for something you don't recognise ("glitch", "blinds", "iris") or wants to see the full list. If you can't ask, or the user said "just make it", choose the starred defaults and list what you chose in the final message so they can change it.

## 3. Sound

Generate the SFX with `scripts/elevenlabs_audio.py`. Always pass `--fallback` so that a missing key or a network error doesn't block the render:

```bash
S=<skill-dir>/scripts
python3 $S/elevenlabs_audio.py sfx --prompt "fast rhythmic ticking clock, tense, 8 ticks per second" --duration 3 --loop --out audio/hook_bed.mp3 --fallback bed
python3 $S/elevenlabs_audio.py sfx --prompt "single crisp camera shutter click" --duration 0.5 --out audio/cut.mp3 --fallback shutter
python3 $S/elevenlabs_audio.py sfx --prompt "deep cinematic whoosh transition" --duration 1 --out audio/whoosh.mp3 --fallback whoosh
# only if the user has no song and wants one generated:
python3 $S/elevenlabs_audio.py music --prompt "emotional lo-fi piano, soft drums, 90 bpm" --seconds 30 --out audio/song.mp3 --fallback beat
```

Match the SFX prompts to the mood of the story. A tense mystery suits ticking and heartbeats. A glow-up suits camera shutters and risers. Travel suits film-reel clicks. `references/effects.md` lists more prompt ideas. If the output JSON says `"source": "fallback"`, tell the user plainly that ElevenLabs wasn't used (and why) and that the sounds are basic placeholders.

The cut SFX plays on every flash, so it has to be very short (under 0.2 s of real sound). Otherwise the clicks blur into noise.

## 4. Images

- Hook items and scenes take `"image"`, `"video"` or `"text"`. A `"text"` item becomes a bold full-screen card. Colours cycle through a high-contrast palette, or you can set `bg`/`fg`, including gradients like `"#ff0080,#7928ca"`.
- If the user has no images and an image-generation tool is available in this session, you may use it. Otherwise use text cards and say so. Never pass off placeholder cards as real photos.
- The renderer fixes EXIF rotation and crops everything to fill 9:16, so landscape photos are fine. The important part of each photo should be near the centre.

## 5. Write `reel.json`

Read `references/config.md` for the full schema. A typical config:

```json
{
  "output": "out/reel.mp4",
  "caption_style": "outline",
  "hook": {
    "items": [{"image": "images/1.jpg"}, {"text": "WAIT"}, {"image": "images/2.jpg"}, {"text": "WHAT?"}],
    "item_duration": 0.3,
    "motion": "punch",
    "flash": false,
    "bed_sfx": "audio/hook_bed.mp3",
    "cut_sfx": "audio/cut.mp3"
  },
  "scenes": [
    {"section": "opening", "image": "images/3.jpg", "beats": 4, "motion": "zoom_in",
     "captions": ["3 years ago", "I had nothing"],
     "transition": {"type": "curtain", "duration": 0.9, "color": "#0E0E0E", "sfx": "audio/whoosh.mp3"}},
    {"section": "story", "image": "images/reference.jpg", "beats": 8, "motion": "pulse",
     "captions": ["then I found this", "and everything changed"],
     "transition": {"type": "crossfade", "duration": 0.4}}
  ],
  "audio": {"song": "audio/song.mp3", "song_start": 0, "sync_to_beats": true, "fade_out": 1.2}
}
```

How the beat sync works: when a song is set, scene cuts snap to the nearest detected beat. `"beats": N` makes a scene last exactly N beats, which is the easiest way to feel musical. Use `"duration"` (seconds) when there is no song. A caption list of plain strings is spread evenly across the scene. Use `{"text", "start", "end"}` objects when a line must land at an exact moment.

If the song has a quiet intro, set `song_start` to the drop or the chorus. The story should begin on energy, not silence.

## 5a. Sentence styles (kinetic typography): use these for any sentence

When a **sentence** appears on screen (a story line, hook, punchline, quote or CTA), make it write itself with a sentence style rather than a static caption or a single-word effect. Put `{"sentence": "<style>", "text": "..."}` in a scene's `texts`:

- **`quick_words` (main effect 1, for photos):** fast word-by-word writing over the photo. Add a scene `"mask": {"dim": 0.55, "blur": 10, "start": 0.35}` so the photo dims and blurs as the text starts
- **`image_text` (main effect 2, for photos):** big letters cut out of the photo over a darkened copy of it (mask `dim` 0.85). `"reveal": true` zooms through the letters into the full photo
- **`lockup`:** poster text that snaps in word by word in bold condensed caps: left-aligned stacks, or a lockup around a huge red `*WORD*` ("THE / *BLOOD* / SIR"). Add **`"behind": true`** to tuck any text behind the photo's subject (people, hands, phones) using an Apple Vision matte (the mask effect). Place it so the subject covers only part of the word. See `references/kinetic.md`
- `build`: word by word, the line re-centring as it grows (for text-only scenes)
- `keyboard`: a REAL MacBook (photo plates from the user's reference video, in `assets/macbook/`). Keycaps lit, then the keys go black with glowing legends, the legends switch off at random key by key, then the word appears letter by letter as white legends on real QWERTY keys (laptop key sound per letter). No on-screen text. See `references/kinetic.md`
- `punch`: one huge word at a time on the beat (hooks)
- `captions`: 3-word pages with a sliding active-word box (subtitles)
- `stack`: each word its own line at equal width while the camera pulls back (quotes)
- `cinematic`: letters resolve from a blur with tightening tracking (trailer titles)
- `assemble`: letters fly in and lock into place (payoffs)

Markup: `*emphasis*` (accent colour, `box` or `underline`, `emph_font`), `**big**` (bigger, with a camera kick), `~strike~` (crossed out, then the replacement word), `/` (line break), `|` (page break). Sounds sync per `words`, `chars`, `emph`, `strike`, `in_end` and more. `on_beats` lands words on the beat. Read `references/kinetic.md` for every field and recipe. When a scene has an image, default to the two main effects and alternate them across scenes. Don't suggest `camera_type`; the user found it weak, so use it only if they ask for it by name.

## 5a-2. Launch-ad effects (product reels)

For product, app or brand reels, `scripts/ad_fx.py` adds six effects (go in `texts` as `{"effect": ...}`), rebuilt from the user's reference ad `Trending/references/good-ad.mp4`:
- `keynote`: minimal Apple-style title card (small white SF Semibold on black, words fade in; `**word**` bigger and Bold)
- `montage`: one big word held while photos cut on the beat, oldest to newest ("Light": torch → candle → bulb → LED); groups chain
- `badge`: app icon with a red notification badge ticking 6 → 7 → 15 → 99, with a ding per count
- `logo_morph`: "Until **now.**", then the "o" grows and becomes the logo, with an optional wordmark
- `aura`: soft iridescent "AI is working" light ring around a screenshot or card, or a line of text
- `pile`: icons (envelopes) fall and stack into a heap

Use the ad's structure as the template (premise → montage → pivot → turn → logo reveal → demo with aura → contrast lines → CTA), compressed to 25–40 s. Read `references/ad-effects.md` before using them.

## 5b. Animated text effects (per-word / label effects)

Any scene (and the hook) can carry a `texts` list of animated text elements. Use them instead of, or alongside, plain `captions` when text is a main part of the reel: openers, punchlines, kinetic-typography reels, CTAs. Each element has an `in` effect (entrance), an optional `loop` (emphasis while on screen) and an optional `out` (exit). **Effects stack:** pass a list, e.g. `"in": ["fade_up", "highlight"], "loop": ["glow", "float"]`. A scene with `"color": "#111,#222"` gives a plain or gradient background for text-only scenes.

```json
{"section": "opening", "color": "#0F0F12,#1E1E26", "beats": 6,
 "texts": [{"text": "I almost quit.", "font": "typewriter", "size": 118, "start": 0.4,
            "in": "typewriter", "out": "typewriter_back", "options": {"cps": 11},
            "sfx": [{"file": "audio/key.mp3", "on": "in"}, {"file": "audio/ding.mp3", "on": "in_end", "volume": 0.5}]}]}
```

- **Sound per letter or word:** `sfx` with `on: "in"` plays on every event of the entrance, i.e. each typed character, popped word or dropped letter. `in_end` gives the moment the text completes (a ding or a slam boom). Make those sounds with `elevenlabs_audio.py sfx ... --trim 0.25` so they start instantly. Typical set: key click, pop, boom, glitch, whoosh, marker swipe, bell ding.
- **Beat sync:** `"start": "beat:2"` starts the text on the 2nd beat of the scene. `"on_beats": true` lands each word (or char or line) of the entrance on consecutive beats. `pulse` and `bounce` loops follow the song's beats.
- **Pick effects to fit the moment.** Typewriter suits confessions and story openers. `word_pop` on beats suits a drop. Scramble plus glitch suits tech. Slam suits a pattern interrupt. Highlight suits the key insight. `mask_up` plus glow suits a CTA. `references/text-effects.md` has the full list, every field, good combinations and the effect API. Read it before writing `texts`.
- **New effects on the fly:** if the user describes an effect that doesn't exist ("letters spin in", "words zoom from the camera one by one", "stamp"), write it as a small Python file in `scripts/custom_effects/`. Follow the "Creating a new effect" section of `references/text-effects.md`, using `custom_effects/stamp.py` as the template. Preview it with `scripts/text_fx.py preview ...` and look at a frame before using it in the reel. New effects persist for future reels.
- `python3 scripts/text_fx.py list` prints every effect, including custom ones.

## 6. Render and check

```bash
python3 <skill-dir>/scripts/render_reel.py reels/<slug>/reel.json --dry-run   # timeline only, instant
python3 <skill-dir>/scripts/render_reel.py reels/<slug>/reel.json             # full render (~5–30 s)
```

The render prints a timeline and writes `out/reel_contact.jpg`, a strip of frames from the hook and from each scene. **Look at the contact sheet** (open the image) before reporting done. Check that captions are readable and not covering faces, that the crops kept the subject, and that text cards aren't clipped. Fix problems in the config and re-render. It's cheap.

## 7. Deliver

Tell the user:
- the path to the MP4 and its duration
- the structure in brief: hook N flashes × X s → transition → scenes and their captions
- the effects and sounds used, and whether each sound came from ElevenLabs or a fallback
- 1–2 easy tweaks they could ask for (a different transition, a faster hook, other caption lines)

## Craft notes

- **Hook items:** 6–12 items. Fewer feels weak and more feels like noise. Mix photos with 1–3 word cards. The last flash should tease the story, because it is what the viewer sees right before the calm.
- **Captions:** keep them to 7 words or fewer per line, one idea per line, and roughly one line per 2–4 beats. Write in a spoken voice ("I almost quit." beats "The protagonist nearly gave up.").
- **Pacing:** the opening is slower than the hook but still moves: 1–3 scenes of 2–4 s each. The reference-image section can hold longer, and pans and slow zooms keep a long still alive.
- **Ending:** finish on a payoff line or a CTA scene. The song fades out over `fade_out` seconds.
- **Length:** 15–35 s total is the sweet spot for reels unless the user asks otherwise.
