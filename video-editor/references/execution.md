# Stage 2: Build the plan, scene by scene

Work through `Video Plan.md` in order and update its status column: to do, still ready, moving, done. Finish a scene before polishing the next, so there is always something worth showing.

## 1. Style frame first

Before animating, make one finished-looking still of each scene that has a new look, at full size with real assets and light. Compare it with the quality bar below. Motion never rescues a picture that looks fake, and a still takes seconds to fix.

For the first scene with a new look, or an effect marked **new**, show the still to the user before going on.

## 2. Make the assets

- Get real icons, logos and wallpapers first. See the table in the `vectorcraft` skill.
- Draw the rest in VectorCraft with one light direction for the whole video. Draw at 2 to 4 times the size it reaches at the closest camera position, or it goes soft in a zoom.
- Make each moving part its own transparent picture.
- Keep assets in the project folder, never in a temporary folder: the project links to them.

## 3. Block, then refine

1. **Block:** put in only the main moves and check the timing against the voice.
2. **Camera:** one continuous path. Several separate camera moves in a row feel like stops.
3. **Detail:** overlap, settle, shadows, blur, tooltips, small reactions.
4. **Sound:** last, once the picture is final.

## 4. Quality bar

Look at each scene for these. They are what separates cinematic from "slides that move".

**Looks real**
- Real things are the real files. Redrawn ones sit beside them without looking different.
- One light direction; soft shadows; no pure flat fills on big objects.
- Interface text is straight, aligned, readable and spelled correctly.
- Everything that should line up across a join does: same icons, same wallpaper, same position.

**Moves like a camera**
- Something is always gently moving, even in a hold. A frozen frame looks like a mistake.
- Nothing starts or stops dead. Ease in and out, and let small things overshoot a little and settle.
- Things start at slightly different times (0.03 to 0.08s apart), not all together.
- Fast moves have motion blur. Zooms are even in *scale*: animate the logarithm of the distance, or they crawl and then lurch.
- Cursors travel in curves and slow down before a click; the thing clicked reacts.

**Tells you where to look**
- One subject per moment. Push the rest back with focus blur, darkness or space.
- Key actions land on the word that names them.
- The last frame holds the call to action for at least 1.5 seconds.

**Sounds right**
- Every visible action has a small sound, quieter than the voice. Music drops while someone speaks.

## 5. Check each scene

```bash
bash scripts/contact_sheet.sh PROJECT.ecproj "Comp name" sheet.png 0.5 1.0 1.4 2.0
```

Pick times around clicks, joins and the fastest moves, not even spacing: problems hide there. Look for empty moments, parts cut off by the frame, and jumps. For anything that slides, also read its position frame by frame.

Name what is weakest in the sheet and fix it, then look again. Two rounds is normal. If it still looks fake after three, the approach is wrong: go back to the style frame or change the effect.

## 6. Join, export, check the real file

Join the scenes, mix the sound once, and export in the background (`joining.md`, `sound-and-voice.md`). Then check the exported video, not only the project:

```bash
swift scripts/video_frames.swift "Full Video.mp4" OUTPUT_FOLDER 0 45 90
```

It takes frame numbers, saves those frames and prints the length and the number of audio tracks. Look at the frames on both sides of every join.

## 7. Hand over

Say what is new and where it starts in the video, what is still a placeholder, which private details are visible, and what you did not check (for example, that you looked at frames and did not watch it play). Before changing a version the user has seen, save a copy, so "go back" is always possible.
