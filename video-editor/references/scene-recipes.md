# Scene recipes

Bigger scenes that worked in real videos. They are worked examples, not one-command scripts: copy the file from `examples/`, change the settings at the top, and adjust the numbers to the new scene.

## Infinite zoom (space to a computer screen)

The camera falls from space into a city, through clouds, in through one window and up to a computer. Its screen becomes the next scene.

- **Files:** `examples/space_dive.py` goes from the last camera position of a `globe-journey` scene down to a city. `examples/city_dive.py` builds the city, room, desk and screen, and the second half of the fall.
- **Why two shots:** one scene can't hold both the Earth and a desk. A white cloud covers the join for about 0.3s.
- **Matching the start:** the first frame must equal the last frame of the scene before. Compare the two pictures; if they differ, correct the camera tilt. Add a crossfade of about 0.25s.
- **Matching the end:** the last frame must be filled exactly by the screen. Render the first frame of the next scene and put that picture on the screen as `desktop.png`. If the next scene's opening changes, render this shot again.
- **Speed:** animate the logarithm of the distance, so it feels equally fast from space to desk.

## Dock hover (fast sweep over several apps)

A real-looking desktop. The camera dives to the Dock while the cursor sweeps from left to right; icons swell under it and show their names.

- **File:** `examples/dock_to_page.jsx`, first half.
- **What sells it:** real icons, wallpaper and menu bar, and Dock magnification worked out from the cursor position, so neighbours swell and shift too. Hovers about 0.3s apart. The camera follows the cursor in one unbroken path.
- **Avoid:** icons on separate cards or pedestals with the camera stopping at each. It looks static.
- For one app that gets a notification or a click, use the Dock slide effect instead.

## Click opens a page, focus on one button

The cursor clicks an icon, the icon bounces, a page grows out of it, and the camera pushes in while everything except the button goes out of focus. The button is clicked and reacts.

- **Files:** `examples/dock_to_page.jsx`, second half; `examples/social_page.js` draws the page, buttons and heart in VectorCraft.
- **Order:** click, bounce, page grows in about 0.6s with a slight overshoot, posts arrive 0.06s apart, blur fades in over 0.8s as the camera moves, click, button changes on the next frame, hearts.
- **Watch for:** the page growing faster than the camera pulls back, which gives an empty moment. Check frames all through the opening.
- **Real details:** use the user's real handle and photo, and check the spelling with them: a wrong handle sends viewers to someone else. Don't invent follower numbers. Say which private details can be read before the blur.
