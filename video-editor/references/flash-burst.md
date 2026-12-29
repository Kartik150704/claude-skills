# Flash burst

## What it looks like

1. Images hard-cut one after another, each on screen for about 0.07 to 0.1s (2 or 3 frames at 30 fps), with a small push-in. Thirteen images pass in about 1.1s.
2. When every image shows a similar subject, such as planets, the subject keeps the same size and place, so it seems to swap rather than cut. An occasional frame-filling close-up adds punch.
3. On the last image, light builds for two frames, bursts to full white, then shrinks to a warm glow and fades to black.

There is no flare between images. Saving the light for the end makes it land harder, and reduces flashing.

## Choosing images

- Use 8 to 15 images with clearly different colours or shapes. Neighbours that look alike read as one.
- Use real photos at least as wide as the frame, unless the user asks for illustrations.
- **Look at every image first.** Watch for date stamps, logos and cut-off edges; enlarge those images with `scale` until the flaw is off-screen.
- Before downloading anything, tell the user the source, file names and sizes, and wait for their yes. Check the licence too.
- Keep images in a folder beside the project. The project links to them and breaks if they move.

## Run it

```bash
osascript -l JavaScript scripts/flash_burst.js /full/path/config.json
```

With Node, use `node scripts/flash_burst.js /full/path/config.json`.

Add a burst to the end of an existing video:

```json
{
  "project": "/full/path/My Title.ecproj",
  "appendTo": "Kinetic Glitch",
  "video": "/full/path/My Title.mp4",
  "overwrite": true,
  "images": [
    { "file": "/full/path/sun.jpg", "scale": 1.05 },
    { "file": "/full/path/earth.jpg", "subject": 0.665 },
    "/full/path/any-photo.jpg"
  ]
}
```

For a standalone video, replace `project` and `appendTo` with `"out": "/full/path/New.ecproj"`.

| Option | Default | Meaning |
|---|---|---|
| `images` | required | Two or more, in order: a full path, or an object as below |
| `out` or `project` | | New project to create, or existing project to change in place |
| `appendTo` | none | Comp in `project` to extend; the burst starts where it ends and copies its size and frame rate |
| `video` | none | MP4 to render |
| `overwrite` | `false` | Allow replacing existing `out` or `video` files |
| `name` | `Flash Burst` | Comp name; must be new in the project |
| `width`, `height`, `fps` | 1920, 1080, 30 | Ignored with `appendTo` |
| `speed` | 1 | 1.5 is faster, 0.7 slower. No image is shorter than one frame |
| `subjectSize` | 0.8 | Matched subject size, as a share of the frame's shorter side |
| `zoom` | 1.06 | Push-in on each image; 1 is none |
| `flash` | `true` | Closing flash |
| `flashColor`, `glowColor` | `#ffffff`, `#fff1d6` | |
| `background` | `#000000` | Shows around images that don't fill the frame |
| `cli` | found automatically | Path to `effectcraft-cli` |

Each image object:

| Key | Meaning |
|---|---|
| `file` | Full path |
| `subject` | Share of the image's width the subject takes up (a planet across 2/3 of the picture is 0.67). Matches its size to the others; needs a centred subject and a plain background matching `background`. Leave out to fill the frame |
| `scale` | Extra enlargement: 1.2 is 20% bigger |
| `seconds` | Time on screen, instead of the default pace |

The summary lists `enlargedImages`, which may look soft, and `checkTimes` for a contact sheet.

## Flashing-images warning

Cuts this fast can trigger seizures in people with photosensitive epilepsy; common guidance is no more than three flashes a second. Tell the user, and suggest a warning if they plan to publish. A slower `speed` and images of similar brightness reduce the flicker.

## Planet set

Real photos from NASA's image library, tested with this effect. Download `https://images-assets.nasa.gov/image/ID/ID~large.jpg` (Uranus: `~orig.jpg`) after the user agrees; about 4 MB in total. NASA images are generally free to use if you don't imply endorsement.

| Image | ID | Settings |
|---|---|---|
| Sun | PIA26681 | `scale` 1.04 (hides a date stamp) |
| Mercury | PIA15162 | `subject` 0.905 |
| Venus | PIA00104 | `subject` 0.895 |
| Earth | as17-148-22727 | `subject` 0.665 |
| Moon | PIA00405 | `subject` 0.99 |
| Mars | PIA00407 | `subject` 1 |
| Jupiter | PIA22946 | `subject` 0.73 |
| Jupiter's storms | PIA21641 | `scale` 1.18 (hides cropped edges) |
| Io | PIA02308 | `subject` 0.99 |
| Saturn | PIA06193 | `subject` 0.81, `scale` 1.85 (wider because of its rings) |
| Uranus | PIA18182 | `subject` 0.805 |
| Neptune | PIA01492 | `subject` 0.855 |
| Pluto | PIA19952 | `subject` 0.85 |

## Tweaking by hand

| Change | Where |
|---|---|
| Flash brightness and length | Opacity keys on `Flash White` and `Flash Glow` |
| Image size | Scale keys on `Image NN` |
| Swap an image | Replace the source of `Image NN` |
| Pace | Quicker to change `speed` or `seconds` and run again |
