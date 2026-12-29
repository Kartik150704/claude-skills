---
name: video-editor
description: Plan and build cinematic, close-to-real motion-graphics videos - first a scene-by-scene workflow of effects, then each scene built step by step in EffectCraft (After Effects-style compositor), VectorCraft and Blender, with ElevenLabs sound and voiceover. Ready-made effects - Kinetic glitch, Flash burst, Word swap, Tile drop, Chat typing, Dock slide, Real book highlight - plus worked scenes such as an infinite zoom into a computer screen. Use this skill whenever the user wants a promo, ad, launch video or reel made of motion graphics, a video workflow or effects plan, a cinematic zoom or transition, animated text, kinetic typography, a glitch, title or intro, a fast photo montage, a typing or cursor animation, an app or chat demo, sliding icons, a word highlighted across many book pages, videos merged into one, or background sound, sound effects or a voiceover for a video, or wants to recreate the motion from a reference video or screenshots, or mentions EffectCraft or .ecproj files, even if they do not name the effect.
compatibility: Needs EffectCraft (its effectcraft-cli, or the effectcraft MCP server). The bundled scripts run on macOS with osascript, or anywhere with Node, except Dock slide and the typing sound, which need macOS. Sound needs an ElevenLabs API key, curl and jq.
---

# Video editor

Make motion graphics that look filmed rather than assembled, and hand back two things: an editable `.ecproj` and a video the user can watch.

## Two stages

A video goes through two stages, because most rejected work comes from building before the idea and the look are settled.

1. **Plan.** Read `references/planning.md`. Turn the idea into a scene-by-scene workflow: what we see, which effect, which tool makes it, how it joins the next scene, and the sound. Save it as `Video Plan.md`, show it, and get a go-ahead.
2. **Build.** Read `references/execution.md`. Take the scenes in order: a finished still first, then motion, a check against the quality bar, then the next scene. Join, add sound, export, and check the exported file.

If a `Video Plan.md` already exists, carry on from its status column. For one effect or a small change to an existing video, skip stage 1, but still use the quality bar in `execution.md`.

## Effect library

| Effect | Use it for | How |
|---|---|---|
| Kinetic glitch | Two or more short lines of text, revealed word by word while sliding left; later lines arrive with a glitch | `scripts/kinetic_glitch.js`; read `references/kinetic-glitch.md` first |
| Flash burst | Many photos cut together very fast, ending in one flash of light; standalone or added after another sequence | `scripts/flash_burst.js`; read `references/flash-burst.md` first |
| Tile drop | Moving from one image to the next: a 3x3 grid breaks up, tiles fall, and the view zooms through the middle | `scripts/tile_drop.js`; read `references/tile-drop.md` first |
| Word swap | Big single words over full-screen photos that change on a steady beat | `scripts/word_swap.js`; read `references/word-swap.md` first |
| Chat typing | Showing an app: a message is typed, the camera follows, a cursor curves in and sends it | `scripts/chat_typing.js`; read `references/chat-typing.md` first |
| Dock slide | Racing past app icons and stopping on one that gets a notification, or that a cursor clicks to open | `scripts/dock_slide.js`; read `references/dock-slide.md` first |
| Real book highlight | Any word highlighted across many real old books: a 3D book on a table, a dive to the word, then a fast run of scanned pages with the word locked in place | `scripts/find_book_pages.py`, then `scripts/real_book_highlight.py`; read `references/real-book-highlight.md` first |
| Book highlight (drawn) | The same idea with clean drawn pages, made in 20 seconds. Only when a graphic look or a quick draft is wanted | `scripts/book_highlight.js`; read `references/book-highlight.md` first |

**Finished projects to start from.** For a book highlight of a word already made (AURA, MARKETING), or any small change to one, read `references/project-examples.md` and use `scripts/project_example.py` instead of building again.

