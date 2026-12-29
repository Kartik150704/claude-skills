# Kinetic glitch

## What it looks like

1. The first word punches in at 145% and shrinks to 100% in 0.3s.
2. Remaining words pop on one at a time while the whole line slides left, so the visible words stay roughly centred.
3. The line drifts slowly left, then accelerates away. Words vanish from the front of the line.
4. On the same frame the line cuts out, the next line's first word appears right of centre and slides left, slowing to a stop. For about 0.4s it glitches: red and cyan copies jump around it, horizontal slices shift, and the white text flickers.
5. When the line's last word lands, a second, shorter glitch hits. The final line rests centred.

Short lines of 1 to 6 words read best. Lines too wide for the frame are shrunk to fit. In vertical video, split long sentences into more lines of 2 to 3 words so the text stays large.

## Run it

Write a config file, then run the script:

```bash
osascript -l JavaScript scripts/kinetic_glitch.js /full/path/config.json
```

With Node, use `node scripts/kinetic_glitch.js /full/path/config.json`.

```json
{
  "lines": ["Everything we make evolves.", "It’s not a choice."],
  "out": "/full/path/My Title.ecproj",
  "video": "/full/path/My Title.mp4"
}
```

Use full paths. The script measures the text, does a trial build, checks every frame for rightward movement, and only then saves. It prints a JSON summary with the comp name, duration, font used, and `checkTimes`: useful moments to look at.

| Option | Default | Meaning |
|---|---|---|
| `lines` | required | Two or more lines, shown in order. One line works but has no glitch |
| `out` | | New project to create. Give this or `project` |
| `project` | | Existing project to add the comp to; it is saved in place |
| `video` | none | MP4 to render |
| `overwrite` | `false` | Allow replacing existing `out` or `video` files |
| `name` | `Kinetic Glitch` | Comp name; must be new within an existing project |
| `width`, `height`, `fps` | 1920, 1080, 30 | |
| `font`, `style` | General Sans Medium, else Inter SemiBold | Inter ships with EffectCraft |
| `size`, `tracking` | 80 per 1080 px of height, -40 | |
| `color`, `background` | `#ffffff`, `#000000` | |
| `glitchColors` | `["#ff1744", "#00e5ff"]` | |
| `glitch` | 1 | Strength: 0 is off, 0.5 subtle, 2 heavy |
| `speed` | 1 | 1.25 is faster, 0.8 slower |
| `hold`, `endHold` | 0.6, 1 | Seconds each line rests, and the last line rests |
| `cli` | found automatically | Path to `effectcraft-cli` |
| `stepsOnly` | `false` | Print the build commands without building, for use through the MCP `batch` tool |

## Putting it over footage

Use the `project` option to add the comp to the user's project, then nest it over their footage with `layer.addItem`. A nested comp has no background, so only the text shows. Keep it nested: the glitch uses an adjustment layer that would otherwise distort the footage.

## Tweaking by hand

| Change | Where |
|---|---|
| Colour split | Position keys on `Line N Glitch Red` / `Line N Glitch Cyan` |
| Slicing | Wave Height keys on `Line N Glitch Slices` |
| When words appear | "Words On" range selector Start on `Line N`, and the same on its two glitch copies |
| When words leave | "Words Off" range selector End on `Line N` |
| Slide | Position keys on `Line N`; keep the spatial path linear |

For most changes, editing the config and running again is quicker and keeps the layers in step.
