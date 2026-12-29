# Sound and voiceover

Add a background track, effects and a voice to a finished video, using ElevenLabs. Finish the picture first: every sound is placed against its timing.

## Before you start

- **Key.** The user keeps `ELEVENLABS_API_KEY` in a `.env` file in the project folder. Check that the name is there without printing its value, and never ask for the key in chat, show it, or write it into another file.
- **Cost.** Each sound and voice line uses the user's credits, so make only what you need. For commercial use, their plan must allow it.
- **You can't hear the result.** Measure it, transcribe the voice, and ask the user to judge the tone.

## 1. List the moments

Write down the second at which each thing happens. The effect scripts print `checkTimes`, and Flash burst prints `flashAt`. Add the comp's start time when an effect was appended.

| Moment | Sound | Prompt that worked |
|---|---|---|
| Whole video | Background, 12s, `loop` | Seamless loop, steady cinematic technology underscore, deep warm sub bass drone with a soft regular pulsing synth, constant even volume throughout, no melody, no vocals, no drums, no fade out |
| Each word appearing | Tap, 0.5s | Single soft clean digital tap, a short muted keyboard click with a subtle low thump, dry, close, no reverb |
| Glitch | Glitch, 1s | Short digital glitch burst, stuttering data corruption, electric static and bit crushed zaps, dry |
| Each photo cut | Hit, 0.5s | Single punchy cinematic drum hit with a camera shutter snap, tight, short, no reverb tail |
| Before the flash | Riser, 1.2s | Fast rising whoosh riser building quickly to a peak, cinematic, accelerating, ends abruptly at the loudest point |
| Flash of light | Impact, 3s | Huge cinematic impact, deep sub boom with a bright airy burst of light, long shimmering reverb tail fading to silence |
| Key press, make 3 | Key, 0.5s | One single key press on a modern low profile laptop keyboard, soft crisp click, very close, dry, no reverb |
| Cursor click | Click, 0.5s | One single clean computer mouse click, press and release, close, dry, crisp |
| Message sent | Send, 0.8s | Short friendly user interface message sent sound, soft airy upward swoosh ending in a light bubble pop, clean, modern |
| Notification | Chime, 1.2s | Short elegant app notification chime, two soft glassy bell notes, clean, modern, gentle |
| Camera push | Whoosh, 1.2s | Smooth cinematic camera whoosh, soft airy fast push in, deep low air, no impact, clean |
| Sliding past things | Whoosh, 1.6s | Fast sliding whoosh passing from left to right then slowing down gently to a stop, airy, soft ticking texture, cinematic |

## 2. Make the sounds and voice

Run from the folder that holds `.env`, or set `ENV_FILE` to its path. Save into a `sounds` folder beside the project, which links to the files.

```bash
bash scripts/elevenlabs.sh sfx sounds/photo-hit.mp3 0.5 "Single punchy cinematic drum hit with a camera shutter snap, tight, short"
bash scripts/elevenlabs.sh sfx sounds/background.mp3 12 "Seamless loop, steady cinematic underscore, constant even volume" loop
bash scripts/elevenlabs.sh voices
bash scripts/elevenlabs.sh voice sounds/voice-1.mp3 VOICE_ID "Everything we make evolves." 1.1
```

**Music.** A quiet drone under a long video sounds empty; people ask for real music. `bash scripts/elevenlabs.sh music sounds/music.mp3 29 "Upbeat modern tech product advert, instrumental, 120 BPM, ... leaves room for a voiceover, no vocals"` makes a track of 10 seconds or more. Ask for a steady tempo: at 120 BPM a bar lasts exactly 2 seconds, so you can cut whole bars and land the beat on a scene change. `add_sound.js` cannot start far into a file, so save the later part as its own WAV. Keep music around -5 to -7 dB, and 8 to 10 dB lower while a voice speaks.


- `voice` prints each word with its start and end, for placing it. The last number is the speed, 0.7 to 1.2.
- Record single words together so they sound like one performance, then slice: `Light. <break time="0.7s" /> Flight. <break time="0.7s" /> Explore.`
- Voices used so far: Brian `nPczCjzI2devNBz1zQrb` (deep, calm) and Jessica `r1KmysJdVYZjJCm4mL3b` (young, bright, for ads).
- A voice ID the account doesn't have yet is added to it on first use and may take a voice slot. Tell the user. Record the first line alone, because parallel requests clash while it is being added.

## 3. Mix

```bash
osascript -l JavaScript scripts/add_sound.js /full/path/config.json
```

```json
{
  "project": "/full/path/Video.ecproj",
  "comp": "Kinetic Glitch",
  "out": "/full/path/Video with Sound.ecproj",
  "video": "/full/path/Video with Sound.mp4",
  "duration": 11,
  "cues": [
    { "name": "Background", "file": "/full/path/sounds/background.mp3", "level": [[0, -34], [0.6, -27], [7.7, -21], [9, -10], [9.2, -24], [10.9, -60]] },
    { "name": "Photo", "file": "/full/path/sounds/photo-hit.mp3", "at": [4.5, 4.9, 5.3], "level": -11 },
    { "name": "Voice Flight", "file": "/full/path/sounds/voice-words.mp3", "at": 5.73, "from": 1.23, "to": 2.2, "level": 4 }
  ]
}
```

| Option | Meaning |
|---|---|
| `project`, `comp` | Finished project, and the comp to add sound to. The original is not changed |
| `out`, `video`, `overwrite` | New project, MP4 to render, and whether existing files may be replaced |
| `duration` | New length, to leave room for a sound's tail. Optional |
| `cues[].at` | Second it plays, or a list of seconds to repeat it |
| `cues[].from`, `to` | Slice of the sound file to use, in seconds. Optional |
| `cues[].level` | Volume in dB (0 is unchanged), or `[seconds from the cue's start, dB]` points to shape it |

Starting levels:

| Sound | Without voice | With voice |
|---|---|---|
| Background | -21, rising to -10 before the flash | -27 to -21, rising only after the last word |
| Word taps | -7 | -13 |
| Photo hits | -6 when the word changes, else -11 | -11, else -14 |
| Glitch | -10 | -14 to -17 |
| Flash impact | -3 | -3 |

- Short sounds often start late in their file. Measure where the hit is and use `from` or an earlier `at` to line it up. Levels for typing and dock sounds are in `chat-typing.md` and `dock-slide.md`.
- Place a voice word about 0.03s after its text appears, not before.
- Drop the background just before the impact, or the two add up and distort.
- End the riser exactly on the flash: find where its sound stops, and start it that much earlier.
- Add about a second of black after the flash so the impact can ring out.
- Raise quiet voice lines until their peaks match the others.

## 4. Check

```bash
osascript -l JavaScript scripts/measure_audio.js "/full/path/Video with Sound.mp4"
bash scripts/elevenlabs.sh transcribe "/full/path/Video with Sound.mp4"
```

- The peak should stay under 0.97, hits should jump at the cut times, and the flash should be the loudest moment.
- Compare `stereo` with `mono`. Wide impacts partly cancel in mono, which is what many phones play. Putting the photo hit under the impact at about -9 dB fixes it.
- The transcript should contain every word, close to when its text appears.
