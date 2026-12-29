# Book highlight (drawn)

For real scanned books, which is what people usually want, use `real-book-highlight.md`.

## What it looks like

1. A close-up of a printed page. A highlighter is drawn across one word in the centre.
2. The page changes again and again, a few frames each: a novel, a chapter opening, a dictionary, a newspaper, an old yellowed book. The word stays in the same place at the same width, always highlighted.
3. The cuts speed up slightly, then the last page holds. One slow push-in runs through the whole shot, and the light never changes, so it feels like one camera and many books.

The locked word is the effect. Everything around it should differ as much as possible: typeface, paper, tilt, where the margin falls.

## Writing the passages

- Write one passage per page, 30 to 60 words, containing the word as its own word (any capitals). 10 to 14 pages is a good length.
- Give each a different voice: a novel, a medical note, a lab diary, a review, advice. The viewer catches two or three words around the highlight, so keep the words next to it interesting.
- Write original text. Do not copy from a real book, and do not credit invented text to a real author or title.
- If the word appears more than once in a passage, the middle one is highlighted. On `chapter` and `poster` pages the word is the title, so the passage does not need it.
- For `dictionary`, start `text` with the word in bold, and give `before` and `after` real neighbours in alphabetical order, one entry per line (`\n`). `*bold*` and `_italic_` mark single words.

## Run it

macOS only, with VectorCraft, EffectCraft and the `vectorcraft` skill installed. Takes about 20 seconds for 12 pages.

```bash
osascript -l JavaScript scripts/book_highlight.js /full/path/config.json
```

```json
{
  "word": "aura",
  "out": "/full/path/Book Highlight.ecproj",
  "video": "/full/path/Book Highlight.mp4",
  "pages": [
    "Nobody could say when it began. There was an aura about her, something quiet and certain.",
    { "look": "chapter", "label": "CHAPTER SEVEN", "text": "Before a word is spoken, a room has already decided something about you." },
    { "look": "dictionary", "before": "*august* _adj._ inspiring respect.\n*aunt* _noun_ the sister of a parent.",
      "text": "*aura* _noun_ 1 the quality that seems to surround a person.", "after": "*aural* _adj._ relating to hearing." }
  ]
}
```

`examples/book_highlight_aura.json` is the full 12-page version.

| Option | Default | Meaning |
|---|---|---|
| `word`, `pages`, `out` | required | One word; two or more passages; the project to create |
| `video`, `overwrite` | none, `false` | MP4 to render; allow replacing existing files |
| `assets` | `<out> pages` | Folder for the page and marker art (`.vectorcraft`, `.svg`, `.png`). The project links to it, so keep it |
| `reuse` | `false` | Keep the pages already drawn and only redo the timing. For changes to `first`, `interval`, `last`, `zoom`, `light`, `swipe`; not for text, look or size |
| `width`, `height`, `fps` | 1920, 1080, 30 | 1080 x 1920 for a vertical reel |
| `first`, `interval`, `last` | 0.9, 0.13, 1.1 | Seconds for the first page, each quick page (on average) and the last page |
| `swipe` | `true` | Draw the first highlight on; `false` starts with it there |
| `zoom` | 1.12 | Push-in over the whole shot |
| `wordWidth` | from the word's length | Width of the word in pixels. Bigger means fewer lines of page around it |
| `marker`, `markerEdge`, `markerOpacity` | `#ffe21f`, `#f0b400`, 0.95 | Highlighter; green is `#7dff8a` with `#35c94a` |
| `focus`, `grain`, `light`, `tilt` | 1, 28, 1, 1 | Blur away from the word, paper grain (0-100), corner shading, amount of page tilt. 0 turns each off |
| `name`, `cli`, `drawScript`, `pageScript` | found automatically | Comp name; paths to the tools |

Each page is a passage, or an object with `text`, `look`, `heading` (title instead of the word), `label`, `before`, `after`, `font`, `tilt` (degrees).

Looks, used in this order unless a page names one: `novel`, `modern` (fold on the left), `antique`, `chapter`, `textbook` (fold on the right), `typewriter`, `dictionary`, `essay`, `newspaper`, `poster`, `journal`, `classic`. Fonts come with macOS. Add a look in `STYLES` in `book_highlight.js`.

## Check

- Make a contact sheet from the printed `checkTimes`. The word should sit in the same place in every cell.
- `warnings` names any font style that was replaced.
- To put it in a longer video, use `join_videos.js`. Make wide and vertical versions one after the other, or in separate folders: EffectCraft allows one export per folder at a time.
- It is silent. A soft page flick or tap on each of `cutTimes` and a marker squeak at `swipe` suit it (`sound-and-voice.md`).
- The pages are of similar brightness on purpose, because the cuts are fast. Avoid adding a black page: that would flash (see the warning in `flash-burst.md`).

## Tweaking by hand

| Change | Where |
|---|---|
| Words on a page | Open `page-NN.vectorcraft`, edit, and export over the PNG at the same scale (1.4) |
| Highlight strength or colour | Opacity of `Highlight NN`; `marker-NN.vectorcraft` |
| Speed of the first swipe | Position keys on `Swipe` |
| Push-in | Scale keys on `Camera` |
| Corner shading | Opacity of `Light` |
