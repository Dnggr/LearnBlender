# Architecture

## One lesson file feeds both sides

The lesson file is the centre of the project. Four parts connect to it or to each other:

- **Lesson file** (`lessons/<id>.json`) holds the steps, hotspots, exercise, hints, cards and checks.
- **Solution script** (`solutions/<id>.py`) builds the correct model in Blender, proves the checks can be passed, and exports the 3D model as shapes the site can draw.
- **Website** (`web/`) shows the lesson and its 3D models, and saves progress in the browser.
- **Blender extension** (`extension/blearn/`) loads the starter file, checks the scene offline, and says what to fix.

What moves between them:

- Lesson file to website: text, steps and hotspots.
- Lesson file to extension: checks and hints.
- Solution script to website: `build.json`, the 3D model. It also makes the starter file for the extension.
- Extension to website: a result link.

Because the text and the checks come from the same file, they can't drift apart.

## Never edit the copies

`npm run sync` copies the sources into `web/` and `extension/`. The copies are committed because Vercel can't run Blender. Edit the source, run the sync, and commit both. `npm run sync:check` must pass.

| Source | Copy |
| --- | --- |
| all of `lessons/*.json`, sorted by `level` then `order` | `web/src/generated/lessons.json` |
| `lessons/assets/<id>/build.json` | `web/public/lessons/<id>/build.json` |
| `lessons/<id>.json` | `extension/blearn/lessons/<id>.json` |
| `lessons/assets/<id>/*.blend` | `extension/blearn/lessons/assets/<id>/` |
| `siteUrl` in `blearn.config.json` | `extension/blearn/config.json` |

`web/public/lessons/` and `extension/blearn/lessons/` belong to the sync script. It deletes any file there that has no source, so keep hand-written files out of them.

`npm run build:extension` writes two more generated files to `web/public/downloads/`: the zip, and `blearn-files.json` with the SHA-256 of every file in it. `npm run sync:check` compares those hashes with `extension/blearn/`, so it also fails when the zip is older than the extension.

The script validates every lesson, its `build.json` and the names one uses from the other before it writes anything. A lesson without a `build.json` is a problem. Copies are compared byte for byte, so `.gitattributes` fixes line endings to LF.

## Lesson JSON

```json
{
  "id": "2-03-extrude",
  "level": 2,
  "order": 3,
  "title": "Extrude: build a table",
  "manual": "https://docs.blender.org/manual/en/5.2/…",
  "why": "Two sentences, including where it shows up in a game.",
  "goal": { "model": "table", "caption": "One sentence." },
  "steps": [
    { "id": "s5", "text": "…", "key": "Tab", "menu": "…", "model": "slab", "mode": "edit", "select": ["feet"], "view": "below" }
  ],
  "hotspots": [
    { "id": "leg", "label": "Leg", "at": [-0.925, -0.6, 0.35], "also": [[0.925, 0.6, 0.35]], "models": ["table"], "faces": ["leg_sides", "feet"], "make": [{ "text": "…", "keys": ["E", "0.7", "Enter"], "model": "table", "main": true }], "how": "…", "key": "E", "menu": "Face > Extrude Faces", "step": "s4" }
  ],
  "mistakes": [ { "problem": "…", "fix": "…" } ],
  "exercise": "…",
  "exerciseModel": "bench",
  "starter": "starter.blend",
  "checks": [
    { "rule": "ground_contacts", "label": "Rests on 4 feet of equal length", "name": "Bench", "count": 4, "hint": "…" }
  ],
  "hints": ["…", "…", "…"],
  "cards": [ { "q": "Extrude hotkey", "a": "E" } ]
}
```

