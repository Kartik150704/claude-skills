# Tile drop

## What it looks like

1. An image fills the frame with a slow push-in, then cracks into a 3x3 grid as thin gaps open between the tiles.
2. The eight outer tiles fall away one by one, bottom row first, turning as they go. They accelerate like real objects, so higher tiles take longer to leave.
3. The middle tile is left alone for a beat, then drops. The next image is waiting in the gap it leaves, at the same size.
4. The view zooms into that small image until it fills the frame. With more images, the cycle repeats.

Each image takes about 2.6s, and the last one rests for a second.

## Choosing images

- Two or more. Three to five suits a short sequence.
- Pictures that fill the frame break up best. A small subject on a black background leaves the outer tiles empty, so save those for the last image, or enlarge them with `scale`.
- Give neighbours different colours, so the next image stands out in the gap.
- Look at every image first, and ask before downloading any. `flash-burst.md` lists a set of NASA planet photos. To fill the frame here, use Sun at `scale` 1.04, Jupiter's storms at 1.18 and Mars at 1.17.

## Run it

```bash
osascript -l JavaScript scripts/tile_drop.js /full/path/config.json
```

With Node, use `node scripts/tile_drop.js /full/path/config.json`.

```json
{
  "out": "/full/path/Tiles.ecproj",
  "video": "/full/path/Tiles.mp4",
  "images": [
    "/full/path/first.jpg",
    { "file": "/full/path/second.jpg", "scale": 1.1 },
    { "file": "/full/path/earth.jpg", "subject": 0.665 }
  ]
}
```

To add it to the end of an existing video, replace `out` with `project` and `appendTo` (the comp to extend).

Rendering with motion blur takes a while: roughly 20 seconds for a 9 second 1080p video.

| Option | Default | Meaning |
|---|---|---|
| `images` | required | Two or more, in order: a full path, or an object with `file` and any of `scale`, `subject`, `seconds` |
| `out` or `project` | | New project to create, or existing project to change in place |
| `appendTo` | none | Comp in `project` to extend; its size and frame rate are used |
| `video`, `overwrite` | none, `false` | MP4 to render; allow replacing existing files |
| `name` | `Tile Drop` | Comp name; must be new in the project |
| `width`, `height`, `fps` | 1920, 1080, 30 | Ignored with `appendTo` |
| `speed` | 1 | 1.5 is faster, 0.7 slower |
| `gap` | 0.06 | Space between tiles, as a share of tile size. At 0 faint lines can still show |
| `spin` | 12 | Degrees the tiles turn as they fall; 0 is a straight drop |
| `order` | `[7,9,8,4,6,1,3,2]` | Order the outer tiles fall. Tiles are numbered 1 to 9, left to right from the top. The middle (5) is always last |
| `endHold` | 1 | Seconds the last image rests |
| `push` | 1.05 | Slow push-in on each image; 1 is none |
| `subjectSize` | 0.8 | Size for images that use `subject` |
| `motionBlur` | `true` | Turn off for quicker test renders |
| `background` | `#000000` | Shows behind the falling tiles |
| `cli` | found automatically | Path to `effectcraft-cli` |

In an image object, `scale` enlarges (1.2 is 20% bigger), `subject` is the share of the image's width its subject takes up, and `seconds` is how long the image stays whole before it cracks, or rests if it is last.

## Tweaking by hand

| Change | Where |
|---|---|
| Swap a picture | Open the comp `Tile Drop Image N` and replace the source of `Picture`; all nine tiles update |
| How a tile falls | Position and Rotation keys on `Image N Tile T` |
| Gap | Scale keys on the tiles, and the first Scale key on the next `Image N`, which should match |
| Zoom into the next image | Scale keys on `Image N` |