Bigger scenes are in `references/scene-recipes.md`, with worked examples to adapt: **Infinite zoom** (space to a computer screen, in Blender), **Dock hover** (a fast sweep over several apps) and **Click opens a page** (focus blur onto one button).

## Joining videos

To merge finished projects into one video, read `references/joining.md` and use `scripts/join_videos.js`. It can cut, fade, dive into a point, or pop the next video out of a chat as a small window.

## 3D globe

For an Earth with a route between two cities, use the `globe-journey` skill if it is installed, then join its project here.

## Drawing the pictures

For icons, objects or app windows, use the `vectorcraft` skill if it is installed. Use the real thing when it exists (real app icons, a real logo, a real wallpaper): people notice imitations.

## Sound and voiceover

For background sound, sound effects or a voice, read `references/sound-and-voice.md`. It uses `scripts/elevenlabs.sh` to make sounds, `scripts/add_sound.js` to mix them in time with the picture, and `scripts/measure_audio.js` to check the result. Do this last, once the picture is final.

## Using the library

If the request matches an effect here, use its script: the timing and easing are already tuned. To chain Kinetic glitch, Flash burst, Tile drop and Word swap, build the first with `out`, then add the next with `project` and `appendTo`. Chat typing, Dock slide and both Book highlights always make their own project, so join them with `join_videos.js`. For anything else, build it by hand with the steps below. When a new effect turns out well, offer to add it to the library. To add an effect to the library, put its recipe in `references/`, its builder in `scripts/`, and a row in this table.

## Building one effect

1. **Find the reference.** Look for a video or stills in the user's folder. Stills show the look but not the motion, so if there is a video, step through it a few frames at a time and note when each word appears and where it sits.
2. **Settle the inputs.** You need the text and the output folder. Default to 1920x1080, 30 fps, white on black. State your defaults instead of asking about each one.
3. **Build.** Use the effect's script, or EffectCraft commands (below).
4. **Check the motion, not just the look.** Render a contact sheet of many times, and also read the position of moving layers on every frame. Small reversals are invisible in stills but obvious in playback.
5. **Deliver.** Save the `.ecproj`, render an MP4, and tell the user which layers and keyframes to change for tweaks. Say plainly if you only checked frames and not real-time playback.

## Working with EffectCraft

**Command line** (macOS: `EffectCraft.app/Contents/MacOS/effectcraft-cli`; `--help` lists everything):
- `run --commands steps.jsonl --empty --save-as out.ecproj` builds from one `{"command", "params"}` object per line.
- `render --project out.ecproj --comp NAME --format h264 --out out.mp4` exports.
- `commands --filter TEXT` finds commands and their parameters.

**MCP server**: the same commands through `command_run` and `batch`, plus `render_preview` with `times` for contact sheets. Call `agent_folders` early. If `write_folder` is null, the server cannot save: tell the user, and get their agreement before changing its folder settings or saving another way. An MCP session may also be a background copy, so edits may not show in the user's open window.

**If the project is open in the user's EffectCraft window**, tell them to reopen it after you change the file, so they don't save an old version over it.

## Pitfalls

- **Text drifting backwards.** Position keyframes get automatic curved motion paths. With three or more keys on a line, the curve overshoots a key and comes back, so text visibly slides the wrong way. After setting position keys, set `keys.interpolation` with `"spatial": "linear"` on all of them. This is separate from speed easing, which stays as set.
- **Words that pop on.** Use a text animator with opacity 0 and a range selector in Index units whose Start has hold keyframes. The full line stays laid out, so earlier words never shift.
- **Missing font styles** are replaced silently. Check with `text.fonts` first, and tell the user when you use a substitute.
- **Adjustment layers affect everything below them.** Keep an effect in its own composition and nest that in the user's edit.
- **One export per folder at a time.** EffectCraft refuses a second export into a folder that is already being written to. Run them in turn, or use separate folders.
- **Sampling frames.** A time like 0.667 falls just before frame 20 at 30 fps. Use the exact frame time or slightly after it.
