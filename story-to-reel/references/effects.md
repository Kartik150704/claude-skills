# Effects, tones and craft (borrowed from /brag, adapted for Reels)

## Tones

Pick one; freeform direction ("like a Netflix trailer", "calm journal vibes") refines it.

| Tone | Feel | Pacing / transitions | Type |
|---|---|---|---|
| `default` | punchy, clean, postable | cut every beat, soft pushes, 1 flash max | bold sans, 1 accent colour |
| `polished` | serious, elegant | longer holds, dips and slow pushes, no shake | lighter weight, more space |
| `chaotic` | FAST, LOUD | some beats under 1s, zoom-throughs, shake + flash on impacts, glitch accents | heavy caps, huge |
| `deadpan` | calm, dry | static frames, hard cuts, big empty space | small, centred |
| `cinematic` | trailer-scale | letterbox bars in, slow dolly/parallax, dramatic dips to black, one big 3D moment | wide-tracked caps |
| `motivational` | energy that builds | starts slower, cuts tighten toward the payoff, beat-locked reveals, grain + warm grade | condensed bold caps |

## Effects catalogue

Choose **3–5 for the whole reel** and repeat them. Consistency reads as design; variety reads as a template.

**Camera / image**
- **Ken Burns** – slow push/pan on every photo. Alternate directions shot to shot. `kenBurns`.
- **Punch-in** – fast 0→12% zoom in the first 0.3s then a slow drift; hits on a spoken keyword. `kenBurns(...,"punch")`.
- **2.5D parallax** – subject pops off the background. One or two hero photos only. `parallax`.
- **Speed ramp feel** – fast move in, near-freeze hold, fast move out (`outExpo` then `inExpo`).
- **Shake on impact** – 0.25s decaying offset on the stage. `shake`.
- **Colour grade** – one CSS filter on all photos for cohesion, e.g. `contrast(1.08) saturate(.9) sepia(.08)`; warm for motivational, teal for cinematic.

**Type**
- **Word rise** – words slide up from a mask, staggered 50–70ms. Default headline move.
- **Pop** – scale from 0.4 with `outBack`; for short punchy cards ("1 CHAIN").
- **Blur-in** – blur 14px → 0 with slight scale; for calm/cinematic.
- **Typewriter** – words appear one by one; for lists or "typing" moments.
- **Keyword highlight** – accent colour sweep behind one word (a `::before` bar scaling X 0→1).
- **Count-up** – numbers roll to their value. Only real numbers from the story.
- **Strike-through** – a line draws across a wrong option ("FIX EVERYTHING" crossed out) before the right one lands.

**Graphic**
- **Chain / progress HUD** – a persistent row of steps that lights up as each one is said. Great for cause→effect stories.
- **Shape wipes** – a solid accent bar sweeps across and reveals the next scene.
- **Grain + vignette** – always-on texture so AI images and flat graphics feel like one film (template includes both).
- **Letterbox bars** – for cinematic moments.
- **Light leak** – a warm radial gradient drifting across on transitions (`mix-blend-mode: screen`, 0.3 opacity).
- **Glitch** – 2–3 frames of RGB split (duplicate layer offset with `mix-blend-mode`), chaotic tone only.

**Sync**
- **Beat-locked reveal** – 1–3 major moments land within ±0.15s of strong music cues.
- **Beat grid** – sequential items (chain links, list rows) snap to consecutive beats, but text the viewer reads never faster than every other beat at fast tempos.
- **Word-locked reveal** – the card/visual for a word appears exactly at `wordTime(i, word)`.
- **Audio-reactive glow** – accent glow or background warmth breathes with `energy(t)`. Subtle; never an equaliser graphic, never strobing.

## Craft laws (non-negotiable)

- **Hook first.** Frame 1 has the hook card and motion. The first 2 seconds decide everything.
- **Readable.** Fast in, then hold: ~0.3s per word fully settled, short labels ≥0.8s.
- **Frame changes every beat**, and any static hold over ~2.5s gets a move.
- **Show, don't decorate.** Every visual is the thing being said, not abstract filler (no random particles, no stock "tech lines").
- **No muddy crossfades** between busy frames: stagger, dip or cut.
- **Every frozen frame postable.** Check stills mid-transition, not just mid-scene.
- **Grounded claims.** Numbers, results and quotes come from the story. Motion, framing and jokes are free.
- **Honest visuals.** Where the story says real footage is required (a body change, a real result), don't fake it with AI; use a placeholder and tell the user.

## The loop

Reels replay. Make the last frame match the first (same pose, same framing, same card position) and end the audio on the beat, so the replay feels continuous. The story usually echoes a hook word in the CTA; land the CTA card where the hook card was.
