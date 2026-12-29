# Real book highlight

The realistic version, and the default when someone asks for a word highlighted across books. (`book-highlight.md` is the quick, drawn version: clean, but it looks like graphics.)

## What it looks like

1. An old book lies open on a table under a warm lamp. The camera, straight above, dives from the whole spread down to one word, and a highlighter is drawn across it.
2. The book changes again and again. Every page is a scan of a different real book, on a curved 3D page with a fold, lens blur and lamp light. The word stays in the same spot at the same width.
3. The cuts speed up slightly, and the last book holds.

About 7 seconds with 40 books, each on screen for about 2 frames. For a calmer run use 20 books and `interval` 0.15.

**Flashing.** Cuts this fast can trouble people with photosensitive epilepsy. Page brightness is evened out to soften it; tell the user.

## 1. Find real pages

```bash
python3 scripts/find_book_pages.py silence /full/path/silence --count 24 --budget 110
python3 scripts/find_book_pages.py silence /full/path/silence --add --count 20 --phrases "deep silence" "silence fell" "in silence"
```

Searches the full text of the Internet Archive for English books printed 1840 to 1928, takes one page per book with the word's exact position, and has macOS text recognition confirm it. Only the word and phrases around it are sent. Tell the user pages will be downloaded (about 1 to 3 MB each).

- **Look at `check.png`.** Every red box must sit on the word. Note pages to leave out: index entries, foreign text, unpleasant content, a proper name that is not the meaning wanted. Also leave out repeated passages, scans with a black border near the word, offensive old language, and any page that looks much newer than its listed year (it may be misdated and in copyright). Read the words around the box: they will be on screen.
- Fewer than about 12? Run it again with other phrases (`--phrases "deep silence" "silence fell"`); it carries on from its cache. The site is sometimes slow or down for a moment.
- If the same spelling is a word in another language, phrases with "the" or "of" keep the results English.
- Aim for 35 to 40 pages for the fast run (at least 12). One search gives about 20, so run it again with `--add` and other phrases: it keeps the pages found and looks for new books. Page numbers stay the same.

**Modern words, names and brands** are not in old books. Write 12 or more original passages of 30 to 60 words and print them on aged paper:

```bash
python3 scripts/typeset_book_pages.py podcast /full/path/podcast passages.json        # --add keeps real pages already found
```

Tell the user when pages are printed this way rather than real.

## 2. Film and cut

```bash
python3 scripts/real_book_highlight.py /full/path/config.json --test     # small stills in "<out> shots/test.png", 1 to 3 minutes
python3 scripts/real_book_highlight.py /full/path/config.json            # about 8 minutes: run it in the background
```

```json
{ "pages": "/full/path/silence", "out": "/full/path/Real Books.ecproj", "video": "/full/path/Real Books.mp4", "skip": [19] }
```

| Option | Default | Meaning |
|---|---|---|
| `pages`, `out` | required | Folder from step 1; project to create |
| `video`, `overwrite` | none, `false` | MP4 to render; allow replacing files |
| `order` | mixed light and dark | Page numbers from `check.png`, in order. The first gets the opening dive, the last holds, so choose the two best |
| `skip`, `shots` | none, 40 | Pages to leave out; most books to use |
| `width`, `height`, `fps` | 1920, 1080, 30 | 1080 x 1920 for a vertical reel |
| `dive`, `first`, `interval`, `last` | 1.7, 1.0, 0.07, 1.6 | Seconds for the dive, the hold with the highlighter, each quick book, the last book |
| `camera` | `top` | `top` looks straight down on the book; `angle` looks across it from the reader's side, with more blur and depth |
| `reuse` | `false` | Keep the rendered pictures and only cut again. For `interval`, `last` and `zoom`. `"books"` keeps the book stills and films only the opening again |
| `marker`, `markerStrength` | `#fff01a`, 0.95 | Highlighter colour and strength |
| `wordWidth` | from the word's length | Width of the word as a share of the frame |
| `zoom`, `fstop`, `seed` | 1.07, 1.6, 3 | Push-in during the cuts; lens blur (lower is blurrier); other angles |
| `samples`, `openingSamples`, `saveBlend` | 40, 20, `true` | Render quality; keep the Blender scene of the opening |

Needs Blender, EffectCraft and python3 with Pillow. Progress is in `<out> shots/blender.log`.

## Check

- Contact sheet at the printed `cutTimes`, plus frames on both sides of the first cut (dive to books).
- Read the text near the word on the first and last book: those can be read by viewers.
- Render wide and vertical one after the other, not together: they share the graphics chip.

## Rights and hand-over

- Pages come from books published before 1929, which are out of copyright in the USA. Rules differ elsewhere (often 70 years after the author's death), so say this if the video is an advert. `books used.json` lists title, author, year and link for a credit.
- It is silent. A page flick on each of `cutTimes` and a marker squeak at `swipe` suit it (`sound-and-voice.md`).

## Tweaking by hand

| Change | Where |
|---|---|
| Drop or reorder a book | `Book NN` layers in EffectCraft |
| Opening camera, lamp, table | `opening.blend`, then render over `opening/` |
| Push-in | Scale keys on `Book NN` |
