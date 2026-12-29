# Stage 1: Plan the video

The plan is the creative work. It decides what every scene shows, which effect carries it and how one scene becomes the next, before anything slow is built. Changing a line here costs seconds; changing a finished scene costs a rebuild and a new export.

## Work out the plan

1. **Message.** Write one sentence: who watches, and what they should do or feel at the end.
2. **Material.** List what the user gave you: script, voice, music, photos, references, screenshots. Look at all of it. Step through reference videos, because the motion matters more than the look.
3. **Story.** Hook in the first 2 seconds, build, one big moment, then a clear ending. Put the most surprising shot at the big moment, not at the start.
4. **Scenes.** Break it up, usually 1.5 to 5 seconds each. Give each scene one idea and one main effect. Two effects fighting for attention look cheaper than one done well.
5. **Joins.** Decide how each scene turns into the next. Prefer a join with a reason: the camera flies into a screen that becomes the next scene, or a click opens it. Keep the direction of movement across the join. Save plain cuts for fast rhythm.
6. **Contrast.** Alternate fast and calm, dark and bright, close and wide. If three scenes in a row use the same move, change one.

Choose effects from the library in `SKILL.md` and from `scene-recipes.md`. If neither has what the idea needs, invent it and mark it **new**, so the user knows it needs an early test.

## Choose the right tool for each part

| Part | Tool |
|---|---|
| Things that exist (app icons, logos, wallpapers, photos) | The real file |
| Interface, buttons, invented icons, objects seen from the front | VectorCraft, through the `vectorcraft` skill |
| Anything the camera flies around, into or through; real light and depth | Blender (`globe-journey` for an Earth route) |
| Text, timing, cursor, 2.5D camera, blur, colour, joins, sound | EffectCraft |

EffectCraft is where everything meets. Keep text live there instead of baking it into a picture, so the user can change it.

## Write it down

Save this as `Video Plan.md` in the project folder:

```markdown
# <Video name>
Message: <one sentence>
Format: <size, fps, length>   Look: <colours, light, font, mood in a few words>

| # | Time | What we see | Effect | Made with | Join to next | Voice and sound | Status |
|---|---|---|---|---|---|---|---|
| 1 | 0:00-0:02 | ... | ... | ... | ... | ... | to do |

## Needed from you
<files, handle, wording; say what stands in for each until it arrives>

## Risks
<new effects, long renders, brand logos, private details that will show>
```

If there is a voiceover, its words set the timing: note which word each key action lands on. The status column is how a later session knows where to carry on.

## Show it before building

Show the scene table in chat and ask for a go-ahead, with one or two real choices if there are any (for example, two ideas for the big moment). If the user has already said to go ahead without checking, state the plan briefly and continue. For a small change or a single effect, skip the plan: it would only slow them down.
