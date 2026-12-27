# Effects library

Saved, ready-to-use effects. Each JSON holds a scene template, the parameters to fill in, and the ElevenLabs prompts for its sounds.

```bash
python3 scripts/effects.py list
python3 scripts/effects.py show keyboard_reveal
python3 scripts/effects.py add keyboard_reveal path/to/reel.json --set WORD=CREATE --sounds   # appends the scene, generates missing sounds
```

| effect | what it is | reference |
|---|---|---|
| `keyboard_reveal` | Real top-down MacBook (photo plates from the keyboard.mp4 reference). Legends lit, then the keys go black, then legends switch off at random, then the word appears letter by letter on real QWERTY keys. No overlay text. | Trending/references/keyboard.mp4 (1-2 s) |
| `lockup_text` | Bold condensed caps snap in word by word: a left stack, or THE / *BIG RED WORD* / SIR locked to the big word's edges. | Trending/references/text-on-photo.mp4 |
| `text_behind_subject` | Any text tucked behind the photo's person / hands / phone (Apple Vision matte). Place it so the subject covers only part of the word. | Trending/references/text-on-photo.mp4 (BLOOD, HONORABLE) |
| `quick_words_photo` | Words snap in fast (5.5/s), the line re-centres; the photo dims and blurs behind as the text starts. | - |
| `image_in_letters` | Big Impact caps cut out of the photo over a darkened copy of it; optional zoom-through reveal into the full photo. | - |
| `word_by_word` | A sentence writes in one word at a time and re-centres smoothly as it grows; *emphasis* in the accent colour. | - |
| `keynote_card` | Minimal Apple-keynote card: small white SF Semibold on black, words fade in; **word** bigger + bold. | Trending/references/good-ad.mp4 |
| `evolution_montage` | One big word held while photos cut on the beat, oldest to newest. Add more groups to chain words. | Trending/references/good-ad.mp4 (5-18 s) |
| `badge_counter` | App icon whose red badge ticks up (6, 7, 15, 99) on the beat, with a caption under it. | Trending/references/good-ad.mp4 (19-36 s) |
| `logo_morph` | 'Until **now.**', then the 'o' grows, travels and becomes the logo; optional wordmark. | Trending/references/good-ad.mp4 (57-64 s) |
| `aura_glow` | Soft iridescent rotating light ring around a screenshot/card or a line of text (white background). | Trending/references/good-ad.mp4 (72-87 s) |
| `falling_pile` | Icons (envelopes by default) fall and stack into a heap under a keynote line. | Trending/references/good-ad.mp4 (37-39 s) |
| `year_reveal` | Big Impact characters (e.g. 2 0 2 6) land one per beat with a hit; the photo shows INSIDE the characters over a darkened, blurred copy of itself. | generations/2026-recap storyboard |
| `typewriter_over_flashes` | Photos flash every 0.15 s in the background, graded almost black, while a line types out in white highlight boxes in front (key click per letter). | generations/2026-recap ('relax, fun... but not anymore.') |
| `product_card` | Darkened product background (website screenshot / product shot) with slow zoom, the logo popping in with a brand-colour glow, and a centred lockup: tagline / *BIG NAME* in brand colour / URL, snapping in fast on the music. | generations/2026-recap (Clow, Swindler, Easecruit) |
| `browser_tour` | One macOS browser window, a tab per product; desktop sites scroll inside; switches vary (cursor click, typed URL + loading bar, ctrl-tab slide, swipe, zoom); name/tagline/URL under the window per product. | generations/2026-recap (6 products) |

## Recipes (whole reels)
`python3 scripts/effects.py recipes` · `python3 scripts/effects.py recipe year_recap path/reel.json --set LINE="..."`

| recipe | what it is |
|---|---|
| `year_recap` | 2026 founder recap: year digits with a photo inside → dark flashes + typewriter line → keyboard keyword (silent) → products as browser tabs with the song |
