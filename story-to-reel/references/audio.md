# Audio: music, SFX, mix

## Music

Bundled with the brag plugin (if installed) at
`~/.claude/plugins/marketplaces/brag/skills/brag/assets/music/` — "Happy Beats / Business Moves" by Sascha Ende, **CC BY 4.0: the caption must credit "Music: Sascha Ende, ende.app (CC BY 4.0)"** (`mix.py` writes `out/credits.txt`).

| Track | Feel | Tempo note |
|---|---|---|
| `...vol-1-...mp3` | most energetic | default, app-store |
| `...vol-9-...mp3` | mid-energy, laid-back | default |
| `...vol-10-...mp3` | punchy compact loop | chaotic |
| `...vol-11-...mp3` | warm, business-y | polished |
| `...vol-12-...mp3` | steady, clean, ~110 BPM | polished, cinematic, motivational |

Cue presets (beats + strong cues) live in `.../music/cues/<track>.music-cues.json` (`beats[]`, `strongCues[]` with `time`). Use them to beat-lock 1–3 major moments and to snap sequential reveals. For any other track: `uv run --project <brag>/scripts <brag>/scripts/analyze_music_cues.py <track>` produces the same JSON, or skip beat sync.

The user's own music or a trending sound: Instagram's licensed audio can only be added in the app. If the user wants a trending sound, render with `--music none` (voice only) and tell them to add the sound in Instagram at low volume.

Set the choice in `timeline.json`:
```json
"music": {"file": "happy-beats-business-moves-vol-12-by-ende-dot-app.mp3", "volume": 0.25, "offset": 0}
```
`offset` starts partway into the track (pick a point where the energy matches the hook; a strong cue at ~0.0–0.3s is ideal).

## SFX

Kenney sounds in `.../brag/assets/sfx/{impact,interface,ui,casino,keyboard}/`, with `sfx-analysis.md` rating each file's harshness. Safest general picks: `impact/impactSoft_medium_00{0-4}.ogg` (cuts, reveals), `interface/bong_001.ogg` (accent), `ui/click2.ogg` / `interface/click_00{2,3,5}.ogg` (taps, ticks), `casino/card-slide-*.ogg` (cards/swipes), `interface/glitch_002.ogg` (chaotic only).

```json
"sfx": [
  {"file": "impact/impactSoft_medium_001.ogg", "at": 0.05, "volume": 0.5},
  {"file": "ui/click2.ogg", "at": 10.62, "volume": 0.35}
]
```
Relative paths resolve against the project folder first, then brag's `sfx/`.

Rules:
- Choose SFX **after** the animation exists; sound lands on the same frame as the motion.
- Sparse: impacts on major reveals, soft ticks on sequential items (accent the first/last, not every one), nothing under dense speech.
- Keep them under the music and voice (0.3–0.5). Repeated sounds use low-harshness files.
- Tone sets density: polished = 2–4 total, default = one per major beat, chaotic = dense.

## Mix (what mix.py does)

- Voice segments placed at their timeline starts.
- Music: trimmed to length, 0.4s fade-in, 1.2s fade-out, `sidechaincompress` keyed by the voice (threshold 0.03, ratio 8, attack 15ms, release 350ms), so it dips under speech and swells in the gaps.
- SFX delayed to their cue times.
- Master: `loudnorm I=-14 TP=-1.5 LRA=11` → AAC 192k, 48 kHz.

## Audio-reactive data (optional)

To let visuals breathe with the music, extract RMS per frame and write it to `composition/audio.js`:
```bash
ffmpeg -v error -i <music> -t <duration> -af "aresample=3000,asetnsamples=100,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-" -f null - \
 | python3 -c "import sys,re,json;v=[float(x) for x in re.findall(r'RMS_level=(-?[\d.]+|-inf)',sys.stdin.read().replace('-inf','-90'))];m=max(v);n=[round(max(0,(x+60)/(m+60)),3) for x in v];print('window.AUDIO='+json.dumps({'fps':30,'rms':n})+';')" > composition/audio.js
```
(3000 Hz / 100 samples = 30 values per second.) Load it with `<script src="audio.js">` before the runtime and read `Reel.energy(t)`. Use it on glow, warmth or scale ±2% of an existing element.