- Every `model`, `models` and `exerciseModel` value is the name of a shape in the lesson's `build.json`, made of a-z, 0-9 and _.
- `key` and `menu` are optional on steps and hotspots.
- `steps[].mode` is required: `"object"` or `"edit"`, the mode Blender is in when the step is done. The viewer draws an Object Mode step with the orange outline of a selected object, and an Edit Mode step with points on the corners.
- `steps[].select` is an optional list of groups from `build.json`, shown selected. Only on Edit Mode steps. An empty list is the same as none.
- `steps[].selectMode` is optional: `"vertex"`, `"edge"` or `"face"`, what a click selects at the end of the step. Only on Edit Mode steps. If one step or action of a lesson has it, every Edit Mode step must have it, and in every part the first action in Edit Mode. Vertex mode shows the points on the corners, and edge and face mode don't. Without it the step has the points and can only select groups of faces.
- What `select` can name depends on the select mode: in face mode groups of faces, in edge mode also groups of edges, in vertex mode groups of any kind. As in Blender, a face also turns orange when all its edges (edge mode) or corners (vertex mode) are selected.
- `hotspots[].faces` is an optional list of face groups: the faces that are this part. They turn orange while its card is open. Leave it out for a part that is not made of faces, such as the place where two meet.
- `hotspots[].step` is optional. When present, it must equal a `steps[].id`.
- `hotspots[].models` is an optional list of the shapes the hotspot is true for. Each one must be the goal model or a step's model. Without it, the hotspot belongs to the goal model only.
- A step shows every hotspot that is true for its model. The ones whose `step` is that step stand out. Give every step's model at least one hotspot.
- `hotspots[].at` is a point in Blender world coordinates (Z up, metres). It must lie on every model in `models`. The solution script checks this.
- `hotspots[].also` is an optional list of extra pick points in the same coordinates. They get no dot. A click on the model selects the hotspot whose `at` or `also` point is nearest, up to 0.5 m away, so spread enough points that every part of the model answers a click.
- `hotspots[].make` is an optional list of 1 to 5 short actions that make the part, complete on their own and true on every model in `models`. The part card shows their texts as a numbered list first, then `how`, which should then only give the reason in a sentence or two. The viewer plays them. Leave it out for a part the learner does not make, such as the starter slab.
- An action has `text`, and optionally `keys` (the labels of the key caps), `model` (a shape), `mode`, `selectMode`, `select` (groups), `together`, `view` (`"above"` or `"below"`), `seconds` (1.6 without it, 2.4 for the main one) and `main`. Exactly one action has `main: true`: the one that repeats at the end. `model`, `mode`, `selectMode`, `select` and `view` say how things are when the action ends, and what is left out stays as it was. The first action starts from the first step's shape in Object Mode, seen from above, with no select mode and nothing selected. An empty `select` clears the selection. When only `selectMode` changes, the selection keeps what the new mode can hold, as in Blender: an edge loop is gone in face mode, and stays gone when a later action goes back to edge mode. The parts that `select` adds turn orange one after another, as with Shift + Click. With `together: true` they do so all at once, as an edge loop does with Alt + Click. It needs a `selectMode` and a `select` that is not empty. What a selection kept is worked out on the shape on screen, so in an action that changes `model`, give `select` again if the selection has been through a mode switch. Give the mode key and the click an action each, because together the old and the new selection blend. Five actions then have no room for all three modes after Tab, so split such a part in two. Each starts again with Tab. Shapes may only change to one that has more parts, because the arrows and the ghost show what grows.
- `steps[].view` is optional. `"below"` starts the camera under the model. Without it the camera starts above. Choosing another step always goes back to that step's view, and so does the viewer's Reset tool.
- In a check, every key other than `rule`, `label` and `hint` is passed to the rule as a keyword argument. `label` is required and `hint` is optional, but give every check one: the result page has nothing else to show.
- The hint of a failed check is left out when its object is missing or not a mesh, except for `object_exists`. The rule could not look at anything, so its advice would be wrong.
- The exercise asks for a different model from the one the steps build, and the finished follow-along model must fail its checks. Otherwise copying the steps would pass. The solution script asserts this for every lesson.
- `exerciseModel` is optional: the shape of what the exercise asks for. Your turn then has a button that shows it in the viewer, without hotspots. The button takes its wording from the `name` of the `object_exists` check, so "Bench" gives "See the bench in 3D".
- `hints` has exactly 3 entries, for the exercise: the idea, the method, then nearly the answer.
- `starter` is a file name inside `lessons/assets/<id>/`.

