# claude-skills

A collection of custom [Claude Code](https://claude.com/claude-code) skills.

| Skill | What it does |
|---|---|
| [`video-generator`](video-generator/) | Turns a story or topic into a narrated, captioned MP4 (reel, short or long video) |
| [`story-to-reel`](story-to-reel/) | Renders a finished Kuple storyboard into a vertical Reel with agy images, HTML + three.js motion and ffmpeg |
| [`reel-generator`](reel-generator/) | Vertical reels from photos + beats: hook flashes, kinetic typography, text behind the subject, real MacBook keyboard reveal, launch-ad effects, HTML product templates (browser tour), effects library and whole-reel recipes |
| [`video-editor`](video-editor/) | Cinematic motion graphics in EffectCraft and Blender, with ready-made effects such as **Real book highlight**: any word highlighted across dozens of real old books |

---

## video-generator

Turn a story or topic into an engaging narrated video. The pipeline is:

```
story / topic → script (multi-shot scenes) → ElevenLabs voiceover + music
              → Codex images (2–4 per scene) → captioned MP4
```

It supports two modes:

- **Character stories**: recurring named characters (office drama, romance, comedy series, kids' stories). It uses your reference images, or generates a character sheet for you.
- **Narrative / explainer**: a topic told as a story (psychology, facts, history, true crime, motivation, horror). No fixed cast needed.

### What you get

- A Hinglish storytelling script (other languages possible) with a hook in the first 3 seconds
- Voiceover from ElevenLabs (default voice: Aarush, model `eleven_v3`)
- Optional instrumental background music, ducked under the voice
- 2–4 AI-generated images per scene, each with its own Ken Burns move
- Reel-style burned-in captions (3–4 words at a time, keywords highlighted)
- `final.mp4` and `final.srt`, with loudness normalised to -14 LUFS

### Requirements

| Requirement | Notes |
|---|---|
| macOS + [Homebrew](https://brew.sh) | The script looks for ffmpeg at `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg` |
| Python 3 | Standard library only, no `pip install` needed |
| [Claude Code](https://claude.com/claude-code) | Runs the skill |
| `codex` CLI with image generation | `codex login`, then `codex features enable image_generation` |
| `ffmpeg-full` | `brew install ffmpeg-full` (plain `ffmpeg` has no libass, so captions get skipped) |
| ElevenLabs API key | Needs credits for voice, and music if you use it |

### Installation

Copy the skill folder into your Claude Code skills directory:

```bash
git clone https://github.com/Kartik150704/claude-skills.git
cp -R claude-skills/video-generator ~/.claude/skills/
```

Restart Claude Code so it picks up the skill.

### Setup

Work from a project folder (the "project root"). Create a `.env` file in it:

```bash
ELEVEN_LABS_API_KEY=your_key_here
```

`ELEVENLABS_API_KEY` and `XI_API_KEY` also work. Don't commit `.env`.

Your project root will look like this:

```
my-videos/
├── .env
├── characters/<Name>/      reference images, description.md, <name>_sheet.png
└── projects/<slug>/
    ├── story.md            your original story / topic notes
    ├── script.json         source of truth for the video
    ├── audio/              scene_XX.wav, music.mp3
    ├── images/             scene_XX_K.png (+ .prompt.txt, .codex.log)
    └── video/              final.mp4, final.srt, captions.ass
```

### Quick start

Open Claude Code in your project root and ask in plain language:

> Make a 60-second reel on why we procrastinate (psychology explainer, 9:16).

> Make a video from this story: *<paste story>*. Use my characters.

Claude then runs the workflow below, pausing for your approval at each checkpoint.

### Workflow

| Step | What happens | You do |
|---|---|---|
| 1. Inputs | Claude asks only for what's missing: the story or topic, length, aspect ratio and art style | Answer |
| 2. Characters | Reads your references, or generates a character sheet | **Approve each sheet** |
| 3. Script | Writes `script.json` with scenes, narration and shots | **Approve the scene table** |
| 4. Voice + music | Generates the voiceover for each scene and the background track | None |
| 5. Images | Generates every shot with Codex, then checks each one | **Review the images** |
| 6. Assemble | Combines the images, voice, music and captions into one MP4 | None |
| 7. Report | Gives you the path, duration, scene count and how to tweak | Watch it |

### Defaults

| Setting | Default |
|---|---|
| Language | Hinglish (casual Hindi + English) |
| Voice | ElevenLabs Aarush, `eleven_v3` |
| Aspect | 16:9. Ask for 9:16 for Reels/Shorts |
| Shots | 2–4 per scene, a new image every ~3–4 s |
| Music | Instrumental, matched to the genre |
| Captions | Burned in, uppercase, 4 words at a time |
| Reel length | ~45–90 s (long form ≈ 3–8 min) |

Style presets Claude picks from, by genre:

| Genre | Style |
|---|---|
| Office / comedy | Warm hand-drawn 2D animated illustration |
| Psychology / explainer | Cinematic semi-realistic digital painting, teal-orange lighting |
| Horror / mystery | Dark cinematic illustration, deep shadows, fog |
| Kids | Soft 3D Pixar-like render, pastel palette |

### Using the pipeline directly

Claude drives these commands for you, but you can run them yourself from the project root:

```bash
SKILL=~/.claude/skills/video-generator/scripts/pipeline.py

python3 $SKILL characters                                   # list characters and reference images
python3 $SKILL make-character Aman --desc "28, lanky, round glasses, mustard hoodie" [--style "..."] [--ref photo.jpg] [--force]
python3 $SKILL voices --search "hindi storyteller"          # find other ElevenLabs voices

python3 $SKILL voice    projects/<slug> [--scene 3] [--force]
python3 $SKILL music    projects/<slug> [--prompt "..."] [--force]
python3 $SKILL images   projects/<slug> [--parallel 4] [--scene N] [--shot K] [--force]
python3 $SKILL assemble projects/<slug> [--no-captions] [--no-music] [--no-motion] [--pad 0.5] [--fps 30]
python3 $SKILL status   projects/<slug>
```

Every step skips outputs that already exist, so you can re-run after an interruption.

### `script.json` reference

```json
{
  "title": "My Video",
  "mode": "characters",
  "style": "warm hand-drawn 2D animated illustration",
  "world": "modern glass office in Gurgaon, evening sun",
  "aspect": "16:9",
  "language": "hinglish",
  "voice": {"provider": "elevenlabs", "voice_id": "zls5CqZjXrhnFftrAPoh", "name": "Aarush", "model": "eleven_v3"},
  "music": {"prompt": "playful Indian rom-com score, instrumental", "volume": 0.3},
  "captions": {"words": 4, "highlight": ["Rohan", "IIT"]},
  "characters": {
    "Rohan": {"description": "late 20s, messy hair, beige shirt", "personality": "quiet genius", "refs": ["characters/rohan.png"]}
  },
  "scenes": [
    {
      "id": 1,
      "narration": "Ek office. Ek new joinee.",
      "tts": "[mysterious] एक office. एक new joinee.",
      "shots": [
        {"visual": "who, doing what, expression, where, props", "shot": "wide establishing, low angle", "characters": [], "mood": "golden sunrise"},
        {"visual": "...", "shot": "close-up", "characters": ["Rohan"], "motion": "punch", "weight": 1.5}
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `narration` | Roman-script text. Used for captions |
| `tts` | What the voice reads: Hindi in Devanagari, English in Latin, plus optional audio tags |
| `mode` | `characters` or narrative |
| `music` | Optional. Omit it for no music |
| `voice` | An ElevenLabs voice, or a plain macOS `say` voice name as an offline fallback |
| shot `weight` | Relative screen time (default 1) |
| shot `motion` | `in`, `out`, `left`, `right`, `up` or `punch`. Auto-cycled if omitted |
| shot `mood` | Lighting or atmosphere hint |

Audio tags work only with `eleven_v3`: `[mysterious] [excited] [whispers] [laughs] [sighs] [dramatic] [chuckles] [pause]`. Use 1–2 per scene and keep them out of `narration`.

### Tweaking a finished video

1. Edit `projects/<slug>/script.json`.
2. Re-run only what changed:
   ```bash
   python3 $SKILL voice  projects/<slug> --scene 3 --force
   python3 $SKILL images projects/<slug> --scene 3 --shot 2 --force
   python3 $SKILL assemble projects/<slug>
   ```

### Tips for good results

- **Hook in the first 3 seconds.** Open with a question, a bold claim or tension. Never "Once upon a time".
- **Keep scenes short.** 1–3 spoken sentences (~6–15 s) per scene.
- **Make shots specific.** Name who, doing what, with what expression, where and with which props. "Rohan at his desk" is weak. A hunched Rohan at 7am under the only lit monitor, with three empty chai cups, is strong.
- **Vary the camera.** Move from establishing shot to action to close-up to insert detail, and vary angle and lighting.
- **Keep faces clean.** Use 1–2 characters per shot (3 max).
- **No text in images.** Never ask for captions, signs or speech bubbles.
- **Only real facts.** No made-up stats in explainer videos.

### Troubleshooting

| Problem | Fix |
|---|---|
| Codex image generation unavailable | `codex features list \| grep image_generation`, then `codex features enable image_generation` and `codex login` |
| Image not saved to the expected path | The script falls back to the newest PNG in `~/.codex/generated_images/`. Otherwise read the shot's `.codex.log` |
| Character looks different between shots | Sharpen `description` and `personality`, make a clean sheet with `make-character`, and use 1–2 characters per shot |
| Captions missing | Plain `ffmpeg` lacks libass. Run `brew install ffmpeg-full` |
| Voice reads the tags aloud or the language sounds wrong | Tags only work on `eleven_v3`. Keep the Hindi parts of `tts` in Devanagari |
| ElevenLabs 401 or quota error | Check `ELEVEN_LABS_API_KEY` in `.env` and your account credits |

### Notes

- Image generation takes about 1–2 minutes per shot, so a long video takes a while. Claude runs it in the background.
- `.gitignore` excludes videos, audio and `.env`, so generated media and your API key aren't committed.

---

## story-to-reel

Turn a finished storyboard (a Kuple script-writer story, or a script pasted in chat) into a polished vertical Reel on your Mac. The pipeline is:

```
Kuple story → plan (treatment per segment) → ElevenLabs / say voiceover (word timings)
            → agy images → HTML + three.js composition (pure function of time)
            → Chrome frame-by-frame render → ffmpeg mix (ducked music, SFX, -14 LUFS) → final.mp4 + poster
```

### What you get

- One of four treatments per segment: `photo` (AI image + Ken Burns or 2.5D parallax), `graphic` (kinetic type), `three` (3D hero moment) or `mixed`
- Word-synced burned-in captions and reveals, from ElevenLabs' real word timestamps
- Tone presets, effects catalogue, beat-locked reveals, music and SFX choices borrowed from the brag skill
- Stills for review before every full render, a poster baked in as frame 0, and a music credit file when needed

### Requirements

| Requirement | Notes |
|---|---|
| macOS, Google Chrome, Node | Chrome is driven headless by `puppeteer-core` |
| `ffmpeg` | `brew install ffmpeg` (captions are drawn in HTML, so no libass build needed) |
| `puppeteer-core`, `three` | `npm install --prefix ~/.claude/skills/story-to-reel` |
| `agy` (Antigravity CLI) | Generates the images; pass any flags your setup needs with `--agy-args` |
| ElevenLabs API key | `ELEVENLABS_API_KEY` in `.env`; without one it falls back to macOS `say` |
| brag plugin (optional) | Supplies the bundled CC BY music and Kenney SFX |

### Installation

```bash
git clone https://github.com/Kartik150704/claude-skills.git
cp -R claude-skills/story-to-reel ~/.claude/skills/
npm install --prefix ~/.claude/skills/story-to-reel
bash ~/.claude/skills/story-to-reel/scripts/preflight.sh
```

### Quick start

In Claude Code: *"make the video from this story: https://content.kuple.in/projects/<project>/stories/<story>"*. Claude pulls the story, shows you the plan, then runs `voice.py` → `gen_images.py` → `scaffold.py` → writes the composition → `render.mjs --stills auto` → `render.mjs` → `mix.py`. Everything lands in `reels/<slug>/out/`.

## reel-generator

Makes finished 9:16 Reels / Shorts with ffmpeg, Pillow and HTML templates: rapid photo flashes, beat-synced cuts and transitions, ElevenLabs or Mixkit sound effects, kinetic typography and launch-ad effects. Every approved effect is saved as a preset, and whole reels as recipes.

### What's inside
- **Sentence styles** (`scripts/kinetic.py`): word-by-word build, fast words over a masked photo, photo inside the letters, poster lockups, punch, captions, stack, cinematic, assemble
- **Text behind the subject** (Apple Vision matte, `scripts/subject.py`), and the **real MacBook keyboard reveal** (photo plates in `assets/macbook/`)
- **Launch-ad effects** (`scripts/ad_fx.py`): keynote card, evolution montage, badge counter, letter-to-logo morph, AI aura ring, falling pile, logo sticker
- **HTML templates** (`templates/`, rendered frame by frame with puppeteer-core + Chrome or Brave): `product` (phone mockup) and `browser_tour` (products as browser tabs with varied tab-switch transitions)
- **Effects library** (`effects/*.json`) and **recipes** (`recipes/year_recap.json`, the 2026 founder recap)
- Dark trend grade, beat-bed / late song entry / smooth fades, OCR for analysing reference videos

### Requirements
| Need | Install |
|---|---|
| macOS (Apple Vision for subject mattes + OCR, `sips` for HEIC) | – |
| `ffmpeg` | `brew install ffmpeg` |
| Python 3 + Pillow | `pip3 install --user pillow` |
| Xcode command-line tools (`swiftc`) | `xcode-select --install` |
| Node + `puppeteer-core`, and Google Chrome or Brave | `npm install --prefix ~/.claude/skills/reel-generator` |
| ElevenLabs key (optional) | `ELEVENLABS_API_KEY` in the environment or a `.env` file |

### Installation
```bash
cp -R claude-skills/reel-generator ~/.claude/skills/
npm install --prefix ~/.claude/skills/reel-generator
```

### Quick start
```bash
S=~/.claude/skills/reel-generator/scripts
python3 $S/effects.py list                       # saved effects
python3 $S/effects.py add keyboard_reveal my-reel/reel.json --set WORD=CREATE --sounds
python3 $S/effects.py recipe year_recap my-reel/reel.json   # the whole 2026 recap structure
python3 $S/render_reel.py my-reel/reel.json      # render (add --dry-run for the timeline only)
```
Or just ask Claude: "make a reel…", "use the keyboard effect with BUILDING", "show my products as browser tabs".

### Notes
- The keyboard plates in `assets/macbook/` are frames from a reference video. Replace them with your own footage before using it publicly.
- Full option docs are in `reel-generator/references/` (`config.md`, `kinetic.md`, `ad-effects.md`, `html-templates.md`, `text-effects.md`).

---

## video-editor

Plans and builds motion-graphics videos, and hands back an editable `.ecproj` project and an MP4.

### Effects

| Effect | What it does |
|---|---|
| **Real book highlight** | The camera looks straight down on an old book, dives to one word, highlights it, then cuts fast through 35 to 40 real books with the word locked in place |
| Book highlight (drawn) | The same idea with clean drawn pages, for a quick draft |
| Kinetic glitch, Word swap | Animated text |
| Flash burst, Tile drop | Fast photo cuts and transitions |
| Chat typing, Dock slide | App demos |

### Real book highlight

```
word → scanned pages with the word's exact position (Internet Archive, books from before 1929)
     → 3D book filmed in Blender → fast cuts in EffectCraft → MP4 (wide or vertical)
```

In Claude Code: *"make a real book highlight for the word MARKETING, vertical"*. Modern words that old books don't contain are printed on aged paper instead. Finding pages takes a few minutes and each render about 8 to 10.

**Start from a finished project.** Four examples (AURA and MARKETING, wide and vertical) can be changed in seconds: pace, number of books, length, title. Their pictures download on first use.

```bash
python3 ~/.claude/skills/video-editor/scripts/project_example.py list
python3 ~/.claude/skills/video-editor/scripts/project_example.py get real-book-highlight-marketing-vertical "New Video" --interval 0.2 --books 15 --text "Stop scrolling" --video
```

Good to know: the cuts are fast, so consider a flashing-images warning. The pages are old enough to be out of copyright in the USA, but rules differ elsewhere; each video gets a `books used.json` with titles, authors and links.

### Requirements

| Requirement | Used for |
|---|---|
| macOS | Text recognition and scripting |
| EffectCraft | Every effect |
| Blender | Real book highlight and 3D scenes |
| Python 3 with Pillow (`pip install pillow`), `curl`, Swift (Xcode command line tools) | Real book highlight |
| VectorCraft and a `vectorcraft` skill (not in this repo) | Book highlight (drawn) and custom artwork only |
| `ELEVENLABS_API_KEY` in `.env` | Sound and voice only |

### Installation

```bash
git clone https://github.com/Kartik150704/claude-skills.git
cp -R claude-skills/video-editor ~/.claude/skills/
```
