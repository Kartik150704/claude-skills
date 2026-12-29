# Word swap

## What it looks like

1. Full-screen photos change on a steady beat, 0.4s each, with hard cuts: no fades, no slides.
2. One big white word sits in the centre and does not move at all while the photos change behind it.
3. After a few photos the word changes too, on exactly the same frame as a photo.

The stillness of the word is the effect. Animating it, or fading the photos, weakens the rhythm.

## Choosing words and photos

- One short word per idea, with two to four photos that each show it differently: "Light" over a campfire, a candle, a bulb, a street lamp.
- Photos should fill the frame. For a subject on a plain background, raise `scale` until the background is gone.
- Neighbouring photos should differ clearly in colour or subject, or the cut won't register.
- Look at every photo for date stamps, logos and text. Screenshots of a finished video already have words and player buttons baked in, so ask for the original photos.
- Ask before downloading any photo, and check its licence. `flash-burst.md` lists a set of NASA planet photos.

## Run it

```bash
osascript -l JavaScript scripts/word_swap.js /full/path/config.json
```

With Node, use `node scripts/word_swap.js /full/path/config.json`.

```json
{
  "out": "/full/path/Words.ecproj",
  "video": "/full/path/Words.mp4",
  "interval": 0.4,
  "words": [
    { "text": "Light", "images": ["/full/path/candle.jpg", "/full/path/bulb.jpg"] },
    { "text": "Maps", "images": ["/full/path/plan.jpg", { "file": "/full/path/globe.jpg", "scale": 1.3 }] }
  ]
}
```

To change the word with every photo, give each word one image. To add this to the end of an existing video, replace `out` with `project` and `appendTo` (the comp to extend).

| Option | Default | Meaning |
|---|---|---|
| `words` | required | In order; each has `text` and `images` (full paths, or objects with `file`, `scale` and `focus`) |
| `out` or `project` | | New project to create, or existing project to change in place |
| `appendTo` | none | Comp in `project` to extend; its size and frame rate are used |
| `video`, `overwrite` | none, `false` | MP4 to render; allow replacing existing files |
| `interval` | 0.4 | Seconds per photo. Cuts land on whole frames and never drift off the beat |
| `name` | `Word Swap` | Comp name; must be new in the project |
| `width`, `height`, `fps` | 1920, 1080, 30 | Ignored with `appendTo` |
| `font`, `style` | General Sans Semibold, else Inter SemiBold | Must be installed |
| `size` | 31.5% of the height | Same for every word; reduced if the widest word would not fit |
| `tracking`, `color` | -30, `#ffffff` | |
| `darken` | 0.22 | Shades the photos so the word stands out; 0 is off, 0.4 suits very bright photos |
| `zoom` | 1 | Slow push-in on each photo, such as 1.05; 1 keeps them still |
| `background` | `#000000` | |
| `cli` | found automatically | Path to `effectcraft-cli` |

In an image object, `scale` enlarges (1.3 is 30% bigger) and `focus` picks the part to keep in view, as fractions across and down: `[0.5, 0.2]` favours the upper part. Photos taller or wider than the frame are cropped around it. Use it when the subject would be cut off or hidden by the word.

The summary lists `checkTimes` (the first moment of each photo) and `enlargedImages`, which may look soft.

## Tweaking by hand

| Change | Where |
|---|---|
| A word | `Word N` text layer |
| Word contrast | Opacity of `Darken` |
| A photo | Replace the source of `Photo NN` |
| Pace | Change `interval` and run again |