## Table and bench geometry for 2-03

Blender coordinates, in metres:

- The starter is a mesh named `Slab`: a box from x -1 to 1, y -0.6 to 0.6 and z 0.7 to 0.8.
- It is cut into a 3 by 3 grid on top and bottom. The cut lines sit at x = ±0.85 and y = ±0.45 and run all the way round, so every face is a quad.
- The four bottom corner faces are 0.15 by 0.15. The finished table extrudes them down 0.7, so the feet sit at z = 0.
- The bench is the finished table with a backrest: the three top faces with y between 0.45 and 0.6, extruded up 0.6 together. Its highest point is z = 1.4.
- Scale is (1, 1, 1).

Files in `lessons/assets/2-03-extrude/`:

| File | Contents |
| --- | --- |
| `starter.blend` | Only the `Slab` object, with nothing selected in its mesh |
| `build.json` | The bench's faces, with the shapes `slab` (the starter), `table` (the finished steps) and `bench` (the exercise) |

## Door and cupboard geometry for 2-04

Blender coordinates, in metres:

- The starter is a mesh named `Board`: a box from x -0.45 to 0.45, y -0.05 to 0.05 and z 0 to 2, cut all the way round at z = 0.5 and z = 1.2. The front is at y = -0.05.
- The door insets the two upper front faces by 0.1, each on its own, and pushes them in 0.04. The cupboard door of the exercise does the same with all three, 0.06 deep.
- `build.json` holds the shapes `board`, `inset`, `door` and `cupboard`.
- Its faces are numbered from the top down, because the viewer lights a selection in that order.

| Group | Faces |
| --- | --- |
| `panels` | 2 |
| `frame` | 6 |
| `rail` | 2 |
| `walls` | 8 |
| `low_panel` | 1 |
| `low_frame` | 4 |
| `low_walls` | 4 |
| `back` | 3 |
| `sides` | 8 |

## Board, bookshelf and wall geometry for 2-05

Blender coordinates, in metres:

- The starter is a mesh named `Board`: a box from x -0.7 to 0.7, y -0.1 to 0.1 and z 0 to 0.9, with six faces.
- The bookshelf has 8 cuts, one at every 0.1 of height. Strips 1, 5 and 9 of the front are extruded 0.3 forward.
- The wall of the exercise has 6 cuts, one at every 0.2 of width. Strips 1, 3, 5 and 7 of the top are extruded 0.2 up.
- `build.json` holds the shapes `board`, `strips`, `bookshelf` and `wall`. Its mesh has both sets of cuts. A cut that a shape does not have is folded onto the nearest end of the board, so the strip in the middle is the whole face and does not move. Use an even number of cuts for this.
- Loop cut runs in background mode only with a 3D viewport in the context. See `in_viewport` in the solution script.

## Build data

`build.json` holds a lesson's mesh in a form the site can blend from one shape to another. The solution script writes it from real Blender geometry. It is the only model file the site loads.

```json
{
  "v": 1,
  "faces": [[0, 1, 4, 3]],
  "groups": { "feet": [8, 15, 36, 43] },
  "shapes": { "slab": [-1.0, -0.6, 0.7], "table": [], "bench": [] }
}
```

- `faces` is one list for the whole lesson: the faces of the shape with the most parts. Each face is 3 or more vertex numbers.
- `shapes` maps a name to the position of every vertex, as one flat list of x, y, z in Blender coordinates with 4 decimals. All shapes have the same length.
- A shape that does not have a part yet has that part folded flat onto the faces it grows from, as an extrude of length 0 would leave it. Faces without area and edges without length must not be drawn.
- `groups` maps a name to face numbers. Every face is in exactly one group.
- `edgeGroups` is optional and maps a name to edges, each as its two vertex numbers: `{ "seam": [[1, 4], [4, 7]] }`. Each one must be an edge of a face in `faces`.
- `vertexGroups` is optional and maps a name to vertex numbers: `{ "tip": [12] }`.
- For a bevel, make one edge group of every edge of the finished strip's faces: the long sides, the ends and any edges between segments. In the shape before the bevel it shows as the original edge, and after it as the selected strip, without changing `select`. One long side alone stays a line, and the strip's faces show nothing before the bevel.
- Edge and vertex groups may overlap and don't have to cover the mesh. A name is used only once among the three kinds, because a lesson names a group without saying its kind. In a shape where a part is folded, its edges and vertices are found where they lie.

