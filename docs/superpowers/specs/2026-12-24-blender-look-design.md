# Blender look and "watch it made": design

The owner looked at the 20 numbered designs in `docs/design/blearn-ui-designs.pdf` (source: `docs/design/blearn-ui-designs.html`) and said "do it all". This file records what that means once the 20 are built together, because several of them ask for the same tap or the same space. Lines marked **my call** were decided by the assistant, not the owner, and can be changed.

## Why

The owner's goal is a step-by-step tutorial that teaches. Two requests drive this work:

1. The lesson's 3D model should look like Blender does: grey solid shading with dark edges, and in Edit Mode black points, edge lines and orange selection.
2. Clicking a part should animate how that part is made.

## One rule for colour

Orange means selected, as in Blender. Blue means the control you are on. Nothing else uses orange or blue.

## The 20 designs, as built together

Numbers are the PDF's.

| # | Design | Built as |
|---|---|---|
| 1 | Solid view | The viewer draws the lesson's mesh itself: Blender's grey, flat shaded, dark edge lines, grid floor with a red X line and a green Y line, background `#3d3d3d`. |
| 2 | Edit Mode view | Black points on corners, lines on edges, selected faces and their edges and points in orange. |
| 3 | The mode follows the step | Every step says its mode. Object Mode steps show the orange outline of a selected object. A label in the viewer's corner reads "Object Mode" or "Edit Mode". |
| 4 | Ghost of the finished shape | The finished shape is drawn over the step's shape as faint dashed lines, only where the two differ. On by default on steps whose shape is not the finished one. |
| 5 | Tap a part, it builds itself | Tapping a part (its dot, the model near it, or its row's play button) opens its card and plays its animation from the starter shape. |
| 6 | A bar you can drag | While a part with an animation is open, a bar under the picture has a mark per action, a play/pause button, and can be dragged both ways. |
| 7 | The actions light up in time | In the part's numbered list, the action being shown is blue and earlier ones get a tick. |
| 8 | Keys shown as they are pressed | The current action's keys appear as key caps in the viewer's corner. The action before fades. |
| 9 | Before and after slider | A Compare tool. On: one handle across the viewer, left of it the step before, right of it this step. **My call:** it is a tool you switch on, not always there. |
| 10 | The key move on repeat | After one full play-through, the action marked as the main one repeats three times, slower, with arrows along the movement. |
| 11 | Then it is your turn | After the repeats, the viewer goes back to the learner's own step with the ghost on, and the card and hint line say to do it in Blender. "Watch again" replays. |
| 12 | Laid out like Blender | From 1024 px wide: the viewer fills the left, a side panel on the right has the tabs Steps, Parts and Check, and a hint line runs along the bottom. |
| 13 | Phone: model on top, step in a sheet | Under 1024 px: viewer on top, a sheet below it with three heights (peek, half, full). The sheet holds the same three tabs. |
| 14 | Parts as a Blender list | The Parts tab is a tree like the Outliner: the object, then its parts. Choosing a row turns that part's faces orange and opens its card. The row's play button plays it. |
| 15 | Steps on a timeline | From 1024 px: the steps are diamonds along the bottom of the viewer, a blue line marks the current one, a flag at the end shows the finished model. **My call:** phones keep Back, "Step n of 8" and Next, because eight diamonds are too small to tap at 360 px. |
| 16 | The whole site in Blender greys | Every page moves to the greys below. |
| 17 | A card that points at the part | From 1024 px the part's card floats inside the viewer with a line to the part. **My call:** on phones the card is in the sheet, because a floating card would cover the model. |
| 18 | A round menu on the part | **My call:** a plain tap plays (design 5), so the round menu opens on press-and-hold or right-click, and from the keyboard. Four choices: Watch it made, Go to its step, Look from below (or above), Close. The hint line says "Hold a part for more". |
| 19 | Tool buttons down the left edge | Play, Wire, Ghost, Compare, Top, Front, Below, Reset. **My call:** under 1024 px the four view buttons fold into one View button that opens them, so every button stays 44 px. |
| 20 | A hint line under the model | At rest it says what a tap, a drag and a hold do. During an animation it shows the action's text. It also carries "No parts to tap in this step" and loading text. |

## Look

| Token | Value | Used for |
|---|---|---|
| gap | `#151515` | page background, 2 px gaps between areas |
| head | `#232323` | top bar, hint line, tab strip |
| panel | `#303030` | side panel, sheet, page areas |
| card | `#282828` | cards inside a panel |
| field | `#545454` | inputs, inactive buttons |
| viewport | `#3d3d3d` | the 3D viewer's background |
| fg / muted | `#e6e6e6` / `#a9a9a9` | text |
| accent | `#4772b3` | the active control, primary buttons |
| accent text | `#8fb4ee` | links and small blue text on grey |
| select | `#ff9a2e` | selected things only |
| mesh lit / shaded | about `#9ea0ac` / `#62636b` | the model |
| mesh edge / point | `#17181c` / `#000000` | the model |

Fonts: Inter for everything (it is Blender's own interface font), Barlow Semi Condensed 600 for page and section headings. Corners: 6 px on areas, 4 px on controls. No blur, no gradients, no glow.

## Data

The viewer needs quads, named groups of faces and shapes it can blend between, which a `.glb` does not give. So the `.glb` files go, and each lesson gets one generated `build.json`.

`lessons/assets/<id>/build.json`, written by the solution script from real Blender geometry:

```json
{
  "v": 1,
  "faces": [[0, 1, 2, 3]],
  "groups": { "feet": [12, 13, 14, 15] },
  "shapes": { "slab": [0.0, 0.0, 0.7], "table": [], "bench": [] }
}
```

- One list of faces for the whole lesson: the richest shape's. Each face is 3 or more vertex numbers.
- `shapes` maps a name to that shape's vertex positions, flat `x, y, z`, Blender coordinates (Z up, metres), 4 decimals. Every shape has the same length.
- A shape that does not have a part yet has that part's vertices folded onto where it grows from, as an extrude of length 0 would leave them. The viewer does not draw faces with no area or edges with no length.
- `groups` maps a name to face numbers.

Lesson file changes:

- `goal.model`, `steps[].model`, `exerciseModel` and `hotspots[].models[]` are shape names from `build.json`, not file names.
- `steps[].mode` is required: `"object"` or `"edit"`.
- `steps[].select` is an optional list of group names, shown selected. Only on Edit Mode steps.
- `hotspots[].faces` is an optional list of group names: the faces that are this part.
- `hotspots[].make` replaces `hotspots[].do`: 1 to 5 actions. Each has `text`, and optionally `keys` (list of key cap labels), `model`, `mode`, `select`, `view` (`"above"` or `"below"`), `seconds`, and `main: true` on exactly one. What an action leaves out carries over from the action before. The animation starts from the first step's shape in Object Mode, seen from above, with nothing selected.

## Behaviour that must hold

- The learner's step is never lost by looking at a part, playing an animation, or opening a menu.
- With "reduce motion" set in the system, nothing plays by itself and the camera does not glide. Play and the bar still work when the learner uses them.
- Everything can be done from the keyboard. Touch targets are at least 44 px. No horizontal scroll at 360 px.
- If the model can't be downloaded or WebGL is missing, the text of the lesson still works and the viewer says what happened.
- No backend. Nothing new is stored except what the page needs to remember in this browser.

## Not in this work

- New lessons, new check rules, and the `/learn` map. They come after, from `docs/design/blearn-contents.pdf` once the owner has answered its questions.
- Animations for tools other than extrude. The format allows them, but only lesson 2-03 exists.
- Changes to what the extension checks.

## Approaches considered

1. **Keep `.glb` and restyle it.** Cheapest. It gives the grey look but not quads with certainty, not named face groups, and no way to blend the slab into the table, so designs 2, 5, 9 and 14 would be faked.
2. **Record each animation as a video.** Looks exactly like Blender, but can't be turned, can't be dragged frame by frame without heavy files, and breaks the rule that the model is clickable.
3. **One generated mesh file with shapes to blend between (chosen).** The solution script already builds the real geometry. Exporting it as quads with groups and folded shapes lets one viewer do the look, the selection, the animation and the comparison, and the script can prove each shape equals what Blender builds.
