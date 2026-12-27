# Launch-ad effects (`scripts/ad_fx.py`)

Rebuilt from the user's reference `Trending/references/good-ad.mp4`, a 104 s launch ad for "Sol", an AI email assistant. Each effect goes in a scene's `texts` list as `{"effect": "<name>", ...}`. They take the same `start`, `lead`, `on_beats`, `out` and `sfx` fields as the sentence styles. Missing assets are generated (a Mail-style app icon, an envelope, a placeholder logo, a mock email card), so every effect renders without inputs. Always prefer the user's real images, logo and screenshots, and say when placeholders were used.

## The ad's structure (use it as the template for product reels)
premise card → **evolution montage** → pivot (**badge** ticking up, "and this?") → history-as-wins lines (+ **pile**) → the turn ("Not one… made getting started any easier.") → the problem → "Until **now**." (**logo_morph**) → product demo with the **aura** → contrast lines ("All of it ready. / None of it sent.") → callback ending → end card with URL.
For a 9:16 reel, compress it to 25–40 s: premise 3 s, montage 4–8 s, pivot 3 s, turn 3 s, reveal 4 s, demo 6–8 s, CTA 3 s.

## keynote: minimal title card
Small white SF Pro Semibold on black, words fading in, the line re-centring. `*word*` = Bold; `**word**` = Bold and 1.45× bigger ("Until **now.**"). `/` = line break.
`{"effect": "keynote", "text": "Everything we make *evolves.*", "start": 0.2}`. Options: `size` (66), `wps` (2.6), `color`, `position`, `out` (fade).

## montage: one word held while photos cut on the beat
`{"effect": "montage", "beats_per_cut": 1, "groups": [{"word": "Light", "images": ["torch.jpg", "candle.jpg", "bulb.jpg", "led.jpg"]}, {"word": "Maps", "images": [...]}], "sfx": {"file": "audio/shutter.mp3", "on": "cuts"}}`
- Order each group's images oldest to newest. That's the whole trick.
- Cut timing: `beats_per_cut` (0.5–1 with a song) or `cut` in seconds (0.25–0.5). The last image of a group holds 1.6× (`hold_last`).
- A group with `"label": true` shows a small yellow bottom label instead of the big word (the ad's "Music." variation).
- Options: `size` (W×0.2, auto-fit), `font`, `color`, `shadow` (0.55), `word_position` (0.5), `push_cut` (0.04 zoom-settle per cut), `label_size`, `label_color`, `label_position`.
- `grade`: `"dark"` (moody trend-reel look: low brightness, crushed blacks, punchy contrast, muted colour, vignette) or `"dark_soft"`, also per group; `grade_strength`.
- sfx `on`: `cuts`, `groups`.

## badge: notification counter
`{"effect": "badge", "counts": [6, 7, 15, 99], "on_beats": true, "sfx": {"file": "audio/ding.mp3", "on": "counts"}}`
The icon pops in, and on each count the red badge pops (it shows 99+ above 99) and the icon bounces. Options: `icon` (your app icon PNG; defaults to a Mail icon), `icon_size` (0.34 of the width), `position` (0.45), `step` (0.45 s between counts) or `on_beats` + `beats_per_count`, `first_after` (0.35). Pair it with a `keynote` line underneath ("and this?").

## logo_morph: a letter becomes the logo
`{"effect": "logo_morph", "text": "Until **now.**", "logo": "images/logo.png", "wordmark": "Sol", "sfx": [{"file": "audio/shimmer.mp3", "on": "morph"}]}`
The line fades in. After `hold` (0.6 s), the `morph_char` (default "o", searched in the emphasised word first) grows and travels to the centre while the rest fades, then crossfades into the logo with a spin (`spin` 90°) and a soft glow. The optional `wordmark` rises in underneath. Options: `logo_size` (0.42), `logo_position` (0.46), `morph_dur` (0.9). sfx `on`: `words`, `morph`, `logo`, `wordmark`.

## aura: the "AI is working" light ring
`{"effect": "aura", "image": "images/screenshot.png", "text": "All of it ready."}`, or `"card": true` for a mock card, or text only (`"text": "None of it sent."`).
A soft pastel ring (pink / violet / cyan / mint / peach) slowly rotates and breathes around the content. Colour and coverage are blurred separately, so there are no grey fringes. It draws its own `bg` (default white; `"bg": "none"` keeps the scene behind). Options: `colors`, `radius` (0.36), `intensity` (0.95), `spin` (0.35), `position`, `card_width` (0.62), `card_title`, `card_status`, `card_after` (0.35 s). sfx `on`: `start`, `card`.

## pile: things falling and stacking
`{"effect": "pile", "count": 34, "drop_dur": 2.4, "sfx_every": 2, "sfx": {"file": "audio/paper.mp3", "on": "lands"}}`
Icons (envelopes by default, or `icon`: any PNG) fall in staggered, land on the lowest part of the heap (so it grows evenly) with a little bounce. Put it over a gradient `color` scene, with a `keynote` line above it. Options: `icon_size` (0.2), `count` (38), `fall` (0.5 s), `floor` (1.0). sfx `on`: `lands` (thinned out with `sfx_every`), `start`.

## Sounds that fit
Shutter click per montage cut, notification ding per badge count, a soft paper thud per landing, a shimmer or whoosh on the logo morph, a whoosh on the aura. Generate them with `elevenlabs_audio.py sfx ... --trim`.

## sticker: logo / image pop-in
`{"effect": "sticker", "logo": "logo.png", "size": 0.2, "position": 0.3, "glow_color": "#B57BFF", "tint": "#C9A2FF"}`: the image pops in with a soft glow and floats gently. Use `tint` to recolour a dark logo so it reads on dark backgrounds.

Scene option `"snap": false` keeps a scene's exact `duration` (no beat snapping). Use it after a late song entry, with durations set to a whole number of song beats (e.g. 6 × 0.4644 s).