The groups of 2-03, all named from the finished bench:

| Group | Faces |
| --- | --- |
| `top` | 6: the top faces that are not along the back edge |
| `back_top` | 3: the top faces along the back edge, which the backrest lifts |
| `under` | 5: the bottom faces that are not corners |
| `feet` | 4: the corner faces, which the legs push down |
| `leg_sides` | 16 |
| `slab_sides` | 12 |
| `backrest_sides` | 8 |

The solution script proves that each shape draws exactly the faces Blender builds for it (30, 46 and 54), that every face is in one group, and that two exports give the same bytes. `npm run sync` runs `validateBuild` on the file, and the site reads it with `web/src/lib/build.ts`, whose `parseBuild` checks the same rules in the browser. Change both together. `validateLessonBuild` checks that the shapes and groups a lesson names are there and that the select mode can hold them.

`export_build` in `solutions/common.py` takes the edge and vertex groups as numbers of the mesh it exports, and sorts them. The solution script proves each one with `assert_group_selected`: it selects the parts on Blender's own model of a shape, the way the lesson says, and the group must be exactly that selection. Prove a group on a shape where its parts are unfolded, and a group that is selected before a bevel on the folded shape too, because only that one has the edge the learner clicks. `extension/tests/test_export_build.py` tests both functions.

## The viewer

`web/src/components/viewport/` draws `build.json` the way Blender draws a mesh:

- `stage.ts` holds the three.js scene, the camera and the clicks, and no React. `model.ts` is the mesh in one look, or part way between two, and `drawing.ts` its colours, line widths and materials. The scene is in Blender coordinates inside one turned group. It draws only when something changed.
- `Viewport.tsx` downloads the build, places the numbered dots and holds the Wire, Ghost and Compare switches. `ToolColumn.tsx` is the tools on the left edge and `HintLine.tsx` the line under the picture.
- `web/src/lib/frames.ts` turns a step into what the viewer shows: a shape, a mode, a selection and a view.
- `web/src/lib/selection.ts` works out what is selected in a look that has a select mode, as Blender does: which faces, edges and corners turn orange in vertex, edge and face mode, and what a mode switch keeps (`passed`). It uses only the shape on screen and draws nothing. A look without a select mode uses `selectionAt` in `build.ts`, which knows faces only.
- `pickedEdges.ts` draws the selected edges of a look with a select mode. Each edge has a colour at each end, so in vertex mode it fades from a selected corner to one that is not.
- `web/src/lib/canShow.ts` says whether the build has every shape and group the picture names: the step, the ghost, the highlight, the step to compare with, and the animation and the faces of the open part. If not, the viewer says that the model could not be shown. Drawing a missing name throws inside an effect, which takes the whole page down, so check anything new that the viewer draws from a lesson there too.
- `web/src/lib/timeline.ts` turns a part's `make` into a timeline of actions, each with the frame it starts and ends with. It also says which action a time falls in and how the main action repeats. All of it is pure.
- `usePlayer.ts` plays a timeline. `LessonView` holds the player and hands it to the viewer and the card. React renders again only when the status or the action changes. The picture and the bar (`ScrubBar.tsx`) follow the time through `subscribe`. `KeyCaps.tsx` shows the keys.
- While an animation plays, the camera follows it through `Stage.turn`, so dragging the bar back turns the camera back. If the learner turns the model, their angle stays until the next action that changes the view.
- With reduced motion an animation waits for Play, does not repeat, and the camera jumps.
- The camera fits the largest shape of the lesson, so the picture does not jump between steps. The left padding of the scene's element (`.tools-room` in `globals.css`) is room for the tools, which the model stays out of. Change it with the number of tools.
- `PointingCard.tsx` keeps the open part's card inside the picture, with a line to the part. While the animation is part way the card is small: the part, the action on screen and Close. `placeClear` in `web/src/lib/cardPlace.ts` picks its place for each action, off the faces, edges and vertices that are selected and the edges that move (`Stage.boxes`) and off the rest of the model. While the camera moves by itself, it counts with where the camera will stop. The card then stays put unless turning the model would make it cover a change. At the start and the end the whole card shows, and `placeCard` puts it on the side away from the part.
- `PieMenu.tsx` is the round menu of a part, laid out by `web/src/lib/pie.ts`. `useHold.ts` opens it.
- Compare draws the scene twice with one camera, each time on one side of a line: left the step before, right this step (`Stage.setCompare`). The stage holds two models from `createModel` for this, each with its own look, selection and buffers, so a half shows its own step's selection. They share the build, the ghost and Wire. `CompareHandle.tsx` is the line. `frameBefore` says what to compare with. It is null when both halves would look the same: when only the view changed, or edge mode became face mode or the other way round with nothing selected.
- Orange `#ff9a2e` means selected and blue `#4772b3` the control that is on.

