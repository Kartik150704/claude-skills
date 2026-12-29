# Start from a finished project

Finished projects to learn from and to edit, so a small change does not mean building again. `examples/projects/index.json` lists them.

## When to use one

| Request | Do this |
|---|---|
| The same word, with another pace, length, number of books, title, logo or sound | Start from the example: seconds, no Blender |
| A **new word** | The word is part of the pictures, so film it new: `references/real-book-highlight.md`. Copy the pace and layer layout from the example |
| Another effect with fast cuts | Read the example's layers for its timing |

## Use it

```bash
python3 scripts/project_example.py list
python3 scripts/project_example.py get real-book-highlight-marketing-vertical "/full/path/New Video" --interval 0.2 --books 15 --last 2 --text "Stop scrolling" --video
```

`get` copies the project and its pictures into a new or empty folder, applies the edits, checks that no picture is missing and prints the project path. All options are optional: `--interval` seconds per quick book, `--last` seconds for the final book, `--books` how many to keep, `--text` a title on a dark band, `--video` also render an MP4. Never edit the files in `examples/projects/`.

The pictures come from `--zip FILE`, else `~/.claude/video-editor-examples/`, else the `url` in `index.json` (public, 34 to 39 MB, downloaded once and kept). If the download fails, ask the user for the zip, or build new. A zip that does not match its `sha256` is refused.

For other changes, run EffectCraft commands on the copy (see `SKILL.md`), then look at `scripts/contact_sheet.sh` stills before delivering.

## How the book projects are built

One composition, `Real Book Highlight`, 30 fps, no nested compositions and no sound:

| Layers, bottom to top | Content | Time |
|---|---|---|
| `Opening` | 81 pictures: the dive to the word and the highlighter | 0 to 2.7 s |
| `Book 02`, `Book 03` ... | One still per book, one after another without overlap | about 0.09 s each, falling to 0.07 s |
| last `Book` | The final book, held | about 1.6 s |

The highlighter and lens blur are in the pictures. The word is at the same spot and width in every picture, which is why any order or number of books works. Keep text and logos away from the middle of the frame.

The projects in `examples/projects/` are for reading: opened directly they have no pictures. Use `get` for a working copy.

Each copy includes `books used.json` with the sources. Mention the fast flashing when delivering.

## Add an example

Save JPG copies of the pictures in `media/` beside the project, change the paths in the `.ecproj` to `media/...` (no personal folders), zip the folder under the example's name, and add an entry with its `sha256` to `index.json`. Ask before putting anything online: anyone with the link can open it.

To host it, use the `upload_public_asset` tool of the script-writer MCP server (admins only) or Admin > Public assets in its web app. Put the zip's link in `url` and the `.ecproj` link in `project_url`. If the returned link starts with `127.0.0.1`, keep its id and use the server's public address instead, as in the existing entries. Download it once to check.
