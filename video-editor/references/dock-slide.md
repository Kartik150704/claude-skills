# Dock slide

## What it looks like

1. The camera rushes along a dock of app icons with motion blur, then glides to a stop on one of them. It runs 5 seconds.
2. That icon hops twice, like an app asking for attention.
3. Its red badge counts up with a small pop, and the camera keeps pushing in slowly.

## Use the real icons and a real wallpaper

Redrawn icons look fake beside ones people see every day. On a Mac, save the real ones with the `vectorcraft` skill:

```bash
osascript -l JavaScript app_icons.js /full/path/icons Finder Safari Mail "System Settings" badge:6 badge:7
```

Icons of installed apps already come with their own shadow and margin, which `iconBody` accounts for. The wallpaper must be PNG or JPEG: convert a HEIC with `sips -s format png in.heic --out out.png`. Ask before downloading a wallpaper. Apple's icons and wallpapers belong to Apple, so tell the user to check the usage rules before a paid ad.

## Run it

```bash
osascript -l JavaScript scripts/dock_slide.js /full/path/config.json
```

```json
{
  "icons": ["/full/path/icons/finder.png", "/full/path/icons/safari.png", "/full/path/icons/maps.png", "/full/path/icons/mail.png", "/full/path/icons/notes.png", "/full/path/icons/music.png"],
  "stopAt": "mail",
  "running": ["finder", "mail"],
  "badges": ["/full/path/icons/badge-6.png", "/full/path/icons/badge-7.png"],
  "wallpaper": "/full/path/wallpaper.png",
  "out": "/full/path/Dock Slide.ecproj",
  "video": "/full/path/Dock Slide.mp4"
}
```

| Option | Default | Meaning |
|---|---|---|
| `icons` | required | At least 5 square PNGs, left to right. 14 to 16 gives the best rush |
| `stopAt` | required | File name, without `.png`, of the icon to stop on. At least 3 icons before it and 2 after |
| `wallpaper` | required | Large PNG or JPEG. It is enlarged to cover the ride; the summary prints by how much, and well above 150% looks soft |
| `focus` | `[0.5, 0.7]` | Point of the wallpaper behind the stop, as fractions across and down |
| `badges` | none | Badge before and after |
| `cursor` | none | Square PNG of a cursor, such as `assets/chat-window/cursor.png`. It curves in and clicks the icon at 3.1s, and the hop follows the click. The summary prints `click` |
| `running` | none | Icons with a dot under them |
| `iconBody` | 0.795 | Share of the PNG's width that the icon itself fills. Use 1 for icons with no margin |
| `glass` | `#2a2533` | Dock tint |
| `out`, `video`, `overwrite`, `name`, `cli` | | As in the other effects |

## Sound

Times come from the summary.

| Sound | At | Level |
|---|---|---|
| Sliding whoosh, 1.6s, loudest about 0.55s in | 0.1, so its peak meets `fastest` | -12 |
| Mouse click | `click`, when there is a cursor | +4 |
| Two-note notification | `badge` | +4 (it is a quiet recording) |
| Soft tap | each of `lands` | -15 |

## Tweaking by hand

| Change | Where |
|---|---|
| Speed and stop | Anchor point keys on `Camera` |
| Hop | Position keys on the icon's layer |
| Badge | `Badge before` and `Badge after`; their cut is the moment it changes |