## The lesson list

`/learn` lists the whole course: `web/src/components/LessonList.tsx` shows the levels, each with its lessons under it.

- `web/src/lib/course.ts` holds the eight levels (`LEVELS`) and is pure: `groupByLevel` puts the lessons under them, `nextLesson` is the first one that is not passed, and `countPassed` counts. The Continue button on the home page uses `nextLesson` too.
- A level without lessons is listed and says so. A lesson whose `level` is not in `LEVELS` would not be listed, so a test checks the real lessons.
- Nothing is locked. The next lesson is the blue row.
- `usePassed.ts` reads the passed lessons in the browser. Until then no row says whether it is passed.
- The page gets `LESSON_ROWS` from `lessons.ts`, only what a row shows, so the full lessons are not sent for it.

## The free resources page

`/resources` lists free things on other sites. It is static: the entries are in `web/src/lib/resources.ts`, in the groups of `RESOURCE_GROUPS`, and the page only draws them.

- Add an entry only after reading, on its own site, the words that make it free. `terms` says what "free" means there and no more than was read. Leave out free trials, and sites where a beginner can't tell the free part from the paid part.
- Link to the official page, without tracking codes. A test fails on a link that is listed twice, is not https or has a query, on an empty text and on an empty group.
- Prefer the 5.2 address of a manual page. Default keys and Glossary go to the newest manual, because their 5.2 addresses could not be checked.
- Nothing checks that the links still work. Open them now and then.

## The lesson page

The page is as tall as the window and does not scroll. `LessonView.tsx` holds the state (step, open part, exercise view, tab, sheet height, player) and hands it to the pieces in `web/src/components/lesson/`.

- `useArrangement.ts` picks one of three arrangements. `wide` (from 1024 px): the picture with the step timeline and the hint line under it, and a side panel of 400 px. `sheet`: the picture, and under it a sheet with three heights. `beside`: a phone on its side, less than 480 px high, with the panel beside the picture.
- The sizes come from CSS (`lg:` and `beside:`), so the server's page already has the right frame. The controls that differ (`StepTimeline`, or the handle and `StepNav`) are added when the page is hydrated. Only one set is ever in the page, and the viewer is the same element in every arrangement, so a resize does not restart it.
- `SidePanel.tsx` is the three tabs, in the side panel and in the sheet. All three stay in the page and only the chosen one shows. Each scrolls on its own.
- `web/src/lib/sheet.ts` has the heights of the sheet and where it settles. They are measured against the space between the top bar and the tab bar. `web/src/lib/rove.ts` has the arrow keys of the tabs and the tree.
- `Outliner.tsx` is the tree of parts.
- The open part's card (`PartCard.tsx`) floats in the picture in the `wide` arrangement, and opening a part leaves the tab alone there. In the other two, and while there is no picture, it is in the Parts tab. That tab opens with the part, and also when a card moves there because the window changed.

