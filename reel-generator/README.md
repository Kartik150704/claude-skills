# reel-generator: a Claude Code skill

Makes finished vertical (9:16) Instagram Reels / TikToks / Shorts with ffmpeg + Pillow: rapid-fire hooks, beat-synced cuts and transitions, ElevenLabs sound effects, kinetic typography and launch-ad effects.

## Install
Copy this folder to `~/.claude/skills/reel-generator`. Requirements: macOS (Apple Vision is used for subject mattes and OCR), `ffmpeg`, Python 3 with Pillow, Xcode command-line tools (`swiftc`) and optionally `ELEVENLABS_API_KEY` in your environment or a `.env` file.

## What's inside
- `SKILL.md`: instructions Claude follows
- `scripts/render_reel.py`: renderer (reel.json → mp4)
- `scripts/kinetic.py`: sentence styles (build, quick_words, image_text, lockup, punch, captions, stack, cinematic, assemble, keyboard …)
- `scripts/ad_fx.py`: launch-ad effects (keynote, montage, badge, logo_morph, aura, pile)
- `scripts/text_fx.py`: per-word text effects (typewriter, scramble, glitch …)
- `scripts/subject.py` + `scripts/tools/*.swift`: Apple Vision subject matte (text behind the subject) and OCR
- `scripts/effects.py` + `effects/*.json`: the **effects library**, saved presets you can drop into any reel
- `references/*.md`: full option docs
- `assets/macbook/`: photo plates for the keyboard reveal

## Effects library
```bash
python3 scripts/effects.py list
python3 scripts/effects.py add keyboard_reveal my-reel/reel.json --set WORD=CREATE --sounds
python3 scripts/render_reel.py my-reel/reel.json
```
See `effects/README.md` for all presets.
