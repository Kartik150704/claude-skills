# Chat typing

## What it looks like

1. Wide shot of an app window. The camera pushes in to the message box.
2. The message is typed with an uneven, human rhythm, and the camera glides along with the caret.
3. The camera eases back. A cursor comes in on a curve and clicks send.
4. The message rises into the chat as a bubble, a "Thinking…" line appears, and the camera pulls out.

The cursor must arc. A straight path looks robotic.

## The window pieces

`art` is a folder with nine transparent PNGs: `window-frame`, `chat-history`, `composer`, `placeholder`, `send-idle`, `send`, `stop`, `spark`, `cursor`. `assets/chat-window` has a ready neutral set that looks like the Claude app, with made-up names.

For the user's own window, copy `examples/chat_window.js` from the `vectorcraft` skill, change its text to match their screenshot, and draw it with that skill's `draw.js`. Keep the layout: the camera, caret, bubble and cursor positions belong to it. A different app needs a new layout, so adjust the positions in `chat_typing.js` too.

Names, chat titles and file names in a screenshot are readable in the wide shot. Tell the user which private details will show, or swap them.

## Run it

```bash
osascript -l JavaScript scripts/chat_typing.js /full/path/config.json
```

```json
{
  "message": "Plan a launch video for our new app",
  "art": "/full/path/video-editor/assets/chat-window",
  "out": "/full/path/Chat Typing.ecproj",
  "video": "/full/path/Chat Typing.mp4"
}
```

| Option | Default | Meaning |
|---|---|---|
| `message` | required | One line, up to 78 characters |
| `art`, `out` | required | Folder of window pieces; new project to create |
| `video`, `overwrite` | none, `false` | MP4 to render; allow replacing existing files |
| `name` | `Chat Typing` | Comp name |
| `reply` | `Thinking…` | Line shown after sending |
| `typeFrom`, `typeTo` | 1.4, by length | When typing starts (1.2 or later) and ends |
| `font` | Inter | Must be installed |
| `cli` | found automatically | Path to `effectcraft-cli` |

The summary prints `typing`, `click` and `sent`, which the sound needs, and `checkTimes`.

## Sound

`typing_track.js` makes one file with a key press for every letter, on the frame it appears:

```json
{
  "message": "Plan a launch video for our new app",
  "typing": [1.4, 3.78],
  "keys": [{ "file": "/full/path/sounds/key-1.mp3", "from": 0.085, "to": 0.18 }, { "file": "/full/path/sounds/key-2.mp3", "from": 0.2, "to": 0.33 }],
  "space": { "file": "/full/path/sounds/key-3.mp3", "from": 0.195, "to": 0.33 },
  "out": "/full/path/sounds/typing.wav"
}
```

Use the same message and the `typing` times from the summary. Find each key press with `measure_audio.js FILE 0.03` and set `from` just before it, or every press will sound late. Two or more different presses stop it sounding like a machine.

Then mix with `add_sound.js` (see `sound-and-voice.md`):

| Sound | At | Level |
|---|---|---|
| Typing track | 0 | -7 |
| Mouse click | `click` | +3 |
| Message sent | `sent` | -4 |
| Camera whoosh | 0.7, then quieter on the way back and out | -13, then about -22 |
| Background | 0 | -17, and -19 while typing |

## Tweaking by hand

| Change | Where |
|---|---|
| The message | Text of `MESSAGE - edit this text`; typing, camera and bubble follow. Remake the typing track |
| Typing speed | The two `Typing %` keys on `CONTROLS` |
| Cursor path | Drag the curve handles of `Cursor` position |
| Camera | Position and scale keys on `Camera` |

## Pitfalls

- Turn motion blur off for the typed text and caret, or each jump leaves a double.
- Expressions have no `substr()`; use `slice()`.
- Measuring text at many times per frame makes rendering very slow. Average the slider instead, as the script does.