What each tap does:

| Tap | What happens |
| --- | --- |
| A dot, or the model near a part | Opens the part's card and plays how it is made. Again on the open part's dot plays it from the start, or closes a part that has nothing to play |
| A row in the Parts tab | Opens the card, shows the part in orange and waits. The row's play button plays it |
| Press and hold, or right-click, on a dot | Opens the round menu: Watch it made, Go to its step, Look from below or above, Close. Shift + F10 and the Menu key do the same on a dot with the focus |
| Empty space, or Esc | Closes the card. With the round menu open, Esc closes only the menu |
| Compare | Splits the picture into before and after this step. It stays on while the steps have something to compare. Opening a part switches it off. When it can't be used, a tap says why in the hint line |

None of these moves the learner to another step, except Go to its step and the card's Go to step button.

- The tab and the sheet's height are not remembered after the page closes.

## Rules worth knowing

- `ground_contacts` counts the separate places an object rests on. The floor is the object's own lowest point, not the grid, so a table that was moved or lifted still passes. Its text must not promise more than that.
- `top_coverage` looks at the faces that point up and measures how much of their area lies at the object's highest level. It passes when that share is `at_most` or less, with a slack of 0.1%. A flat table is 100%, the bench 12.5%. In 2-03 the limit is 0.2, because pulling up both long edges gives exactly 25%. Don't set a limit that a likely mistake lands on.
- `top_parts` counts the separate parts at the object's highest level, the opposite of `ground_contacts`. With `min_height`, the parts must also rise that far above the next level that faces up.
- `top_parts_even` checks that those parts are equally wide with equal gaps. It needs the widths too: cuts that were made together and then slid keep equal gaps, and only the first and last part show it. With `both_ends`, the row must start and end where the object does. That catches one cut too many, which leaves equal widths and gaps and a flat end.
- All four ignore vertices that belong to no face.
- `sunken_panels` counts flat areas with a wall rising from every edge, on any side of the object. Joined faces in one plane are one panel, so three faces inset as one region count as 1. It judges what can be seen: points in the same place count as one and faces without area are ignored, so a cancelled extrude changes nothing.
- `panel_depth` measures how high those walls climb, in world space. In 2-04 the limit is 0.06 with a tolerance of 0.01, so the practice door's 0.04 fails.
- `no_crossed_faces` finds faces whose edges cross, as an inset that is too wide makes.
- When the two panel rules can't measure a shape reliably (crossed faces, walls on top of each other, a panel through the back), they say so with advice that is safe in every case. They never give a number the learner can't see on the model.
- Load starter file never changes or removes the learner's objects. It warns when another visible mesh overlaps the new object, as the cube in a new Blender file does.

## What the browser remembers

Everything is in `localStorage`. Missing, corrupt or blocked storage reads as empty.

| Key | Value |
| --- | --- |
| `blearn:progress:v1` | Passed lessons, by lesson id |
| `blearn:srs:v1` | The review deck, by card |
| `blearn:step:v1` | The step each lesson was left on, by lesson id. Opening the finished model or the exercise view with its button removes the entry. Looking at a part on another model does not. A step id the lesson no longer has is ignored |

## Result link

The extension opens `<siteUrl>/r#v1.<base64url>`. The last part is the unpadded base64url of this JSON in UTF-8:

```json
{"v":1,"lesson":"2-03-extrude","passed":4,"total":5,"checks":[1,1,1,0,1],"ext":"0.1.0","blender":"5.3.1","at":1766563200}
```

- `checks` has one 0 or 1 per lesson check, in lesson order.
- `at` is in Unix seconds.
- The part after `#` stays in the browser and never reaches a server.

`contract/result-link.vector.json` holds one payload and its fragment. The Python encoder and the TypeScript decoder are both tested against it.
