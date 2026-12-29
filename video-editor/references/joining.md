# Joining videos

Combine finished projects into one. Each clip stays a live composition inside the new project, so the user can still open it and edit. The original projects are not changed.

```bash
osascript -l JavaScript scripts/join_videos.js /full/path/config.json
```

```json
{
  "out": "/full/path/Final Video.ecproj",
  "video": "/full/path/Final Video.mp4",
  "clips": [
    { "project": "/full/path/Intro.ecproj", "comp": "Kinetic Glitch" },
    { "project": "/full/path/Dock.ecproj", "comp": "Dock Slide", "to": 4, "join": "fade", "zoomPoint": [960, 780] },
    { "project": "/full/path/Chat.ecproj", "comp": "Chat Typing", "join": "push" }
  ]
}
```

| Option | Default | Meaning |
|---|---|---|
| `clips[].project`, `comp` | required | Saved project and the composition in it |
| `clips[].from`, `to` | whole clip | Part to use, in seconds |
| `clips[].join` | `cut` | How this clip arrives: `cut`, `fade` (8 frames), `push` (the camera dives into the clip before) or `card` (this clip pops out of the one before as a small window, then fills the screen; good for a result appearing in a chat). The clip before a `card` must have 1.4s left after its `to` |
| `clips[].zoomPoint` | centre | Point of this clip that a following `push` dives into, or a `card` pops out of, in its own pixels |
| `clips[].name` | comp name | Needed when two clips share a comp name |
| `name`, `width`, `height`, `fps` | `Final Video`, 1920, 1080, 30 | |
| `fadeOut` | 0.4 | Fade to black at the end, in seconds |

The summary gives each clip's `offset`: add it to a time inside the clip to get the time in the final video.

## Order of work

1. Join the **silent** versions. Clips that carry their own mix bring separate backgrounds that start and stop at every join.
2. Mix the whole video once with `add_sound.js`, using the offsets. Run one background under everything, and start each copy of a 12-second loop about half a second before the last one ends, with opposite fades.
3. Lay a whoosh over each `push`, with its peak on the join.
4. Trim dead time. Cut a clip soon after its last action, and let a fade cover the black after a flash.
5. Check frames on both sides of every join.

Render sound alone to check a mix quickly: `effectcraft-cli render --project P --comp C --format wav --audio on --out mix.wav`, then `measure_audio.js`.
