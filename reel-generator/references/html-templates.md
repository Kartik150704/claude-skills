# HTML templates (designed scenes rendered from HTML/CSS)

For designed, product or UI-heavy scenes, build them in **HTML/CSS** rather than Pillow: real fonts (SF Pro via `-apple-system`), gradients, blur, glass, 3D transforms and layout. A template is a web page whose CSS animations are scrubbed frame by frame (`window.Reel.seek(t)` pauses every animation at `t`) and captured with Brave or Chrome through `puppeteer-core` into an MP4.

## Use in a reel
```json
{"html": {"template": "product", "data": {"name": "Swindler", "kicker": "02 / 03 · <b>AI INTERVIEW COPILOT</b>",
          "tagline": "Your secret interview weapon.", "url": "swindler.kuple.in", "accent": "#8B5CF6", "accent2": "#C084FC",
          "logo": "images/logo.png", "logo_filter": "brightness(0) invert(1)", "screen": "images/site_strip.jpg", "scroll": "-40%"}},
 "duration": 2.79, "snap": false}
```
The renderer renders the template for the scene's length and uses it as a video scene. Relative asset paths resolve against the reel config. Rendering takes about 6 s for a 2.8 s scene.

## Templates
### `product`: phone mockup product card
The live website scrolls inside a 3D-tilted phone that swings into place, over a blurred and darkened copy of the same site, with two drifting brand-colour glows, grain and a vignette. A glass logo tile pops in, then a monospace kicker, then the name rises letter by letter with a shine sweep, then the tagline and a glowing URL pill. Data fields: `name`, `kicker` (HTML allowed; `<b>` = accent), `tagline`, `url`, `accent`, `accent2`, `logo` (+ `logo_filter`, e.g. `brightness(0) invert(1)` to make a dark logo white), `screen` (a tall image that scrolls inside the phone), `background` (defaults to `screen`), `scroll` (how far the screen scrolls, e.g. `-40%`), `accent_from` (letter index from which the name is accent-coloured).

### `browser_tour`: all products in one browser window, switching tabs
A dark macOS browser with a tab for every product (icon + title) and a live address bar. Each product's **desktop** site plays in the window (slow scroll), with a blurred copy of it behind, brand-colour glows and the name / tagline / URL underneath (the name rises letter by letter and auto-fits long names). The switches between products **vary**:
- `click`: the cursor travels to the next tab, then a click ripple and a crossfade
- `type`: the cursor clicks the address bar, the URL types out, a loading bar runs, then a white flash and the page
- `shortcut`: a ⌃ ⇥ key chip appears and the pages slide left
- `swipe`: the pages slide right with motion blur (trackpad swipe)
- `zoom`: a tab click, then the new page zooms in

Data: `products` = list of `{name, title (tab), kicker, tagline, url, accent, accent2, icon, screen, ratio (screen height/width), scroll (0–1, how far to scroll)}`, plus `seg` (seconds per product, e.g. 5 song beats), `transitions` (the order, cycled), and `head` (top label, HTML; `<b>` = accent). Scene duration = products × seg. Desktop screens: `capture_site.mjs URL prefix --w 1440 --h 900 --scale 1.5 --mobile 0 --shots 2`, then stitch the two shots (10 % overlap) into one strip.

## Getting product screens
`node scripts/html/capture_site.mjs https://site.com out/prefix --shots 4` saves phone-sized (432×936 @2.5×) screenshots at four scroll positions (`prefix_0.png` …). Stitch shots 0–2 into one tall strip, removing the 10 % overlap, for the phone `screen` (see the 2026-recap project).

## Tools
- `scripts/html/render_template.mjs <template_dir> <data.json> <out.mp4> --dur 2.8 [--stills 0.5,1.5]` renders, or writes PNG stills for a quick check.
- `templates/runtime.js` handles data injection (`?data=`), waits for fonts and images, and provides `Reel.seek`.
- Requires `node` and `npm install` in the skill folder (`puppeteer-core`). Uses Google Chrome or Brave (`CHROME_PATH` to override).

## Making a new template
Create `templates/<name>/index.html`, include `<script src="../runtime.js"></script>`, animate everything with CSS `@keyframes` (delays included; `Reel.seek` handles timing), and fill the content in `window.TPL.setup = (data) => {...}`. Check it with `--stills` before rendering, and look at the frames.
