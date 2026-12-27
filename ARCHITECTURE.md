# Architecture

## One lesson file feeds both sides

The lesson file is the center of the project. Four parts connect to it or to each other:

- **Lesson file** (`lessons/<id>.json`) holds the steps, hotspots, exercise, hints, cards and checks.
- **Solution script** (`solutions/<id>.py`) builds the correct model in Blender, proves the checks can be passed, and exports the 3D model as shapes the site can draw.
- **Website** (`web/`) shows the lesson and its 3D models, and saves progress in the browser.
- **Blender extension** (`extension/blearn/`) loads the starter file, checks the scene offline, says what to fix and shows where.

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
- `key` and `menu` are optional on steps and hotspots. In `key`, `Ctrl + A` is keys held together and `Tab, 3` is keys pressed one after the other.
- `steps[].mode` is required: `"object"`, `"edit"`, `"paint"` (Texture Paint), `"sculpt"` (Sculpt Mode) or `"draw"` (Draw Mode of Grease Pencil), the mode Blender is in when the step is done. The viewer draws an Object Mode step with the orange outline of a selected object, and an Edit Mode step with points on the corners. A step in Texture Paint, Sculpt Mode or Draw Mode has neither, and no `select`.
- `steps[].select` is an optional list of groups from `build.json`, shown selected. On Edit Mode steps, and on Object Mode steps of a build that names its objects (see Several objects). An empty list is the same as none.
- `steps[].selectMode` is optional: `"vertex"`, `"edge"` or `"face"`, what a click selects at the end of the step. Only on Edit Mode steps. If one step or action of a lesson has it, every Edit Mode step must have it, and in every part the first action in Edit Mode. Vertex mode shows the points on the corners, and edge and face mode don't. Without it the step has the points and can only select groups of faces.
- What `select` can name depends on the select mode: in face mode groups of faces, in edge mode also groups of edges, in vertex mode groups of any kind. As in Blender, a face also turns orange when all its edges (edge mode) or corners (vertex mode) are selected.
- `hotspots[].faces` is an optional list of face groups: the faces that are this part. They turn orange while the part is open, if it has no `make`. In a build that names its objects they turn lighter instead, and the line stays round the selected objects: there orange would say that the part is selected (`marksParts` in `web/src/lib/objects.ts`). Leave it out for a part that is not made of faces, such as the place where two meet.
- `hotspots[].step` is optional. When present, it must equal a `steps[].id`.
- `hotspots[].from` is optional: the id of a step in Object Mode. The animation of `make` then starts with the shape and the selection of that step. Without it, it starts with those of the first step, with nothing selected. Used in 2-08, where the first step also shows the drum that the second one deletes.
- `hotspots[].models` is an optional list of the shapes the hotspot is true for. Each one must be the goal model, a step's model, or the shape that a part's `make` ends with. That picture stays until the part is closed, so give it numbers too. Without it, the hotspot belongs to the goal model only.
- A step shows every hotspot that is true for its model. The ones whose `step` is that step stand out. Give every step's model at least one hotspot, unless it draws nothing (step 10 of 1-01).
- `hotspots[].at` is a point in Blender world coordinates (Z up, meters). It must lie on every model in `models`. The solution script checks this.
- `hotspots[].also` is an optional list of extra pick points in the same coordinates. They get no dot. A click on the model selects the hotspot whose `at` or `also` point is nearest, up to 0.5 m away, so spread enough points that every part of the model answers a click.
- `hotspots[].make` is an optional list of 1 to 5 short actions that make the part, complete on their own and true on every model in `models`. Tapping the part plays them: its text area shows one action at a time, with its keys. At the end it shows `how` under "Why it works", so that should only give the reason in a sentence or two. Leave it out for a part the learner does not make, such as the starter slab.
- An action has `text`, and optionally `keys` (the labels of the key caps), `model` (a shape), `mode`, `selectMode`, `select` (groups), `together`, `view` (`"above"`, `"below"`, `"front"`, `"right"`, `"top"` or `"bottom"`), `seconds` (1.6 without it, 2.4 for the main one) and `main`. Exactly one action has `main: true`: the one that repeats at the end. A step can have `seconds` too, when what it changes needs more than 1.6. `model`, `mode`, `selectMode`, `select` and `view` say how things are when the action ends, and what is left out stays as it was. The first action starts from the first step's shape in Object Mode, seen from above, with no select mode and nothing selected. An empty `select` clears the selection. When only `selectMode` changes, the selection keeps what the new mode can hold, as in Blender: an edge loop is gone in face mode, and stays gone when a later action goes back to edge mode. The parts that `select` adds turn orange one after another, as with Shift + Click. With `together: true` they do so all at once, as an edge loop does with Alt + Click. It needs a `selectMode` and a `select` that is not empty. What a selection kept is worked out on the shape on screen, so in an action that changes `model`, give `select` again if the selection has been through a mode switch. Give the mode key and the click an action each, because together the old and the new selection blend. Five actions then have no room for all three modes after Tab, so split such a part in two. Each starts again with Tab. Shapes may only change to one that has more parts, because the arrows and the ghost show what grows.
- `steps[].view` is optional. `"below"` starts the camera under the model. `"front"`, `"right"`, `"top"` and `"bottom"` look straight at that side, as Numpad 1, 3, 7 and Ctrl + Numpad 7 do in Blender, and are flat as there: far things are not drawn smaller. Without it the camera starts above. Every step starts from its own view, and the reset button goes back to it.
- `steps[].turn` and `steps[].pan` are optional: how far the learner has turned the view (degrees, only without a `view`) and slid the picture (right and up, in heights of the picture). The step plays that movement. Used in 1-01, where orbiting and panning are what the step teaches.
- `steps[].closeup` is an optional list of groups of faces from `build.json`. The camera then fits only those, as they are in the step's `model`, and not the whole lesson. Use it where the step is about something small: in 2-07 the grip of a sword that is three times as long in the end. What lies outside can be cut off, its number too. Every step starts without one. An action of a part can have it as well. There it stays for the actions after it, and an empty list goes back to the whole lesson. In the first action it also holds for how the part starts, so a part of a step with a `closeup` needs one there.
- `steps[].inwards` is an optional list of groups of faces that look inwards. They are red in the step, as with Face Orientation in Blender (`face_back` of its theme). In an action of `make` it stays until an action gives another list, and an empty one takes the red away. The lesson says which faces these are, because the faces in `build.json` all look outwards. Used in 2-10.
- In a check, every key other than `rule`, `label` and `hint` is passed to the rule as a keyword argument. `label` is required and `hint` is optional, but give every check one: the result page has nothing else to show.
- The hint of a failed check is left out when its object (`name`, or one of `names`) is missing or not a mesh, except for `object_exists`. The rule could not look at anything, so its advice would be wrong.
- The exercise asks for a different model from the one the steps build, and the finished follow-along model must fail its checks. Otherwise copying the steps would pass. The solution script asserts this for every lesson. A project is the exception: see The project of level 1.
- `exerciseModel` is optional: the shape of what the exercise asks for. Your turn then shows it in the viewer, without numbers.
- `hints` has exactly 3 entries, for the exercise: the idea, the method, then nearly the answer.
- `selfCheck` is optional and has 4 or 5 yes/no questions about how the exercise looks, which no check can measure: `{ "ask": "…?", "fix": "what to do after a No" }`. The site shows them under the hints (`SelfCheck.tsx`). The learner pastes or picks a picture of their own work and sees it beside the model of the lesson. The picture stays in the browser, and the answers are not kept.
- `tickList` is optional and has 3 to 8 things that the learner must see in Unity, where the extension cannot look: `{ "see": "It stands on the ground.", "fix": "what to do when not" }`. The site shows them under the hints (`TickList.tsx`) and remembers the ticks in the browser, by their text. They do not count for passing the lesson.
- `starter` is a file name inside `lessons/assets/<id>/`.
- `text` of a step and `exercise` can have line breaks. Each line is a paragraph, and lines that begin with `- ` are a list. In a step, use a list for several values or moves that belong to one thing, such as one pose. In `exercise`, put what must be true in the list, one thing a line. How to load the starter and how to check stands on the page of every lesson, so leave it out.
- `exerciseContinues: true` says that the exercise goes on in the file of the steps, on a model that came with the starter. Your turn then says not to load the starter again, because a second one gets names such as `Crate.001`, which the checks don't look at. Leave it out when the exercise starts in a new file. The extension ignores it.
- `exerciseFromNothing: true` says that the exercise starts from an empty file, in a lesson whose steps have a starter. Your turn then doesn't mention the starter.

## Table and bench geometry for 2-03

Blender coordinates, in meters:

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

Blender coordinates, in meters:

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

## Crate geometry for 1-02

Blender coordinates, in meters:

- The starter has three meshes of 1 m each way: `Blue Crate` at the middle of the grid, `Red Crate` at y = -2 and `Yellow Crate` at y = 2. In Blender's first view the red one is on the left and nearest, and the yellow one on the right.
- The origin of a crate is in the middle of its underside, so it stays standing when it is resized.
- Each side has a board that lies 0.04 deep in a frame of 0.1. The top and the underside are flat.
- Each crate has one material in its color: Base Color of a Principled BSDF, and the same color under Viewport Display, which is what Solid view shows in a new file. The solution script proves both. `build.json` has those colors as `paints` for every shape, read from the materials with `paint_of`, so the picture shows a blue, a red and a yellow crate.
- `build.json` has one group of faces for each crate (`blue`, `red`, `yellow`), and every shape has all three crates. The three groups are its `objects`, so a step outlines only the crates that are selected then. After Load starter file all three are, and the blue one is the active one. `loose` is the yellow crate while it follows the mouse, and `red_dragged` and `red_placed` are the red crate moved alone, for the part that shows it.
- The steps end with `stack`, and the exercise asks for `pile`.

## House and boxes for 1-01

Blender coordinates, in meters:

- The starter has five meshes: `House` at the middle of the grid, and `Box A` to `Box D`, 0.6 m each way, round it. Box A stands in front of the door and box D behind the house.
- The sides of the house differ. The door is on the front (-Y) and the window on the right side (+X). The ridge of the roof runs along X, so the roof is a triangle from the right. The chimney is the highest point.
- Box D has a white cross on its back (+Y). `build.json` has the shape `yard`, without the cross, because finding it in Blender is the exercise. The shape `cube` is the gray cube of a new file, for the steps before Load starter file, and in `empty` it is deleted and nothing is drawn. The five objects and the cube are its `objects`.
- After Load starter file the lesson changes nothing in the scene. Its steps then differ only in `select` and in where the camera is: `view`, `turn`, `pan` and `closeup`. Its front, right and top views are flat, and turning one brings the perspective back, as in Blender.
- The solution script runs Blender's own view operators in the 3D viewport that Blender has without a window. A drag and the mouse wheel do not run there, and Quad View crashes there.
## Crates and barrels for 1-04

- The starter has six meshes on the grid: `Red Crate`, `Blue Crate` and `Yellow Crate`, the crate of 1-02, and `Red Barrel`, `Blue Barrel` and `Yellow Barrel`, the barrel of 1-03. They stand mixed up, so that neither the kinds nor the colors are together. Each has a material with its color.
- Load starter file puts them in the active collection. In a new file that is `Collection`.
- `build.json` has one group of faces for each object, all six as its `objects`, and a paint with its color for each (see Paints). `yard` is all six. `barrels_only` has the crates folded to the point they stand on, for the steps in which their collection is hidden.
- A collection changes the Outliner and not the model, and the viewer does not draw the Outliner. So the steps about its lines are told in words, and the picture shows which objects are selected and which are hidden.
- The steps sort by kind, into `Crates` and `Barrels`. The exercise sorts by color, into `Red`, `Blue` and `Yellow`.
- Blender has no window when the solution script runs, and most of the Outliner's operators need its drawn lines. New Collection runs there. A drag, the eye, the tick box and Select Objects are done on the data, and the script prints that list.
## The project of level 1, 1-06

- A project teaches nothing new. Its steps are the plan of the exercise itself, one screen for each stage, with what to measure and the lesson to go back to, and not every key. The keys are in the parts: a tap on a number plays how that object is made. So the finished steps pass the checks, and the solution script proves that no earlier step does. In 1-06 the step before the last fails only the check that the file is saved.
- There is no starter file. The gray cube of a new file, 2 m wide, becomes the `Big Crate`.
- The Big Crate is 1.5 m, with its middle at (0, 0, 0.75). The `Crate` is 1 m, at (1.25, 0, 0.5). The `Small Crate` is 0.5 m, at (1.25, 0, 1.25) and turned 30 degrees. `Barrel 1` and `Barrel 2`, the barrel of 1-03, are at (-0.4, -1.15, 0.5) and (0.4, -1.15, 0.5), and the `Top Barrel` is at (0, 0, 2).
- `build.json` has one group of faces for each object, all six as its `objects`. An object that is not made yet is folded to a point at the object it is copied from, or where it will stand. The objects are gray, because no lesson before this one gives an object a material.
- For each wrong stack the solution script does what the hint of the first failed check says, and checks again, until all pass. A change to a hint needs the same change in `follow_hint`.

## Board, bookshelf and wall geometry for 2-05

Blender coordinates, in meters:

- The starter is a mesh named `Board`: a box from x -0.7 to 0.7, y -0.1 to 0.1 and z 0 to 0.9, with six faces.
- The bookshelf has 8 cuts, one at every 0.1 of height. Strips 1, 5 and 9 of the front are extruded 0.3 forward.
- The wall of the exercise has 6 cuts, one at every 0.2 of width. Strips 1, 3, 5 and 7 of the top are extruded 0.2 up.
- `build.json` holds the shapes `board`, `strips`, `bookshelf` and `wall`. Its mesh has both sets of cuts. A cut that a shape does not have is folded onto the nearest end of the board, so the strip in the middle is the whole face and does not move. Use an even number of cuts for this.
- Loop cut runs in background mode only with a 3D viewport in the context. See `in_viewport` in the solution script.
- The group of edges `cut_lines` is the eight new lines. More than one cut turns edge select on while the lines slide, and the click that ends the slide goes back to vertex select, where the cut started. A cut that starts in face select ends in edge select. Without a window the last part does not happen, so no script can prove step 8. It was seen in a window of Blender 4.0.2 with real mouse clicks: 3 cuts through a cube left 12 points, 20 edges and 8 faces selected in vertex select.
- The lowest and the highest strip have groups of their own on each side (`outer_fronts`, `back_rims`, `end_rims`), because the cut does not leave them selected.

## Brazier and crate for 3-01

- The starter has two meshes without a material: `Brazier` at the origin, 1.1 m high, and `Crate`, 0.8 m wide, beside it at x 0.9 and y 0.9.
- `build.json` holds one mesh with both. The shapes `bare`, `painted`, `metal`, `iron`, `clouds`, `ramp`, `dark`, `patches`, `rust`, `fine` and `brazier` are all the brazier, with the crate folded to a point. They only differ in name and in their paint (see Paints): each is a stage of the material, with its own parts. `STAGES` in the solution script names the step that starts each one, and the script reads each paint from the material at that step. `crate` is the crate alone, as wood.
- There is no node diagram yet.
- The solution script presses New with Blender's own operator, follows the steps on the real node tree and proves the Add menu paths, the socket names and the Shading workspace against the Blender it runs in.

## Files and pictures for 1-05

Saving changes nothing in the model, so lesson 1-05 changes a small pile between its saves:

- The steps use Blender's own new file. The cube is the first crate, a copy stands on it (`Cube.001`), a cylinder is the barrel at x 3, and a third crate (`Cube.002`) is the work that is not saved when Blender closes.
- `build.json` holds the shapes `one`, `two`, `three`, `broken` (the upper crate deleted), `tall` and `tower` (the exercise). Each picture is the scene in the file that its step talks about. Step 9 shows what is in `crates.blend1` and step 22 what is in `crates2.blend`, and their texts say so.
- What the Blender File View window and the title bar show is only said in words. There are no pictures of Blender's interface.
- The solution script saves and opens real files in a new folder inside the temporary folder, and checks after each step which files are there and which objects each holds. It removes the folder at the end. It never calls File > Recover.
- Blender clears "has unsaved changes" (`bpy.data.is_dirty`) when a window handles the news of a save or of an opened file. Without a window every file with a name says it has changes. So the solution script and `extension/tests/test_file_rules.py` run the checks with a context that carries that one flag, and no script can prove that Ctrl + S clears it. A person has to.
## Crate, box and hammer for 3-02

- The starter has `Crate` at the origin, 0.8 m wide with two raised bands, `Box`, 0.45 m wide, at x 0.8, and `Hammer`, 0.96 m high, at x -1. The crate and the box share the material `Wood`. The box has a second slot, `Old paint`, that no face uses. The hammer has no material.
- The shape `gray` is the start, before Material Preview: the same models without paints. 3-06 has one too.
- The hammer is three parts that no edge joins: the head, the handle and a ring round the foot of the handle. So L selects one part.
- `build.json` holds one mesh with all three. The shapes `wooden`, `banded`, `dark` and `finished` are the crate and the box, and only differ in their paints, which are given for each group of faces. `hammer` is the hammer alone. The coordinates are those of the world, except that the hammer stands at the origin.
- `objects` names the crate and the box. The crate is four groups of faces, for its paints and its selections, so `objectGroups` lists them.

## Stand and bowl geometry for 2-10

Blender coordinates, in meters:

- The starter holds two meshes, `Broken stand` at the origin and `Broken bowl` at (1.1, 1.2, 0). Each is rings of corners round the Z axis: the stand has 6 corners in a ring and the bowl 8.
- Each has the same three faults: one part only lies against the rest (6 double points on the stand, 8 on the bowl), three wall faces look inwards, and one face has more than four corners (the top of the stand, the floor inside the bowl).
- `build.json` holds the shapes `broken`, `lid` (the top lifted 0.2), `stand`, `repaired` and `bowl`. The first three show both models of the starter, and from step 4 on a `closeup` looks at the stand. `repaired` (the goal) and `bowl` (the exercise) show one model alone, with the other folded to a point. They are a second scene (`apart`).
- The `corners_in_place` check of the lesson lists the 40 places of the bowl's corners. The solution script proves that they are the starter's.
- Steps 14 to 16 show the groups `inside_out` and `bowl_inside_out` in red with `inwards`, and step 17 only that of the bowl. Step 15 turns the view to the red face on the far side. The part "Faces that look inwards" shows it in orange when it is tapped.

## Section, fence, drum and column for 2-08

Blender coordinates, in meters:

- The starter holds two meshes. `Section` is one section of a fence: a box from x 0 to 0.5, y -0.1 to 0.1 and z 0 to 0.2, cut across at x = 0.15 and 0.35, without faces on its two ends. `Drum` stands behind where the fence grows, at x = 1.25 and y = 0.8: rings of six corners, 0.5 high, open at the top and the bottom.
- The steps delete the drum and build the fence from the section. The exercise deletes the section and stacks 4 drums into a column. The first step shows both models, in the shape `start`. The parts begin their animation at a later step, with `from`.
- Blender 5.2 has two Array modifiers. Add Modifier > Generate > Array adds the node group `Array` from `datafiles/assets/nodes/geometry_nodes_essentials.blend`, a Geometry Nodes modifier. Array (Legacy) is the older kind. The lesson teaches the first, and the rules accept both.
- Without a window Blender does not load its asset library, so the menu's operator can't find the group by its path there. The solution script and the tests link the group from the same file and give it to the same operator, `object.modifier_add_node_group`.
- A field of that modifier is read with `modifier.properties.inputs.<identifier>.value`. The identifier comes from the node group's interface, looked up by the name the panel shows (`_array_value` in `rules.py`).
- `build.json` holds the shapes `start`, `section`, `three`, `apart`, `metres`, `five`, `posts`, `applied`, `fence` and `column`. Every copy has its own vertices. A copy that a shape lacks is folded onto the middle line of the end it grows out of, and the fence or the column that a shape does not show onto one point.
## The brazier of the level 2 project, 2-11

A project teaches nothing new. Its steps are a plan: each is one stage, with its size, its tool and the lesson to go back to. Your turn asks for the same model, so unlike in a lesson the finished follow-along model passes. The solution script proves that every stage before it fails, and that braziers of other shapes pass.

- There is no starter. The brazier grows out of a cylinder with 8 sides, radius 0.35 and depth 0.08. It ends 0.96 m wide and 1.08 m high, with 94 faces.
- `build.json` has a shape for each stage: `disc`, `ring`, `stem`, `cone`, `cup`, `rim`, `hollow`, `cuts`, `knot`, `bevelled`, `floor` and `brazier`. `tube` and `pit` are halfway stages that only the parts show.
- An end with eight corners is three faces in the mesh. Before the cuts the middle one is all of it, and the other two are folded on its sides.
- The checks measure the shape and not how it was made: a foot, a slim stem and a hollow bowl, each in a range. They read the model as its modifiers show it (`modifiers: true` for the mesh rules), so half a brazier with a Mirror modifier passes like a whole one.
- `not_from_lesson` lists 16 corners of the brazier that lesson 3-01 hands out. The solution script proves that this one fails.
## Block, log and stone geometry for 2-09

Blender coordinates, in meters:

- The starter holds one mesh, `Block`: 1.2 long (X), 0.4 wide and 0.4 high, standing on the grid, with six faces and no modifier.
- The steps give it a Subdivision Surface modifier at level 2, shade it smooth and cut two lines round X, 0.06 from each end: first the one at +X, which faces the learner. The exercise asks for a `Stone`: the same block with two level lines, 0.05 under the top and 0.05 above the underside.
- `build.json` holds one mesh with two parts. The cage is the learner's mesh: the block with both lines, 16 points and 14 faces. The surface is what the modifier makes of that cage at level 2: 224 faces. A line that is not cut yet is folded onto the end it will lie close to, and the surface of that strip has no area. In `block` the whole surface is folded into one point. `stone` is the same mesh with X, Y and Z changed in a circle, so the lines run round Z.
- The shapes are `block`, `sub1`, `sub2`, `smooth`, `mid`, `one`, `second`, `log` and `stone`. The solution script takes each from the real object at that step and proves that the faces with area are exactly the ones Blender's modifier makes. `sub1` is level 1: each of Blender's 24 faces is drawn as four quarters that lie flat in it.
- The surface is in `byModifier` and the cage in `cage` for every shape but `block` (see Build data), and the shapes from `smooth` on are in `smooth`.
## Crate and barrel for 3-03

- The starter has two meshes without a UV map and without a seam: `Crate`, a plain box of 0.8 m on the floor at the origin, and `Barrel` at (1.0, 0.9, 0), four rings of 12 corners with one face at each end.
- The crate is cut along all its seams in `build.json`, so a corner is there once for each island it is on. Closed, the copies lie in one place and look like one corner.
- Unwrap never moves a corner of a model, so the crate is closed in every step, as in Blender, and its map is in the UV Editor beside it. Only while Unwrap plays in step 15 it folds open and closes again: `between` leads from `marked` over `open_1` to `open_8` to `flat` and back to `unwrapped`. `flat` is the UV map that Unwrap made, as a square of 1.4 m on the floor: U runs along X and V along Y. `open_1` to `open_8` turn each face about the edge it hangs on. `uvs` has the map of one piece as `cross` and that of two as `islands`. `tested` is the crate with the Color Grid picture on it (see Paints), 256 pixels each way so that its letters can be read. That picture is most of the file. The barrel is in the scene of the exercise (`apart`), so the crate is large in the steps.
- The rules `uv_map`, `uv_seams`, `uv_area`, `uv_stretch`, `uv_no_overlap` and `uv_inside` judge the active UV map. `uv_seams` counts the pieces from the map itself and compares them with the seams, so a map from Smart UV Project fails. The limit of `uv_stretch` was found by unwrapping barrels with good and bad seams. See its docstring.

## Wall and crate for 3-04

- The starter has `Wall`, a box of 2 by 0.3 by 1 m, and `Crate`, a cube of 0.8 m, both without a material and without a UV map. The learner downloads `bricks.png` and `crate.png` from the steps.
- `image_on_color` knows a picture by its mean colors in 4 by 4 parts and never by the name of its file, because a browser changes that. `uv_whole_picture` wants the whole picture once on every face.

## Shield and banner for 3-05

- The starter has `Shield`, with loose parts for the board, the rim and the boss, and `Banner`, a flat cloth. Both have a UV map.
- Blender can't draw a stroke without a window. `Canvas` in `solutions/painting.py` finds the place on the model of every point of the picture and colors the points a brush would reach. Slots, the mask and saving are Blender's own operators.
- `painted_colors` reads the picture where the faces lie, spread evenly over the surface, and groups colors that look alike. `image_own` says when another object uses the same picture (a copy of the object itself may), and `image_kept` when it is not packed, has no file or was changed after that. `size` on `image_own` is the least number of pixels on each side, and `packed` on `image_kept` asks for a picture inside the file. All picture rules read the UV map that a render uses, not the one that was clicked last.

## Stool and milestone for 3-06

- The starter has `Stool` and `Milestone`, each with a UV map without overlaps and a material of nodes. The solution script bakes both with Cycles, with the settings of the lesson.
- `baked_colors` compares the picture with the bake of the solution script, only where the faces lie. So the size of the picture and its empty parts make no difference. When the stone changes, the script prints the new colors for the lesson.

## Doors and stones for 3-07

- The starter has `Door high`, `Door low`, `Stone high` and `Stone low`. `solutions/relief.py` builds them: a detailed model without a UV map, and a plain box with 6 faces and a UV map. The box is 3 mm smaller on every side, so it lies hidden inside the other one. The details stand out by 4 cm, and the lesson sets Extrusion to 5 cm.
- The bakes are real. The solution script does every step in Blender's own new file and compares what is selected after each one.
- `normal_map` follows the wires from Normal back to the picture: Normal Map node, Tangent Space, Strength, and Non-Color on the picture.
- `baked_normals` compares the picture at given points of the model with the bake of the solution script. A mean over a part of the picture would not do, because the two sides of a bump cancel out. `box` moves the points along when the transforms were applied. `normal_places` gives the points with their colors, and the script prints them when the stone changes.
- `image_own` and `image_kept` look at the normal map with `use: "normal"`.
- Seen in 5.2.6: a change of Color Space throws away a baked picture that is not saved. So the lesson sets Non-Color before the bake.
- The detailed models are `clay` in the shapes `gray` and `iron`, so they have no lines there. The shape `faces` is the same door with its lines, for the step in Edit Mode.

## The brazier and the crate of the level 3 project, 3-08

- Both are the models of lesson 3-01, read from its starter file. As in the other projects the finished plan passes, and the solution script proves that no stage before the last one does.
- `build.json` has both models in every shape, as its `objects`. The shapes lie in the same place and differ in their seams and paints. A stage of the crate keeps the finished brazier beside it.
- `plan` in the solution script does every step and names the workspace it ends in. After each one the script compares the shape, the mode, the seams, the selection, the UV Editor and the nodes. It also reads from a new file which view each workspace has. UV Editing and Layout are in Solid view, so a step there shows a shape without paints, until Layout gets Material Preview. Texture Paint shows the picture without the metal (`iron`, `painted`), and Material Preview shows both (`metal`).
- The brazier needs a ring of seams wherever its shape changes direction. Alt + Click does not go round its underside or the floor of its bowl, because three faces meet in the corners there. The plan uses Boundary of Selected for these two.
- Only half of the upright lines end at the floor of the bowl. The others run on across the floor and the underside and come back on the other side, which cuts every band in two. That gives 14 pieces instead of 7. The brazier of lesson 2-11 has more bends and gets 13 pieces with a good line, so the limit of 20 can't tell the two apart. `whole_ends` of `uv_seams` does: no flat end without a hole may be cut into pieces of its own. The solution script proves it with all eight lines on both braziers.
- Frame Selected does nothing in Edit Mode while nothing is selected. So the plan presses A before the numpad key.

## Light, camera and render: level 4

- The viewer has one light of its own, so it can't show what a lamp does. Each step of level 4 shows a picture that Blender rendered (`render`, see Renders below), and the 3D model shows where the lamps and the camera stand.
- `solutions/studio.py` is shared by these lessons: the brazier with plain colors, the backdrop, the crates, the lamps as 4-01 leaves them, the renders, and the small models of a lamp and a camera for the viewer (`export_studio`). `write_lesson_files` is the main part of each script, and `Proofs` checks that exactly the named checks fail. `--no-renders` keeps the pictures that are there, which makes a run take seconds in place of minutes.
- A starter can hold lights and a camera. A file without a scene has no active camera, so Load starter makes the camera of the starter the active one. The world, the engine and the size of the picture are not in a starter. The steps set them.
- The rules measure the light that arrives at the middle of the model, in watts for each square meter, not Power. So a lamp that is close and weak counts as much as one that is far and strong. Measured with Cycles in 5.2.6: a point or spot light gives P / (4 pi^2 d^2), an area light 4 times that in front of it, and a sun its Strength / pi. `light_weaker` compares two lamps in this way.
- A new camera is turned like the 3D view, and the first one becomes the active camera at once. Both happen only with a 3D view in the context, so `new_camera` of 4-02 adds it inside `facts.in_viewport()`. A new lamp or mesh is not turned.
- Left, right, in front and behind are as the active camera sees them (`light_from`). `around` is the angle between the camera and the lamp, seen from above: 0 is at the camera and 180 is right behind the model. `raised` is the angle over the middle of the model. For a sun only its direction counts, wherever it stands.
- `light_tone` counts Temperature and Color together. `only_lights` also wants a dark world.
- `camera_frames` projects the corners of the evaluated mesh into the picture. `camera_clear` sends a line from the camera to each face that is turned to it, and lets a quarter of them be hidden.
- `picture_saved` looks for a `.png` of the right size in the folder of the open file and reads only its first 26 bytes. It can't tell what is on the picture.
- The props of 4-04 are those that `3-08-textured-props.py` finishes. The script imports that file, and packs both pictures into the starter.

## Sculpting: level 5

- A script has no mouse, and Blender can't draw a brush stroke without a window. `solutions/sculpting.py` has strokes of its own (`Clay`): Grab, Draw (also pressed in), Inflate and Smooth, with a radius, a soft edge and Symmetry on X. They move the points as Blender's brushes do, but not by the same numbers. So the shapes prove the checks and the pictures, not how a brush feels. That needs a person with Blender open.
- `add_ball` makes the clay of the starter: a ball of even squares, with no poles where the faces get thin.
- `relief` looks for a bump or a dent. It sends lines at a place on the model from the front, the back or a side, and compares how far the surface lies there with the places round it. All its sizes are shares of the height of the model, and it measures from the origin, which is where Symmetry has its mirror. A plain ball has a small bump everywhere and no dent anywhere.
- `symmetric` looks for the nearest surface at the mirrored place of each point, so the two sides need no equal faces. `proportion` compares two sizes of the object.
- `even_faces` measures the edges: the middle one of the sorted list must be short, and nine in ten at most twice as long. That is what Remesh leaves. `no_intersecting_faces` is not used for a remeshed skin. Seen in 5.2.6: Remesh itself leaves a few crossings of some millimeters where a crease is tight.
- Blender 5.2.6 without a window crashes on Remesh in Sculpt Mode, so `even_skin` runs the same operator in Object Mode.
- `Layers` in `sculpting.py` puts meshes with nothing in common in one build, such as the parts before Remesh and the skin after it. A shape folds the layers it doesn't have into one point. `between` has a stop where both are full size and one is just inside the other, so one grows and the other shrinks where nobody sees it.
- `parts_at` cuts the model level at a share of its height and counts what lies side by side, seen from the front: two legs, three with the arms, one head. It also measures the widest of them. So a check can ask for the form of a body without asking how it is built. When the parts are there but hide each other from the front, the message says that the model looks to the side.
- `relief`, `symmetric`, `proportion` and `parts_at` look at the mesh as the modifiers show it, so a Mirror modifier with Bisect counts as both sides.
- `solutions/replay.py` reads the keys and numbers out of the text of a lesson and runs them with Blender's own operators on the real object with its real modifiers. After each step it compares the shape, the mode, the select mode and the selection with the picture of that step. What the learner does with the mouse is given by the solution script. A box select and a click can't run without a window, so there the script picks the parts that the text names. 5-02 to 5-07 use it, and so do 2-01 to 2-10. In a list, a move can be short: `Press S, X, 0.8 and Enter`. There the text also gives the keys without a number, such as Tab, 3 and Ctrl + Z (`plain`). More than one line with Ctrl + R turns edge select on. In a window that ends with the slide when the cut started in vertex select (see 2-05), so the scripts of 5-05 to 5-07 press 1 after such a cut.
- `solutions/body.py` has the boxes of a human and a dwarf (5-03). The new cube is 2 m wide, so its shape is in `apart`. While the Mirror modifier has Bisect on, Blender cuts the parts in the middle in two. The page draws them whole, and the script compares without Bisect. Clipping stays off: `prove_clipping` shows that it would hold a new arm at the middle.
- The arm of 5-04 is taken from Blender: `follow` runs the steps, and the shapes are the points that the Shrinkwrap modifier shows. A circle has no faces, so the page draws it as a band of 4 mm. The steps are in vertex select, because in face select E makes no faces out of a ring; `by_hint` proves both.
- Retopology (5-04) has its own rules: `hugs` (each point is near the sculpt, and most of the sculpt is covered), `faces_off` (the faces look the way the sculpt under them does, because a tube with open ends has no outside of its own), `rings_between`, `only_quads` and `faces_between`. `tube_whole` allows an open ring at each end and no other hole.
- `solutions/hands.py` grows a hand out of one cube (5-05). Each point knows the point it grew from, so one finished mesh has all the earlier steps in it: a point that is not there yet lies on its parent. `replay.py` shows that the steps give the same points.
- `solutions/growing.py` does the same with Blender's real tools in Edit Mode, and `solutions/heads.py` makes the heads of 5-06 with it. After each tool it finds the point that a new point grew from by the edge between them. Do not trust a number that is stored on the points: Inset copies it from the wrong neighbor.
- `rings_round` counts the closed rings of faces round an eye or a mouth. In a plain grid there is none, so it finds out whether somebody made an inset there. `rings_round_one` also fails when each face of a row was inset alone.
- Rules about one part of a body are in `extension/blearn/body_rules.py`: arms on both sides of a trunk, feet that point to the back, and the chin of a face seen from the side. The feet only fail when they clearly point to the back.
- `solutions/fighter.py` has the body of the project (5-07) as a list of numbers, and level 6 can put bones into it. It is half a body: `growing.Grown(half=True)` gives the block an open side at X 0 and a Mirror modifier with Clipping, and then Blender's own Extrude makes no wall in the middle. `mark` keeps what is selected after a tool, so that a step shows exactly that in orange: `split_groups` gives the end of the arm or the leg its own group.
- `triangles_at_most` counts what a graphics card draws, with modifiers.
- No rule can tell whether a face is good. The checks say only that its parts are there.
- A sculpt has thousands of faces. The shapes are named in `clay` (see Build data), and a `build.json` of about 2000 faces and nine shapes has 420 kB, about 100 kB as it is sent.
- `web/src/components/viewport/model.ts` works out every frame of an animation again. It fills typed arrays for that. Measured in Node on the head of 5-01: 8 ms for a frame. `movedEdges` compares each edge with each line, so it first looks at the box round the line.

## Rigging: level 6

- A build with bones has `rig` in build.json: the names of the armature and of the body in Object Mode, and the groups of faces that are bones. A bone is a small mesh, as Blender draws it: a pyramid, a ball at its tip, and a ball at its root if it is not connected to its parent. `rig.roots` names the ball at the root of each bone: its own, or the one at the tip of the parent it is connected to. `rig.rootsIn` does so for a shape where a bone has another one than in the last shape. `solutions/rigging.py` makes them from the armature of each stage, and takes the body as its modifiers leave it. In each lesson of level 6, a `Walk` from `solutions/bones.py` then does all steps one after another on the starter file, with Blender's own operators and the numbers from the text. It selects as a click in Blender's source does (`click_bone` in `rigging.py`): a click selects one bone and makes it active, Shift + click adds one and makes it active, and A keeps the active one. The clicks it makes must be those that the text of the step says, in the same order. After each step it compares the mode, the selection, the panel, the colors of Weight Paint and the place of every point with what the page shows. It cannot prove what a click hits, brush strokes (the points get their weight directly), names and signs that Blender only draws in a window, and the handles that 6-06 leaves out of its pictures: 16 of 34 are drawn.
- `web/src/lib/rig.ts` splits such a build into the body and the bones. `rigged.ts` draws them with two copies of the same model code. The bones come last and get a small part of the depth in front of everything, so they lie over the body as with In Front in Blender. The controls of a Rigify rig are thin bars in the build, with a name that starts with `ctrl_`.
- With a rig, a step in Edit Mode or Pose Mode selects bones. A selected bone is orange in Edit Mode and blue in Pose Mode. The body has no lines. In `select`, a bone stands for its balls too, and the name of the rig for all bones. `withBalls` in `rig.ts` finds the balls as Blender does: in Edit Mode a connected bone colors the ball it shares with its parent, and in Pose Mode that ball keeps the color of the parent. Blender colors mostly the lines of a bone, and the page its faces too. In Pose Mode the page has one blue for the active bone and the others. Dashes show only bones that are still to be made, not bones that will be turned.
- `weights` in build.json says how much each point follows a bone, for a step in Weight Paint. The shader has Blender's colors, from blue to red.
- The rules are in `extension/blearn/rig_rules.py`, because `rules.py` is long. The checker loads both. A rule for bones gets the armature as `rig` and the mesh as `name`. Bones are read from `edit_bones` in Edit Mode, and always in the rest pose. A bone that was just made there has no pose yet, so a rule about the pose must ask `_bones_with_a_pose` first. The rig may stand anywhere: places are measured in the axes of the armature.
- `bones_in_place` finds a bone that was pulled off the place it had, such as a thigh beside the hips.
- `none_above_follow` finds points above the middle of a bone that follow the feet: a brush that slips off the boot paints the body behind it.
- `bones_posed` counts the turned bones, or with `bones` asks each of those. `bones_front_back` wants two bones, such as the feet, apart from front to back, whichever is in front.
- Blender does not number the points of the fighter the same way each time it is built. So `rigging.add_body` builds it once and copies it.

## Animation: level 7

- A clip is an animation that the viewer plays over and over. `clips` in build.json maps a name to `frames` (each a frame number and a shape), `keys` (the frames with a diamond), and optionally `end` and `curves`. The viewer blends between two shapes in a straight line. `solutions/animating.py` plays the scene in Blender, and keeps as many frames as it takes to stay within 6 mm.
- A loop has the same picture in its first and in its last frame. So the learner sets End one frame before the last keyframe, and `end` says the same to the viewer.
- `steps[].clip`, `goal.clip` and `exerciseClip` name a clip. It must start with the shape in `model`, because the numbers on the model are placed for that shape. While the clip plays, `anchor.ts` moves each number with the face it lies on. With `graph: true` the curves show in place of the diamonds, as in the Graph Editor.
- `steps[].timeline` is the Timeline when the step is done, or the Graph Editor in a step with `graph`. It has the `start` and the `end` of the scene, the `keys`, the `selected` ones and the `holds` (from a key to the next one, where Blender draws a bar). `frame` is where the playhead stands, and is left out in a step with a clip. The clip must play from the start to the end. `rows` is the list at the left: the Graph Editor always has it, and the Timeline only after View > Channels. `point` puts a blue ring round what the learner uses: a field, the `playhead`, the `view` menu, a diamond by its frame, or in a row the `arrow` or the `name`.
- The Timeline of a new file has one line without a name. It stands for all that is selected, and in Pose Mode and in Object Mode for the selected bones. So most steps have one line, and only the last two steps of 7-05 open the list.
- `Following` in `solutions/animating.py` proves the pictures. It loads the starter file, does each step with Blender's own operators, and compares `timeline_of()` with the step. Where Up Arrow stops must be the diamonds of the picture, the model of a step must be what stands at its playhead, and the curves must be those of the scene.
- Not proven, because Blender has no window there: the look of the Timeline, that a click hits a diamond (the script selects by frame), and that the lines of an object and of its action are open. The bars follow the rules in `keyframes_keylist.cc` of Blender's source. The zoom is the page's own: all steps of a lesson have the same frames (`layoutOf` in `web/src/lib/keyframes.ts`), only an End of 250 gets a picture of its own. The buttons beside play, the search field and the locks in the list are left out.
- `useClip.ts` plays a clip and `TimeStrip.tsx` draws the editor under the model. There is one strip for both: its playhead moves with the clip, and the learner can drag it. In a lesson with `timeline` it is as high on every screen. On a screen without `timeline` it has only the player and the keyframes of the clip. For a learner who asked for less motion it starts paused. While a part or the change of a step plays, the clip waits.
- `apart` in build.json lists the shapes of a second scene, such as the exercise. The camera gives each of the two scenes its own room, so a wide exercise does not make the lesson small.
- The clips of the fighter come from `solutions/acting.py`: poses at frames, as the learner sets them. `WALK`, `ATTACK` and `HIT` hold the numbers that 7-06, 7-07 and 7-08 type. `follow` reads the text of a step and does what it says with Blender's own operators, word for word, and `prove_steps` compares the result with the shape, the selection and the Timeline of the step. So a number in the text that does not lead to the picture fails the script. A key or a number that it can't read stops the script, and a clip on the page must have its keyframes where the steps made them. A move without a key or a number goes unseen. `rigging.export_rig` plays them and keeps the shapes that the viewer needs. In the goal and in the exercise, a clip shows without bones (`noBones` in `web/src/lib/frames.ts`).
- The rules are in `extension/blearn/animation_rules.py`. They read the curves of an action and never change the frame of the scene. Blender 5 keeps the curves in a slot of a layer (`strip.channelbag(slot)`), and `Action.fcurves` is gone. Rotation keyframes from before the Rotation Mode was changed stay in an action and do nothing, so the rules leave them out.
- `squash` can get `floor`, a frame where the object stands on the floor. Then it must stand there at its own frame too, so a flat pose in the air fails.

## Into Unity: level 8

- The rules are in `extension/blearn/fbx_rules.py`. They open the exported `.fbx` in the folder of the `.blend` with the parser of Blender's own FBX add-on (`io_scene_fbx.parse_fbx`), so they see what Unity gets. An `.fbx` is read once and kept until it changes. While there is no file, only `file_beside` gives advice. `fbx_holds` with `others` allows more objects, but never a camera or a light: Unity would get a second camera.
- `fbx_clips` also sees a clip that was changed after the export. The axes in the file are others, so it compares each pose of a bone with each other pose of the same bone: the angle and the distance between two poses are the same in both. Bones that a constraint moves, such as legs with IK, are left out, because their own keyframes do not say how they move. `fbx_same_size` compares how far each point is from the middle, so it sees a new shape in the same box.
- `pivot_below` is for an object that goes to a game: at the middle of the world, with its origin at the middle of its underside. `origin_below` asks only for the height of the origin, wherever the object is.
- What Blender writes with its first settings: each object has the scale 100 and is turned by -90 degrees round X. "FBX All" removes the first, "Apply Transform" the second. "Apply Transform" is not for a rig: Blender says so in its own text.
- `solutions/shipping.py` has the export settings of the lessons (`PROP`, `RIGGED`), a folder for real exports in the proofs, and `export` for the shapes of a scene with several objects. An object that is missing in a shape is folded to a point.
- A step in Unity has `mode: "unity"`. The site then shows the word Unity in place of the mode, and hides bones. Such a step has no `select`. The steps of 8-01 about Unity Hub come before anything is in Unity, so they keep Object Mode and the picture of Blender.
- `lessons/assets/8-04-fighter-in-unity/FighterMove.cs` is written by hand, so `write_lesson_files` never deletes a `.cs`. `solutions/unity/FighterMoveTest.cs` runs it with Mono and stand-ins for Unity's classes; the command is at its top. The solution script measures the walk and compares it with the speed in the script.
- `steps[].animator` is Unity's Animator window when the step is done (8-04). `AnimatorStrip.tsx` draws it under the model, and `web/src/lib/animator.ts` has its sizes. It has the `states` (the first one is the default state), the `arrows`, and the `parameters` once the tab Parameters is open. Entry, Any State, Exit and the arrow from Entry are always drawn. An arrow says `from`, `to`, `when` (the parameter in its condition), `is` (for a Bool) and `exit` (Has Exit Time). Those three are for the proof and for a screen reader, because Unity shows them only in the Inspector. `point` rings what the step makes or clicks. Where the boxes lie is the page's own.
  - It shares with the node picture the room under the model, one size for the whole lesson and the ring (`EditorStrip.tsx`).
  - The boxes keep Unity's colors, a little darker, also the orange of the default state. Everywhere else orange means "selected". But the learner looks for the orange box in Unity, and nothing in this lesson is selected in orange. What the learner uses is blue here, as a selected arrow is in Unity.
  - Steps 2 to 12 have it, so the model keeps its size from one to the next. It changes only where the window opens and where the work goes on in the scene. The clip of such a step plays without its bar, with a small button on the picture (`noBar`).
  - `solutions/animator.py` proves the pictures. `Controller` reads the text of each step and does what it says, and the picture must be what comes out, with the rings. The Inspector beside it must be that of the arrow. Then the last picture must have the states and the parameters that FighterMove.cs asks for, and each state must be reached and left as the script needs. A new way to say something in a step needs a pattern in `RULES`. FighterMoveTest.cs runs the real script on the arrows of the last picture.
- `steps[].panel` with the tab `Inspector` is Unity's Inspector. `of` is its top line. It has some rows more: `typed` (a field with text), `item` (a line of a list, `chosen` or not), `plus` (under a list), `xyz` (the three numbers of a line under Transform, which `assert_transforms` compares with the text), a second menu `is`, and `list` on the title of a list. The clips in it are compared with the exported file, and the numbers of the script with the script.
- Unity itself was never run for these lessons. The names in its windows come from Unity's manual, and so do the look of the Animator window, the order of the rows in the Inspector, and every `more`. That Has Exit Time is off for a new arrow from Any State is from Unity's C# source (`AddAnyStateTransition`).

## Geometry Nodes: 9-05

- The rules are in `extension/blearn/node_rules.py`. They look at what an object shows, with its instances, and not at its nodes, so another way to the same result passes. Only `nodes_modifier` asks for the modifier. The ground is the widest piece without an edge to the rest. Every other piece is a copy, whether it is an instance or real mesh after Realize Instances or Apply.
- How a copy is turned and how large it is comes from comparing its points with those of the model, in their order. So `scatter_varied` and `scatter_upright` only see copies that have as many points and triangles as the model. A copy smaller than 0.12 of the largest is refused as too small to see (`TINY`).
- The heights are measured against the triangles that Blender makes of the ground. A square that is not flat can be cut two ways, and Distribute Points on Faces uses Blender's cut. With the other one some tufts seem to float.
- A face counts for Selection as soon as one of its corners is in the vertex group. So the group `Grass` of the starter has no corner of the path.
- The FBX export leaves instances out without a word, and Apply without Realize Instances loses them too. `prove_facts` measures both in a real `.fbx`.
- `studio.py` and Blender's Recalculate Outside can't know the outside of an open sheet, so `sheet()` turns it up. The page and Unity show a face only from its front.
- What is in Blender's menus and where a node hangs at the mouse was checked by hand in the window, not by the script.

## Curves (9-03)

The site draws meshes only. `solutions/9-03-curves.py` shows a curve with what is already there:

- The line is a tube of 1.5 mm in `byModifier`. Its rings are Blender's own, from the evaluated curve with a very small Depth, and their middles are compared with the points of the line. With Depth it is the real bar, compared face by face with what Blender makes.
- The points and handles are thin faces in `cage`, so they show only in Edit Mode. A handle has a length only in the shapes in which Blender shows it, which is while its point is selected.
- `cageInFront: true` in `build.json` draws the lines and points of the cage over everything in Edit Mode, as Blender does with a curve. It has no effect in Object Mode.
- The panel pictures have `kind: "curve"` for the Data tab.

`extension/blearn/curve_rules.py` measures a curve as the mesh that Blender makes of it. So a curve, a path, the converted mesh and a modeled tube all pass.

## Ground (9-04)

`solutions/ground.py` builds the ground with the operators of the keys: `sheet`, `pick` (select points by X and Y) and `pull` (G, Z with proportional editing). `arena()` is the ground that the exercise asks for, 20 x 20 m, flat to 5 m from the middle and open at -Y. The project 9-08 stands on it.

- The falloff Random gives other heights each time. The script proves what Blender makes, and then keeps the heights that are already in `build.json`, so the file does not change with each run.
- The last shape is in `clay` and `smooth`, because lines on the squares would hide what Shade Smooth does.

`extension/blearn/ground_rules.py` measures from above, in the world: `ground_size`, `one_sheet`, `flat_middle`, `hills_round` (hills on three of the four sides, whichever they are), `way_in` (a search over cells of 0.5 m for a low way of the wanted width from the middle to the edge, nowhere steeper than 45 degrees) and `soft_slopes`.

## The kit of ruins: 9-01

- The steps make a wall of 2 x 0.5 x 2 m, a floor of 2 x 2 x 0.2 m and a post of 0.5 x 0.5 x 2 m from cubes, and build the corner of a room. The exercise is a low wall of 3 x 1 x 1 m and a pillar of 1 x 1 x 3 m on a grid of 1 m.
- `solutions/ruins.py` has the builders of all pieces (`wall`, `floor`, `post`, `low_wall`, `pillar`) and two scenes (`room`, `run`). Later lessons import them. Each piece has its origin in the bottom front corner: the body of a wall lies behind that line (+Y), and a floor lies in front of it (-Y). All detail goes inwards, so a piece fills exactly the size of its name.
- The 0.5 m corner behind two walls is the reason for the post, and the reason for Vertex snapping: it does not lie on whole meters.
- The rules are in `extension/blearn/kit_rules.py`. A piece is an object with the name of the piece and every linked copy of it, whatever the copy is called. A copy with a mesh of its own (Shift + D) counts as the same piece when it has the same shape. Then only `kit_copies` complains, and not every other check as well.
- `kit_fits` compares boxes in the world, and `kit_on_grid` wants quarter turns. So the pieces of this lesson must fill a box. Something round or slanted needs another rule.
- Increment snapping goes in steps of 1 m in the perspective view at every zoom, but in steps of 0.1 or 0.01 m in the views of the numpad. The lesson stays in the perspective view, and a mistake says why.
- Pieces that touch have sides in the same place, so the replay needs `doubled=True` from step 14 on.

## The gate and the tower wall: 9-02

- The steps cut an arched gate of 2 x 3 m into a wall of 4 x 0.5 x 4 m. The exercise is a tower wall of 4 x 1 x 6 m with two slits and a round window. The builders are in `solutions/ruins.py`: `gate_wall`, `gate_cutter`, `tower_wall`, `tower_cutters`, and `cut`, which adds the modifiers and applies them. The project of the level can import `gate_wall` and `tower_wall`.
- The cutter stays in `build.json` after step 16, folded to a point. Its brown color is only there so that it stands out from the wall. From step 11 on it is in `wire` (see Build data).
- `openings` looks through the wall with a grid of straight lines, about 4 cm apart. A line that meets nothing is open, and open cells side by side are one opening. So a live modifier and an applied one are the same, and a gate that touches the ground counts. The price: sizes are right to about 4 cm, and an opening that runs through the wall at a slant is seen smaller or not at all.
- `opening_shape` knows a circle by how much of its box is open (0.79). A square has 1 and a diamond 0.5. With `on_top` all other openings must be lower. `kit_detail` ignores faces without an area, because a panel that was pushed out and back again leaves such rims.
- A live Boolean does nothing in Edit Mode, unless the learner switches that on. Then `openings` finds none and says to press Tab.
- `cutters_hidden` also finds a cutter whose modifier was applied: a mesh that goes through the wall and sticks out on both sides. A frame inside an opening is no cutter.
- There is no check on n-gons. A flat face with many corners is fine in a game, and the text says when it is not: a wall that bends, or Subdivision Surface.
- The pipette of the modifier misses when you click the side of a cutter close to the wall ("Failed to set value"). The text sends the mouse to the front end.

## One palette for a whole kit: 9-06

- The rules are in `extension/blearn/palette_rules.py`: `one_palette` (all the objects have one and the same material, with the picture on Base Color), `palette_squares` (each face lies inside one square) and `palette_colors` (how many squares are used, by area, so a tiny face is no color). A face over several squares has no color, and says so in `palette_squares`. `palette_apart` knows the loose parts of a model by a point on each, and parts of another kind need another color.
- `PALETTE` in `solutions/pictures.py` has the 16 colors. The picture has 512 pixels a side, because the UV Editor shows a small one tiny. It is packed in the starter and also a download.
- `Sticky Selection Mode` must be Disabled (step 9). With Shared Location, which Blender starts with, moving some faces drags the corners of their neighbors. `prove_facts` counts the faces that move in both.
- In a window the UV Editor's operators run on what is selected in the viewport. `over_uv_editor` in the solution script does the same without a window.
- The well may have any colors. `corners_in_place` knows it by its foot and its roof, so the pillar of the steps does not pass with another name.

## Light models for far away: 9-07

- The rock has 300 triangles, its copies 150 and 44 (Decimate, Collapse, Ratio 0.5 and 0.15), and the collision model 34 (the lightest copy, applied, then Mesh > Convex Hull). They stand 2.5 apart while they are made and end in one place (Alt + G). The exercise is a broken pillar in the same starter file.
- `extension/blearn/lod_rules.py` has the rules. `levels_lighter` counts the triangles that are shown, each level as a share of the first one. `same_outline` measures how far the surface of a copy is from the first one, both ways, as a share of its size. `convex` wants a closed shape with every corner on its hull. It does not test the planes of the faces, because Convex Hull joins triangles to faces with four corners that are slightly bent. `wraps` wants the target inside the shape and limits the volume to a multiple of the target's hull.
- `fbx_levels` in `fbx_rules.py` compares the triangles in the .fbx with those in Blender, and how the models lie to each other. So an export without Apply Modifiers, or from before Alt + G, fails.
- Decimate does nothing in Edit Mode. `_open_shown` in `rules.py` says so when a model that is open there has a visible Decimate, instead of a number of triangles that nobody can explain.
- `build.json` keeps a copy before and after Decimate as two parts, since they have different faces. A part that is not there yet is folded to a point at its own place (`fold` in the solution script), so it grows there and does not fly in from the center.
- `movedFaces` in `web/src/lib/build.ts` gives one arrow for more than 24 faces that go the same way.
- The Unity steps were written without Unity. Unity's manual says that a name with `_LOD0`, `_LOD1` and so on makes a LOD Group (`importing-lod-meshes`) and that a convex Mesh Collider has 255 triangles at most (`class-MeshCollider`).

## A whole arena: 9-08

- `solutions/arena.py` builds the scene in stages, one or more for each step, from the pieces of `solutions/ruins.py` and `solutions/ground.py`. The solution script takes the models of the page, the mistakes and the other arenas from the same stages.
- `extension/blearn/arena_rules.py` asks what a game asks, not what the plan looks like: does every piece stand on something (`arena_stands`), is the middle flat and free (`arena_free`), is it closed far enough round (`arena_closed`), and can a fighter walk in from the edge of the ground (`arena_way`, a search over cells of 0.25 m with steps of 0.3 m at most). They measure the shown meshes in the world and know no names but `Ground`, `Stone`, `Rope` and the collection `Ruins`.
- The figure in the middle is never in its own way: `_is_fighter` leaves it out, also when it is the rigged fighter of level 5.
- `arena_fbx` compares the triangles of every piece in `arena.fbx` with those shown in Blender, and how far each is from the ground. That the copies come back at their places, and that linked copies are stored as one mesh, is proven once by `prove_export` in the solution script and is not a check.
- `OTHERS` in the solution script are six very different arenas that must pass: a ring, a narrow yard, a fort on a hill, a pit, a kit and picture of one's own, and the plan with the rigged fighter. Try a new limit on all of them first.
- The models of the page are lighter than the scene, to keep `build.json` below 120 kB: fewer stones, a simple front of the tower and fewer cuts in the rope. The renders and the starter show the real pieces.
- The stones come from a vertex group that starts 5.8 m from the center. So they stay out of the free 4 m with every seed.

## The attack hits: 10-07

- The lesson goes on where 8-04 ends. The starter is the fighter of 8-03 with its four clips. Steps s1 to s11 are in Blender, s12 to s20 in Unity.
- The hit point is an empty named Hit Point. It is parented to the sword with Object (Without Inverse), so it starts at the grip, and G, Z, Z, 0.5 moves it along the blade. Only Deform Bones leaves out bones, not empties, so the preset of 8-03 needs one change: Empty in Object Types. A bone with the same name counts too.
- The hit frame is a marker of the Timeline with the name of the clip. Markers do not go into the .fbx. The learner writes the frame into the script, which counts `1 + normalizedTime * length * 24`. There is no animation event, because an event belongs to the import settings of each clip and is easy to lose.
- `FighterHit.cs` is on the fighter and on the enemy. From the hit frame on it looks for 3 more frames for a collider within Reach of the hit point, and one blow counts once for each enemy. The enemy falls by script: its root turns by 90 degrees. So nobody has to make a fifth clip.
- `extension/blearn/hit_rules.py`: `hit_point_held`, `hit_point_in_blade` and `hit_marked` read the scene. `fbx_hit_point` and `hit_lands` read the .fbx: `_Moves` puts the parts and their curves together, so they see where the point is in each frame of each clip in the file, whatever frame the scene is on. `hit_lands` wants the point 0.4 m in front of the hips and still fast. With `unlike` the blow must meet another place than that clip, or come from another side.
- `timeline.markers` in a step draws the markers under the frames, and `"point": ["marker"]` rings the menu Marker. When one step has markers, every Timeline of the lesson has the line for them.
- The page draws no empties, so the ball is three thin rings in `build.json`. As long as it is not there it is scaled to a true point (1e-6). At 0.001 some of its faces still count as drawn, and the page then loses others.
- `solutions/unity/FighterHitTest.cs` runs both scripts with Mono against small stand-ins for Unity, along the way that Hit Point has in the exported file (`--path`). It proves the logic at 20, 30, 60 and 144 pictures in a second. Nothing here has run in Unity.

## Reference pictures: 10-01

- `solutions/drawings.py` draws the four sheets that the learner downloads, from two short plans in meters: `HELMET` and `SHIELD`. `solutions/helmet.py` builds the models from the same plans, so a drawing and its model can't drift apart. The outlines in the checks are shares of a sheet, and the solution script compares them with the drawings.
- `extension/blearn/reference_rules.py` finds a picture by the name of its file, also as `front (1).png`, and works out where each drawn line is in the world from the size, the offset and the matrix of the empty. `outline_fits` compares the shadow of the evaluated mesh with the drawn outline both ways: no part of the model is far outside, and no part of the line is far from the edge of the model.
- The helmet in `build.json` has one topology in all steps, the finished one. Each point remembers the point it grew from, so before a bevel, an extrude or an inset it lies on that one. Every stage is proven against Blender's own operators by the replay.
- X-ray steps use `wire`, which shows only the lines of the helmet in front of the drawing. The pictures on the page are smaller copies with thicker lines.
- `exerciseDownloads` in a lesson lists `.png` files for the exercise, next to `download` for a step. The panel of the tab Data can have the kind `empty`.

### Joining parts: 10-02

`solutions/joining.py` makes the three parts from what other lessons build: the fighter of `fighter.py` without a head and a right hand, the head of `heads.py` with the flame, and the glove of `hands.py`. It also has the clicks of the steps as functions, so the starter gets its left hand in the same way as the learner makes the right one. `S` in Edit Mode runs in a viewport there, because without a window Blender scales round the middle of the box and not round the median of the points.

The hole and the neck both need 8 points. The head of 5-06 has five columns, so a face and not a line is in the middle. That is why the steps first cut the middle column, take four faces away and then merge the two short edges.

One mesh draws all steps. The points of the cut lie on the column to their left before the cut. The four faces that go away have points of their own. The two bridges and the right hand are folded into a point until they are there. The shapes with the large head are `apart`, so the fighter is not small on the other screens.

`hand_like_other` in `extension/blearn/join_rules.py` needs no measures of a hand. It mirrors the arm that already has one, takes away what both arms share, and compares what is left in length, in direction and in the side of the thumb. Head, holes and doubled points are checked by the rules that were there.

## The map of the fighter: 10-03

`solutions/unwrapping.py` has the seams of the fighter: one place on each line that the learner clicks, and the operators behind the clicks. Lesson 10-04 takes its map from there. The export splits the mesh at wrists and ankles, so that gloves and boots fold away while they are hidden (`H`). `assert_uv` compares with a copy without the hidden faces.

`extension/blearn/unwrap_rules.py` has three rules for a character, besides those of 3-03:

- `uv_shared_only_by_twins`: no overlap, except a piece that lies on its mirror image, each face on its twin. Both ways are honest work.
- `uv_even_density`: no piece below 0.7 or above 1.6 times the density that half of the surface has.
- `uv_margin`: 0.002 of the picture between two pieces. Unwrap alone leaves less, Pack Islands with 0.01 leaves more.

Faces without room are left to `uv_area`, so the state after the steps fails one check and not three. `uv_stretch` allows 2.4 here: each Unwrap method stays below that with good seams, and a forgotten line on a glove or boot goes to 2.8 or more.

## A video of the model: 10-06

`video_rules.py` checks a turntable without moving the playhead. `_Mover` works out where an object is in a frame from its f-curves, its parents and Track To or Damped Track. What it can't work out (a driver, NLA, another constraint) becomes a sentence and never a wrong answer. All that counts is where the camera is as seen from the model. So a turning model passes just like a turning camera, and an empty, a keyed camera and a quaternion are all right.

- `turntable_round`: 360° or whole turns of it, always one way, with the same distance.
- `turntable_even`: steps of the same size, and the step from End back to Start is as large as the others. The same picture twice, a gap and soft keyframes each have their own sentence.
- `turntable_sees`: the model is whole in the picture in up to 48 frames, large enough, and nothing hides it. Things that hang on a bone move along with the pose.
- `clip_in_video`, `video_length`, `video_format`: the clip, the seconds and the Output tab.
- `video_beside`: reads the list of pictures in the .mp4 beside the .blend with Python alone (`_read_mp4`). It knows the number of pictures, the rate, the size and the codec, and never what is on the pictures. A video that was stopped or is still rendering has no list yet. `of_steps` names a video of the steps, which does not count as the exercise.

On the site the camera is drawn at twice its size and the lamps are left out, because the turn needs so much room. The solution script makes its videos from a plain color, so that each proof has a real file in a second.

## Pictures for Unity: 10-05

`solutions/looks.py` dresses the brazier and the crate: every node of a look is in one node group with the outputs Color, Metallic, Roughness and Normal, and Glow for the brazier. So the lesson can send each output on its own to Surface.

- A color in Surface is light, so the bake type Combined writes exactly that color. Diffuse would leave metal black. The bake type Emit does the same, but always with an alpha of 1.
- Metallic with Smoothness: Metallic goes into the first Shader of Mix Shader, Transparent BSDF into the second and Roughness into Factor. Combined then writes Metallic into the colors and 1 minus Roughness into alpha. The image needs 32-bit Float. Without it Blender stores the colors multiplied by alpha. The way through the Compositor was tried too: the view transform changes the numbers, and File Output starts with OpenEXR.
- `texture_export_rules.py` reads the .png files beside the .blend and looks at them where given points of the model lie on the UV map (`picture_colors`, `picture_packed`). So any UV map, size and way of packing passes. The files are read into `bpy.data.temp_data()`, with Non-Color and Channel Packed, because Unity gets the plain numbers. `picture_normals` looks at the whole surface.
- Blender 5.2 bakes a normal map right into the file even when Color Space is sRGB, if the image has 8 bits. With 32-bit Float it does not. The lesson still says Non-Color.
- All pictures in a build.json have the same size, so the small ones of the page share one picture, each with a UV map of its own.

## The painted fighter: 10-04

`solutions/painted_fighter.py` has the colors and every stroke, in the order of the steps, as points in a view with a radius in meters. `solutions/brushing.py` puts them on the picture. Blender's own `paint.image_paint` crashes without a window, so it works out what Paint Hard, Paint Soft and Fill leave behind: the falloff, the Strength, the paint mask, the mirrored side and what the view hides. The same strokes with a mouse in 5.2.6 gave a picture that differs by 1 of 255 on average; that was measured before the body strokes went through the model. The view `through` is from the front without Occlude, Backface Culling and Normal Falloff, so one stroke reaches the front, the sides and the back.

The pictures on the site have 512 pixels a side. For that, an image in build.json has `runs` in place of `pixels`, and may have `over`, an earlier image that shows through where nothing was painted. A shape whose paints are all such pictures shows no edges outside Edit Mode, because they would hide the strokes (`linelessFaces`). `runs_of` in brushing.py writes them.

`extension/blearn/paint_rules.py` has the rules:

- `one_painted_material`: all faces have one material, and its Base Color comes from a picture.
- `painted_parts`: parts of the model, each a box round the middles of its faces, show so many tones. Two tones differ by 0.1 in red, green or blue, and each covers 0.4% of the part. No color is asked for.
- `no_bare_paint`: nothing is plain black, if the picture began in black.
- `picture_beside_file`: the picture is a file in the folder of the .blend or below, without unsaved paint.

## The finished fighter: 10-08

The last lesson joins the parts of ten lessons, and its rules in `finish_rules.py` know nothing about how a fighter looks.

- `all_of` runs several rules of earlier lessons as one check. The rules stand in `parts`, each with a hint of its own, and what they share, such as `name` or `rig`, stands once beside them. The first part that fails gives the words, the place for Show me and, through `at_fault`, the hint.
- `shaded` splits the body into three parts by height. In each, the color that covers the most must also occur lighter or darker with the same hue. So flat paint fails for any colors, and a second color is no shade.
- `fbx_has_clips` lets more clips through as long as they move bones. An export from a file with a turntable gets the turn of the camera as a clip, and that fails. `fbx_same_body` compares the body without its pose, because the file holds the rest pose.
- `stands_in_arena` looks down from the feet and round in 36 directions. Names and sizes of the arena don't matter.
- What was tried in Blender for the order of the plan: unwrapping a bound body keeps its weights. Binding again keeps the map and the paint, and replaces all weights. A joined part has no weights. Append brings only the clip that the rig plays.
- `arena.blend` is a download of a step, the ruins of 9-08 with the palette packed. Only the page has it; the add-on ships the starter alone. The solution script writes it before the shapes, because it empties the folder first.
- The body in `build.json` wears two pictures of 512 pixels. `export_rig` knows no pictures, so the solution script adds them in between.

- `arms_in_given_body` in `rig_rules.py` knows the body that 10-04 hands out by some of its corners, and fails when both twins of an arm bone reach out of it by more than 3% of its height. Every other body passes: hands that are objects of their own leave the bones outside too, up to 12.7% in right fighters, so a rule for all bodies would fail correct work.

## Water: 12-03

- `solutions/fluids.py` has the models and the clicks of the fluid lessons, `extension/blearn/fluid_rules.py` the rules. A check never changes the frame, plays or bakes. It reads the files of the cache beside the .blend, so it knows the last frame while the timeline stands at any other.
- `read_mesh` reads the water of one frame from `mesh/fluid_mesh_0060.bobj.gz`: points as 32-bit floats. Times the longest side of the domain and divided by its scale, they lie where Blender shows them. A test in the full Blender compares both.
- `liquid_stays` looks down on the object with rays, and fills it like rain to find where water can stand, without a name for what is inside (`Hollow`). Each part of the floor counts with the highest water around it. Up to 2% of the points may lie outside. Two PCs never give the same splash, so everything asks for a range.
- A closed eye and the camera of the flow object change nothing for the bake. The small screen does: then there is no water. Tried in 5.2.6.
- The first domain gets the same cache name, `cache_fluid_4b85f272`, in every session. Two .blend files in one folder would share their water, so each simulation gets a folder of its own. A domain in a file without a place saves to the temporary folder, and the path stays there after a save.
- With the cache type Replay, Blender works out the first frame at once, so the domain shows as the first ball of water. With All it is a solid box until the bake. The shapes follow that.
- The `bpy` module can't bake or show a liquid domain: it ends. There, `fluid` switches the domain off and `by_hand` lets the rules read files that `write_cache` made. The solution script says SKIPPED for the real bakes. Run it with `BLENDER` set to the full program to prove them, for the pictures, and with `--bake` for new water in `solutions/fluids.json`.

## Smoke and fire: 12-04

- The viewer can't draw a cloud, so the steps show rendered pictures. The shapes hold only the iron, the ball and the box. The pictures need the full Blender.
- `read_gas` reads the last frame from `data/fluid_data_0060.vdb` with `openvdb`, which comes with the full Blender: how much fire (`flame`) and smoke (`density`) is in each cell. The first cell stands at the lowest corner of the box, and the outermost cells are always empty.
- `gas_burns` counts the flames in the outer three cells. Under a lid that is too low they had 3 to 4% of them, and 0% when there was room. With Adaptive Domain the box follows the smoke, so its walls are not looked at.
- Material Preview shows no fire, also with the right material, and Rendered does. Without a material the box is gray in Rendered, and black once its surface is removed. Tried in 5.2.6. A surface shader on the box hides the cloud.
- `picture_burns` reads a .png beside the .blend with `OpenImageIO` and looks for pixels in the color of fire. Where that is missing, as in the `bpy` module, any picture counts.

### Grease Pencil for level 13

- A brush needs a window, so `solutions/pencil.py` makes strokes from points, with the attributes that a brush stroke has in 5.2.6: `radius` is half the Size, and a filled area is a closed stroke with a `fill_id` and `hide_stroke`. All outlines with one `fill_id` are one area, the later ones its holes. A slow wave (`by_hand`) stands for the hand. Layers, colors and modifiers are Blender's own.
- On the site a line is a ribbon with two points for each place, and an area is one face. They come from the evaluated strokes. In Blender all lie in one plane, here each layer stands 3 mm before the last. A stroke that is not there yet is one point, with few digits, because most of a build is such points.
- `pencil_rules.py` reads `layer.get_frame_at(frame)` of the data, so the frame of the scene never changes. It takes medians for thickness and strength, and leaves out lines under 5 cm and areas under 10 square cm: slips of the hand. `pencil_fill_inside` measures how much of the edge of the colors is near ink. A Fill that stops at a narrow place leaves a short seam, so 30% may be off.
- A panel can have `layers`, the list of the Data tab of a drawing, with the front one first. Its `point` is `plus`, `minus`, `up`, `down`, a name or `the eye of Sketch`.
- In 13-02 each keyframe of a drawing is one shape, and a clip jumps from shape to shape without blending. Slash, onion skin and the hit of the exercise share the same ribbons, with fewer sections in the far part of a line, so that the file stays under 80 kB. `clay` and `clay_groups` hide the lines between the sections, which are no edges in Blender.
- The Timelines of 13-02 are read from the scene of each step (`timeline_now` in the solution script), and the script fails if the lesson shows another one.
- The film rules (`pencil_frames`, `pencil_timing`, `pencil_grows`, `pencil_gone`, `pencil_thickness`, `pencil_at`) go through the keyframes of all layers. A copied drawing counts only after a change, and a drawing holds until the next keyframe or the end of the scene.
- Line Art runs in the bpy build too, so the pictures and the ribbons of 13-03 come from the real modifier. For the site its lines are thinned out: a point goes when the line without it is less than 8 mm away, and lines under 3.5 cm are left out. They stand 1.2 cm nearer to the camera than the edge they follow.
- The `lineart_` rules look at all Line Art modifiers of a drawing that are on in the viewport and in the render. `lineart_width` measures the evaluated strokes on the picture, as a share of its height, so another camera, resolution or a Thickness modifier counts too. A drawing with no active camera has no lines.
- In a Workbench render a drawing always lies over the models, also when it stands behind them and the Depth pass is on (5.2.6). In the viewport it is hidden as it should be. So 13-04 tells the learner to keep the speed lines away from the fighter, and `rays()` in its solution does so.
- The rules for the comic panel (`speed_lines`, `panel_frame`) measure strokes on the picture of the active camera, not in meters. A drawing is empty before its first keyframe and Blender refuses to draw there, so both say so and name Shift + I. `other_moment` compares some bones with the turns of the pose in the steps: when the clip Attack changes, the solution script of 13-04 fails until `seen` in the lesson is right again.

## A wall from a sheet: 11-01

`modifier_rules.py` holds the rules of level 11. Those of this lesson measure the wall that is shown, in the world: a line goes from each face into the wall and comes out on its other side. So the modifier may stay, be applied or never have been there.

- `wall_thick` takes the length that half of the wall lies below. A solid block is too thick, and an open sheet that finds its own far side counts as a sheet.
- `wall_even` compares the thinnest tenth with the thickest. Lines from the rim run along the wall, so all that are longer than 2.2 walls are left out.
- `wall_outside` asks how deep the middles of the faces are in the body. Whether a place is inside is the vote of three lines, because one can run exactly along an edge.
- `wall_around` looks from the middle line of a forearm in 12 directions at 3 places.
- In build.json each side of the wall has points of its own, so the rim folds away and the wall gets as thin as a sheet. The build is rounded to a millimeter, and to a centimeter at the legs and the hair. So `Replay` compares it with `near=0.0012`.

## A model in a lattice: 11-02

- The viewer has no lattice. `cage_mesh` in the solution draws it as a box of wires, with the points of each row in `vertexGroups`. A shape with fewer rows has the others folded onto its top, as the tower has its loops folded onto the edge of the wall. The goal has no cage, because the goal also shows as a ghost in every step.
- `lattice_fits` compares the mesh with the lattice in its old shape, `point.co`. While the lattice is in Edit Mode, Blender gives any number there, so the rule takes the cube of 1 m that every lattice is at first. `co_deform` is as old as the last Tab, so all other rules look at what is shown.
- `model_bent`, `bend_soft` and `foot_flat` cut the shown model at 9 heights. The middles of the cuts are the line that must bend.
- Lattice > Make Regular puts the points 1 unit apart. With 5 rows and a scale of 8 the cage is 32 m high, so no text sends people there.

## Lesson 12-01: rigid bodies

- A check never plays and never bakes. So `physics_rules.py` judges the fall by its keyframes: `_Move.at` works out where an object is in any frame from its curves and leaves the frame of the scene alone. Before Bake to Keyframes the rules look at the bodies instead (mass, Shape, Passive), and what can't be seen yet says so. `nothing_moved_yet` keeps the advice of those checks away, so only one tells what to do.
- How deep two bodies are in each other is worked out for their convex skins, because that is what Convex Hull uses. A hollow closed mesh, such as the ramp, is looked at point by point. Touching is allowed: 2 % of the smaller body.
- `solutions/knocking.py` builds the wall, the ramp and the tower. Blender's own simulation makes every clip. The order of the objects in the scene decides how the stones land, so the clips start from the starter file, as the learner does.
- `moved` in build.json keeps these clips small. A shape in it says only where each object is: seven numbers, the middle and a quaternion, from another shape. `expandMoved` in `web/src/lib/moved.ts` writes the points out before anything else reads the build, and `scripts/sync-lessons.mjs` has the same function. `Show.write(path, stiff=True)` uses it, and stops when an object changes its form.
- What flies away is in `apart`, so that the camera does not make room for it in all other steps.
- A clip may have no keyframes: `keys` is an empty list while a simulation plays.

## Lesson 12-02: cloth

- A check looks at the settings of the cloth, the pole and the wind, and at the still mesh that the learner made of one frame. It never plays. `still_carried` and `still_apart` need a still mesh that is not flat. Until then only `still_mesh` gives advice (`WAITS` in `physics_rules.py`).
- Whether the wind is strong enough shows only in the still mesh: a cloth with more points is heavier, so no Strength is right for all.
- `_inside` sends three lines from a point, because one line that meets an edge counts wrong. It is for the closed body only.
- `solutions/weaving.py` makes the cape and the flag with Blender's own cloth. `weaving.Show` gives the fighter one group for each color and the cape another part before and after Subdivide.
- In `moved` of build.json a cloth has three numbers for each point: how far it is from the point before it, in millimeters. A part that a shape does not have is folded to one point, with three numbers in all. `Show.write(path, bends=True)` writes every shape but the first one this way. `common.shape_of` reads it back.
- `Show.rims` names edges that a step selects. A row `group` in the picture of a panel is the field for a vertex group.

## Twist, bend and taper: 11-03

- `solutions/recording.py` does the steps in Blender with the numbers from their texts, and keeps the evaluated meshes as the shapes. An object whose mesh changes gets a second layer of faces, unless the later mesh is the earlier one with more loops. The other lessons that build with a modifier can use it as it is.
- The loop cut happens while the twist is on, and Blender shows the twist in Edit Mode too. So the shape `cut` has the twisted post in `byModifier` and the plain one in `cage`.
- The rules that start with `limb` measure something long that stands on the floor. A cut lies where the way from the foot along the edges is the same share of the way from the foot to the tip. So it goes straight across, also where the inside of a bend is shorter. The angle comes from 80% of the way and is scaled up.

## A rock and a cage: 11-05

- `rock_rough` asks for dents, not for a Displace modifier: at least 10% of the length of all edges points inwards, and the deepest dent under the convex hull is 2.5% of the size. So an applied, sculpted or randomized stone passes. A ball that is only crooked fails.
- `cage_open` looks from the middle of the cage in 400 directions. `cage_bars` measures the bars from face to face. A bar of Wireframe stands on its corner, so this is about 0.7 times its Thickness, and the lesson takes 0.6 to 8 cm for "1 to 8 cm".
- `cage_holds` moves the stone out in the same directions on a straight line. It takes the narrowest half width of the stone, and doesn't turn it or let it slide around a bar.
- In Edit Mode, Displace and Wireframe don't show by default. The rules say that, and not that the bars are missing.
- The points of a cube with a Simple subdivision lie where Clouds with a Size of 0.25 is middle gray, so nothing moves. The lesson starts from an Ico Sphere for that reason and has the trap under Mistakes.
- `common.shorten` writes a build as one full shape and the moves from it. `to` in `moved` may name a group of faces for that, not only an object. It is for builds in which most shapes hide most layers.
- A panel picture can show the tab Texture, a row `texture` (as `material`, for the texture of a modifier) and `point: "dots"` in the title of a modifier that the learner drags.

## Lines that a modifier turns into a body: 11-04

- `scale_applied` with `modifiers` takes a mesh of lines alone, because only its modifiers make faces.
- A step can hold two actions here, such as Screw and Iterations. Each changes the number of faces, so each picture in between would be one more layer in `build.json`.
- `coil_turns` cuts the model with four half planes that start at an axis of the object. Each turn is one piece of the cut, and a piece that is no closed ring is a ribbon.
- `coil_outward` is there because the wire of a Screw is open at both ends, so `faces_outward` can't judge it. Both ends lie in a plane through the axis, so the volume seen from the axis needs no faces there.
- `limb_tips` counts ends as the peaks of the way from the foot. A branch counts when it sticks out by a tenth of the longest way.

## The siege: 12-05

- Three simulations are in one file, and a wind blows on all of them. So the order is wall, keyframes, wind, flag, fire. A strength of 0.01 in Field Weights still presses the fire flat, only 0 helps. Tried in 5.2.6.
- `shot_rules.py` looks at the frame that the learner is at: enough stones are out of their place (`breaks_now`, from the keyframes), the flag flies (`flies_now`, from the mesh as it is shown) and the camera sees all of it (`shot_sees`). It never changes the frame. So the exercise asks to stay at the frame of the picture.
- `shot_sees` sends rays from the camera, and goes through the box of the fire and through what is off in the render.
- `sims_fit` compares the Cache of the cloth and of the domain with the Timeline. All else comes from `physics_rules` and `fluid_rules`, put together with `all_of`.
- `gas_burns` names the wind when flames hit a side of the box while a wind still counts for the domain.
- `siege()` in the solution does all steps, or something else in one of them. After it loads a file, no Python variable may hold `bpy.data.objects` from before: the full Blender ends with an error then.

## A prop of several parts: 11-06

The lantern has no starter and no fixed parts. Its checks take every mesh in the collection `Lantern`, as in the arena project, and only the post has a fixed name. The rules are in `modifier_rules.py`.

- `stack_kinds` counts the kinds of modifiers that change something. Two Simple Deforms are one kind, and a modifier that is off, or has Strength or Thickness at 0, does not count. `stack_order` names a pair that stands the wrong way round, such as a Bend above a Twist.
- `parts_joined` starts at the part that stands lowest and goes on to each part that touches one it has, or comes within 3 cm. What it never gets to hangs in the air.
- `parts_closed` lets the wire of a Screw stay open at its two ends. A Solidify or a Wireframe has no such excuse.
- `parts_fbx` is `arena_fbx` and then `fbx_same_size` for each part. A new angle of a Bend changes neither the place nor the count of triangles, so without the second one an old file would pass.

## Renders

`steps[].render`, `goal.render` and `exerciseRender` are optional: `{ "file": "key.webp", "label": "what is on it, for a screen reader" }`. The file is in `lessons/assets/<id>/`, and the sync copies it to the site.

- `RenderView` lays the picture over the 3D model, with a switch between Render and 3D model. Every new screen starts with the render again. While it is up, the numbers are hidden and nothing plays. "Watch again" switches to the model.
- A part that is open is always on the model.
- `renderOf` in `web/src/lib/renders.ts` says which picture belongs to a screen.
- The pictures are the solution scripts' own renders with 960 pixels or less, as WebP with a quality of 82 to 88. Most are under 15 kB. Grain makes a file ten times larger.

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
- `byModifier` is optional and maps the name of a shape to the groups of faces that a modifier makes in it: `{ "mirrored": ["copy_grip"] }`. They are faces like the others, with their own vertices, so they fold and blend the same way. In an Edit Mode step the viewer draws them as Blender does: shaded, without lines or points, and never orange. An edge they share with the learner's mesh keeps its line. In Object Mode they look like the rest. A step or an action can't `select` them in that shape. A shape that is not named has them as mesh, so the same faces become selectable in the shape after Apply. A lesson without modifiers has no such key.
- `wire` is optional and maps the name of a shape to the groups of faces of objects that show as lines only, as with Display As > Wire: `{ "seen": ["cutter"] }`. Their faces are not filled, so you look through them.
- A face may have a corner that points inwards, such as the front of a wall round a gate. `triangles` in `web/src/lib/build.ts` cuts such a face into triangles that stay inside it. All others are still a fan from their first corner.
- `cage` is optional and goes with `byModifier`. It maps the name of a shape to the groups of faces that are the learner's mesh under a surface that a modifier makes of it, as Subdivision Surface does: `{ "log": ["cage_ends", "cage_sides"] }`. The viewer never fills these faces. In Edit Mode it draws their lines and points over the surface, and they are what a step selects. In Object Mode it draws nothing of them, and the surface has no lines. The dashed lines of the goal and the arrows leave the surface out. A shape that is not named has these faces as an ordinary mesh.
- `smooth` is optional and lists the shapes that are shaded smooth. The viewer then lights each point with the mean of the faces round it. Points in one place share that light, so a folded strip leaves no crease. Between a flat and a smooth shape the shading blends.
- `clay` is optional and lists the shapes whose mesh is so dense that its lines would hide the form, as in a sculpt. The viewer draws their edges only in Edit Mode, and no dashes or arrows lead to them. A clean mesh that is built on top of clay still has its dashes. `clayGroups` lists groups of faces that are clay in every shape and in Edit Mode too: the sculpt under a light mesh (5-04).

- `seams` is optional and maps the name of a shape to the edge groups that are marked as a seam in it: `{ "marked": ["uprights"] }`. Edit Mode draws them in `#db2512`, Blender's `seam` color in the theme of 5.2.6, under the orange of a selection. `assert_seams` in `solutions/common.py` proves a shape.
- `between` is optional and names the shapes that a blend passes through: `{ "marked": { "unwrapped": ["open_1", "flat", "open_1"] } }`. The way back passes through them too. A blend moves each corner straight, so a part that bends or unfolds by 90 degrees would shrink without them. During such a blend the viewer also draws the back of the faces, because a part that folds shows its inside (not with a rig). A stiff part needs none, see the next line. For a rig, `export_rig` fills it in: a blend between two stages that one clip has goes through the frames of that clip.
- A stiff part of a build without a rig really turns on the way (`web/src/lib/turns.ts`). The viewer finds the parts that hang together and that only turn, move or change size from one shape to the other, by 20 degrees or more. Parts with the same turn go together, round the line that stays in place, as a lid on its hinge, or else round their middle, which goes straight.

### Paints

`paints` is optional. It says what the faces of a shape look like, so a lesson about materials shows them:

```json
"paints": {
  "iron":    { "*": { "color": "#7A7D82", "metallic": 1, "roughness": 0.2 } },
  "brazier": { "*": { "pattern": "noise", "scale": 3, "box": [-0.4619, -0.4619, 0, 0.9239, 0.9239, 1.1], "ramp": [[0.45, "#3C3F45"], [0.55, "#B5602D"]], "metallic": 1, "roughness": 0.2 } },
  "crate":   { "*": { "pattern": "wave", "scale": 5, "distortion": 5, "along": "z", "box": [0.5, 0.5, 0, 0.8, 0.8, 0.8], "ramp": [[0, "#5A3417"], [1, "#A86F3C"]], "metallic": 0, "roughness": 0.8 } }
}
```

- The first name is a shape, the second a group of faces, or `*` for every face whose group is not named. A face without a paint is the viewer's gray, and so is every face of a shape that is not named. A build without `paints` is drawn by the shader it always had.
- A paint is Metallic and Roughness of a Principled BSDF with either `color`, its Base Color as a Hex code, or `pattern`: the texture wired to Base Color. `noise` is the Color of a Noise Texture and `wave` a Wave Texture with bands `along` an axis. `scale` and `distortion` are the node's. Everything else is as on a new node.
- `ramp` is a Color Ramp between the texture and Base Color: exactly two stops, each its place and its color, from left to right. Without it, noise has its many colors and a wave goes from black to white.
- `box` is where the pattern lies: the lowest corner and the size of the object's bounding box, in the coordinates of the shapes. `export_build` ends the run when a face lies outside the box of its paint. For a shape in an object's own coordinates, as the crate of 3-01, read the paint with `local=True`. Blender lays a texture without a wire into Vector across that box.
- `paint_of(material, obj)` in `solutions/common.py` reads a paint from the node tree, so nobody types these values. It ends the run on anything the viewer can't draw: another shader or texture, a wire or a setting it does not know, a third stop. `export_build` takes them as `paints`. `extension/tests/test_export_build.py` tests both.
- `web/src/lib/paint.ts` checks a paint (`paintProblem`, with the same rules in `scripts/sync-lessons.mjs` and in `common.py`) and turns it into the numbers the shader takes. `PAINT_GLSL` in `drawing.ts` draws it. The noise and the wave are Blender's own formulas, so a patch lies where it does in Blender. Checked on 5.2.6: on a flat square they give the values of a render to within 0.001, and through the Color Ramp to within 0.01.
- The browser stands still while the graphics card compiles a shader. So the noise and the waves are only in the shader of a build that has any (`hasPatterns`), and they are one loop that calls `perlin` in one place. With a call for each layer, the first visit to a lesson stood still for more than 4 seconds.
- `compile` in `stage.ts` has every shader of a build compiled ahead, beside the page. The floor shows at once and the model when they are done, so no step waits for one in the middle of a movement. Three.js picks a shader by the attributes of a shape and the side of its material, so a new part of the model starts from `emptyGeometry` with the attributes that it will get.
- The light is the viewer's own, so a color is not the one of Material Preview. A metal mirrors made-up surroundings, light above the horizon and dark below, and Roughness blurs them. There is no image of surroundings.
- A step or an action names a shape, so the paint changes with `model`. Between two paints that are alike (two colors, or the same pattern in the same box) the numbers move: a stop slides, a pattern grows. Other paints fade into each other (`alike`).

A paint can also be a picture laid on the model with a UV map:

```json
"images": { "bricks": { "size": 64, "colors": ["#7E3426", "#B0A89C"], "pixels": "AAEA…" } },
"uvs": { "cube": [[0, 0, 2, 0, 2, 1, 0, 1]] },
"paints": { "wall": { "*": { "image": "bricks", "uv": "cube", "metallic": 0, "roughness": 0.9 } } }
```

- A drawing with few flat colors can have `runs` in place of `pixels`: base64 with two bytes for each run, the place of the color and how often it comes in a row. `picture_of(..., runs=True)` makes it.
- `goal.dashesUntil` names the last step with the dashed outline of the goal, for a lesson in which a drawing shows the goal from there on.
- `images` holds small copies of the pictures, all of one size and square. `colors` has at most 256 Hex codes. `pixels` is base64 with one byte for each pixel, the place of its color in that list, with rows from the bottom up as Blender has them. `picture_of(pixels, size)` in `common.py` makes one. 64 pixels each way are about 7 kB, 128 about 24 kB.
- `uvs` holds UV maps by name: for each face, U and V of its corners, in the order of `faces`. `uvs_of(mesh)` reads the map of a mesh. `export_build` turns them in the same way as it turns the faces, so the mesh of the map must be the one that is exported.
- `paint_of(material, obj, image="bricks", uv="cube")` reads the paint of an Image Texture that is wired to Base Color. A picture goes on outside the square, as with Extension Repeat.
- `normals` in a paint names a picture that is a normal map. It lies on the paint's `uv`, and works with a `color` or an `image`, not with a pattern. `paint_of(..., uv=, normals=)` reads it from a Normal Map node on Normal. `tilted` in `drawing.ts` turns the light with it. It finds out where U and V run on the model from how the place changes from pixel to pixel, so the build needs nothing more.
- Between two paints with the same picture and different maps the picture glides over the model. Another picture fades in.
- The pictures that lessons use are drawn by `solutions/pictures.py`, so they are the project's own. `write_png` writes a file for the learner, and leaves the file alone when it has the same pixels.
- `steps[].download` is the name of a `.png`, of a `.cs` script for Unity or of a `.blend` with a part to append, in `lessons/assets/<id>/`. The step then has a button that saves the file, and the sync copies it to the site.
- `steps[].outliner` is the list at the top right of the Blender window when the step is done, for a step that is about it. Each line has a `name`, a `kind` and a `depth`, and may be `selected`, `active`, `folded` or `hidden` (`"eye"` or `"tick"`). `point` puts a blue ring round what the learner uses: the `name`, the `arrow`, the `eye` or the `tick`. `Outliner.tsx` draws it under the text. `outliner_rows()` in `common.py` reads the lines from Blender, and `assert_outliner` proves that those of a step are the same. Which lines are folded is kept in the window, so `folded` comes from the step and is not proven.
- `steps[].panel` is one tab of the Properties editor when the step is done, for a step that sets something in it. `PropertiesPanel.tsx` draws it under the text. For Unity's Inspector, see Into Unity: level 8. With the tab `Export FBX` it is the right side of the export window, and the caption says so.
  - `tab` is the name that Blender shows when the mouse is over the tab: `Modifiers`, `Bone Constraints`, `Bone`, `Data`, `Material`, `Output`, `Render`, `World` or `Object`. The picture of `Data` changes with the active object, so there `kind` says which, such as `camera`, `armature`, `mesh` or `lattice`. `point: true` rings the tab itself. `before: true` is for a button that is gone after the click, such as Apply, New or the number of users: the panel is then as it was before the step.
  - Each of `rows` is a panel's title (`header`, with `closed`, a box as `tick`, and `inside` for a panel in a panel), a `button`, or a control: `number`, `tick`, `buttons` with those that are `on`, `menu`, `object`, `bone`, `color` (a hex color) or `node` (the name of the node that is connected to an input). `label` stands left of the control. `name` stands behind a box or before a number, as Min does in Limit Rotation.
  - `{ "more": true }` stands wherever Blender has rows that the picture leaves out. `point` on a row rings its control, or one button by its name. On the title of a modifier it is `"menu"` (the arrow with Apply) or `"cage"` (On Cage), and on any title of Blender `"arrow"`, for a step that opens the panel. A list of these gives a ring to each.
  - The tab `Object` can have the row of an `action`, with `shield` for Fake User, and the row of its `slot`. An empty `action` shows the button New. `point` is `"list"`, `"name"`, `"shield"` or `"X"`. An `item` under it is a line of the open list, as Blender writes it: F is for Fake User, 0 for no user. Blender opens that list over the panel, and the page puts it between the rows.
  - The export window has buttons that are `stacked`, a `warning` sign behind a box, and a menu with `plus`, for the presets (`point: "plus"`).
  - Two rows are only in the Material tab. `slots` is the list of slots: each has a `name` and the `color` of its material, or neither when it is empty, and `chosen` is the place of the active one, counted from 0. Its `point` is `"plus"`, `"minus"` or the name of a slot. `material` is the row with the name below the list, with `users` when there is more than one. When it is empty, the row is the button New. Its `point` is `"name"`, `"users"` or `"New"`. In this tab a `number`, `color` or `node` has the small dot of its input before it, and `point: "dot"` rings that dot.
  - `solutions/panels.py` reads the rows from Blender, and `assert_panels` compares label, value, order and every `more`. Tabs that Blender draws with its own Python scripts are run on a layout that writes down the rows. So the labels are the scripts' own. The inputs of the Array node group come from its interface, and `is_input_visible` of the modifier says which show. A script that does the steps one after another uses `panels.Follow`: `seen` compares the step that was just done, and `done` fails when a panel was never compared. `Replay.step` does the same, and its `shown` is for a setting that the picture of the model leaves out. The panels of Mirror, Subdivision, Shrinkwrap and Armature are drawn in C++: their labels and order are copied from the source of 5.2.6 into `DRAWN_IN_C`, so after an update of Blender compare that list again. The inputs of the Background and Principled BSDF nodes follow `ui_node_draw_input` in node_templates.cc. Which inputs of Principled BSDF are in which of its panels is copied in `PRINCIPLED`. The list of slots, the row of the material and the rows of an empty Image Texture are copied from the same source. The rows of an action, of its slot and of the presets come from the same source, and `panels.py` names the functions. How a number is written follows `but_build_drawstr_float` in the same source.
  - The export window is drawn by the `draw` of Blender's own FBX add-on, with the values of an operator that is really called and writes nothing. `default_closed` of each panel in it says which are open at first. `shipping.prove_window` reads the settings from the texts of the steps, one after another. The rings must be round what the text names, and in the end the window must have the settings with which the proofs export. A new way to say something there needs a pattern in that function.
  - In level 7, `acting.follow` does the clicks in the panel Animation too, and says what a step uses of it. The rings must be the same. With `before: true` the panel is compared right before the click on X.
  - Not proven, because Blender draws no panel without a window: how the rows lie beside each other, which panels of the Properties editor are open, the small icons in the title of a modifier, the pictures on the tabs, the rows that are copied from the C++ source, the little ball of a material (Blender renders it, the page gives it the Base Color), and GPU Compute as Device on a computer that has a graphics card for it.
- `steps[].nodes` is the Shader Editor when the step is done. `NodeStrip.tsx` draws it under the 3D view, where the Shading workspace has it, and `web/src/lib/nodes.ts` has its sizes. Each node has the rows that the lesson needs, and `more` when Blender has others. `at` is only where the page draws it. `point` puts a blue ring round a row, a title (no second name), or `Pos`, `Stop color` and `Stop 0` of a Color Ramp; with both ends of a wire in it, the wire is blue too. The drawing has one size for the whole lesson. `nodes_of()` in `common.py` reads the names, values and wires from Blender, and `assert_nodes` proves those of a step. Blender does not say which stop of a ramp is chosen, so `chosen` is not proven.
  - With `path` (object, modifier and node group) it is the Geometry Node Editor. There a wire has the color of its dot and is dashed for a `field`, a dot has a `shape`, a row can have a dot on both sides (`both`), take several wires (`many`), have three `numbers` or show its value without a name (`bare`), and a title has a `tint`. Two nodes of one kind have the names of Blender, such as `Random Value.001`, and `title` is what stands on them. `geometry_nodes_of()` reads all of this, and `assert_nodes` takes the object in place of a material.
- `steps[].uv` is the UV Editor when the step is done, for a step in the UV Editing workspace. `UvEditor.tsx` draws it at the left of the 3D view, each with half of the room, as that workspace has them. `goal` and the actions of `make` can have it too. It names a `map` (one of `uvs`) and an `image` (one of `images`) that is open behind the map. An empty object is an empty editor: the model has no UV map yet. `stretch: true` is UV Stretch while no face is stretched, so all are blue. What is selected comes from `select` and `selectMode`: `web/src/lib/uv.ts` works out the faces, edges and points on the map from the same groups as the 3D view. In Object Mode the map is gray lines. The square has one size for the whole lesson, small enough for every map of its steps. A new map fades in over the old one. `assert_uv` in `common.py` compares the place of every corner on the map, the selected corners, edges and faces, and the picture with Blender. `chosen` is the picture that a step picks by hand.
- Blender shows the faces that are not selected in the UV Editor only while UV Sync Selection is on. It is in a new file, so the page draws all faces. `prove_facts` of 3-03 proves both: with it Select All reaches 6 faces of a cube with only its top selected, and without it 1. Three things in this editor can't be read by a script. That it opens the picture of the active Image Texture node by itself is taken from Blender's source, and `assert_uv` only proves which node that is. The blue of UV Stretch is proven only by the angles of the faces. The colors and widths of the lines come from Blender's theme and source.

### Several objects

A lesson about several objects joins them into the one mesh of `build.json`, each as its own group of faces, and names those groups in `objects`:

```json
{ "v": 1, "faces": [], "groups": { "red": [0, 1], "blue": [2, 3], "floor": [4] }, "objects": ["red", "blue"], "shapes": {} }
```

- `objects` is optional: a list of different names. Each is a group of faces, or a name in `objectGroups`, which maps it to the groups it is made of: `{ "crate": ["wood", "iron"] }`. Such a name is no group itself, a group is in one object only, and a build with a rig can't have it. For `export_build`, give `objects` as a dict. `objectFaces` in `web/src/lib/objects.ts` gives the faces of an object. A build without it is one object, and its Object Mode steps have the line round the whole model, as before.
- With `objects`, an Object Mode step or action says which objects are selected with `select`, and which of those is the active one with `active`: `{ "mode": "object", "select": ["red", "blue"], "active": "blue" }`. The viewer draws a line round each selected object and none round the others. Without `select` nothing is selected.
- The line of the active object is the orange of the site, `#ff9a2e`. The other selected objects have Blender's darker `object_selected`, `#ed5700`. Blender's own `object_active` is `#ffa028`. Both were read from the theme of 5.2.6.
- `active` is optional and must be in `select`. Without it no object is active, as after a box select. After a click, name the clicked object in both.
- In an action, `active` belongs to its `select`: an action that gives `select` without `active` leaves no object active, and one that gives neither keeps both. An action that changes the mode while objects or faces are selected must give `select`, because the names mean something else in the other mode.
- In Edit Mode `select` names groups of faces, edges or vertices as in every build, and `active` is the object that is edited. The viewer then draws lines, points and seams on that object only, as Blender does. An action keeps it until the mode changes. Without `active` all objects have them. A build with a rig can't have it there: its Edit Mode is that of the bones.
- An object that a shape does not have yet, or no longer has, is folded like any other part. It then has no line.
- An object moves, turns or changes size between two shapes as every part does. A turn keeps its size on the way, see `between` above. With a rig, each vertex goes straight to its new place.
- `export_build` takes `objects` and refuses an object that shares a vertex with other faces. `assert_objects_selected` in `solutions/common.py` proves that a step or action selects exactly what is selected in Blender at that point, and that its `active` is Blender's active object.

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

`assert_select_modes` proves the `selectMode` of every step and action in a lesson where only 1, 2 and 3 change it. `export_build` in `solutions/common.py` takes the edge and vertex groups as numbers of the mesh it exports, and sorts them. The solution script proves each one with `assert_group_selected`: it selects the parts on Blender's own model of a shape, the way the lesson says, and the group must be exactly that selection. Prove a group on a shape where its parts are unfolded, and a group that is selected before a bevel on the folded shape too, because only that one has the edge the learner clicks. `by_modifier` takes shape names and group names, and `assert_modifier_faces` proves each shape: the faces Blender shows of the object and that are not in its mesh must be exactly the ones the build names. `extension/tests/test_export_build.py` tests all three functions.

## The viewer

`web/src/components/viewport/` draws `build.json` the way Blender draws a mesh:

- `stage.ts` holds the three.js scene, the camera and the clicks, and no React. `model.ts` is the mesh in one look, or part way between two, and `drawing.ts` its colors, line widths and materials. The model keeps two surfaces: everything that is drawn, and that without what a modifier makes, which is what Edit Mode puts lines, points and a selection on. The scene is in Blender coordinates inside one turned group. It draws only when something changed.
- `Viewport.tsx` downloads the build and places the numbers. On the picture it only has the mode and, once the learner has turned the model, a button to reset the view. The padding of the scene's element is room for those two, which the model stays out of.
- The home page ends with the picture of the last lesson, 10-08. `web/src/app/opengraph-image.jpg` is the same picture at 1200 by 630 for links in chats. It is a copy: make it again when `final.webp` of 10-08 changes. Its address needs the real one in `blearn.config.json`.
- `web/src/lib/spread.ts` moves numbers apart that are too close. Each has a round tap area of 44 px, in pixels at every text size, and none lies over another. It runs at each drawing, so it moves them only as far as needed. `markLook.ts` is how the round mark inside that area is drawn: small on a phone, where the model is small, and larger from the `md` width on.
- `web/src/lib/frames.ts` turns a step into what the viewer shows: a shape, a mode, a selection and a view.
- `lens.ts` is the lens of the camera. A flat view is a very long lens from very far away, not an orthographic camera: that is less than a pixel off, and the way to it from the ordinary lens has no jump. A distance in `stage.ts` is that of the ordinary lens, and `lensAt` says how much further away the camera really stands.
- `web/src/lib/selection.ts` works out what is selected in a look that has a select mode, as Blender does: which faces, edges and corners turn orange in vertex, edge and face mode, and what a mode switch keeps (`passed`). It uses only the shape on screen and draws nothing. A look without a select mode uses `selectionAt` in `build.ts`, which knows faces only.
- `web/src/lib/objects.ts` says how much of each object's line shows in a build that names its objects. `objectOutline` in `drawing.ts` draws it, in the outer half of a wide line on the object's rim, as the line round the whole model is. A mask in the stencil buffer keeps the line off the object itself, so it also shows on another object behind it. Where something lies in front, the line is fainter, as in Blender.
- `pickedEdges.ts` draws the selected edges of a look with a select mode. Each edge has a color at each end, so in vertex mode it fades from a selected corner to one that is not.
- `web/src/lib/paint.ts` is what the faces of a shape look like in a build with paints. See Paints.
- `web/src/lib/canShow.ts` says whether the build has every shape and group the picture names: the frame, the ghost, the highlight and the animation. If not, the viewer says that the model could not be shown. Drawing a missing name throws inside an effect, which takes the whole page down, so check anything new that the viewer draws from a lesson there too.
- `web/src/lib/timeline.ts` turns a part's `make` into a timeline of actions, each with the frame it starts and ends with. It also says which action a time falls in and how the main action repeats. All of it is pure.
- `stepChange` in the same file makes a timeline of one action from the step before to a step. It is null when the learner would see no difference. On arrival the camera starts from where it is, never with a cut to the view of the step before. A step that only changes the view plays only when the camera is in the view of the step before, as after Next. After Back from another view the camera just glides to the step. Watch again plays the change from the view of the step before.
- `usePlayer.ts` plays a timeline, and starts by itself as soon as there is a picture. `LessonView` holds the player and hands it to the viewer and the open part. React renders again only when the status or the action changes. The picture and the bar (`ScrubBar.tsx`) follow the time through `subscribe`. Taken to the end with the bar or the End key, the player is done, as if it had played to there. While the learner holds the bar it only waits at the end (`held` of `seek`), so the bar stays under the finger until they let go.
- While an animation plays, the camera follows it through `Stage.turn`, so dragging the bar back turns the camera back. If the learner turns the model, their angle stays until the next action that changes the view, and that one starts from their angle. The same goes for a model they turned before the animation.
- With reduced motion nothing glides. A part starts at once and shows each action as it is when it is done, one after another (`inSteps`), and the main action does not repeat. A step's change shows the step before, then this one. The camera jumps.
- The dashed outline (`Stage.setGhost`) shows what is left to make. On a step it is there up to the last step that shows the goal (`ghostForStep`): after that nothing is left to make. It leaves out what lies on a line of the shape on show. In a part's animation it shows only while the main action repeats. With a rig, bones have dashes only while the body stands in the same pose as in the goal.
- The camera fits the largest shape of the lesson, so the picture does not jump between steps. A step with a `closeup` is the exception. Its box is `boxRound` in `web/src/lib/build.ts`.
- Orange `#ff9a2e` means selected and blue `#4772b3` the control that is on.

## The lesson list

`/learn` lists the whole course: `web/src/components/LessonList.tsx` shows the levels, each with its lessons under it.

- `web/src/lib/allLessons.ts` has the text of all lessons, over a megabyte. The pages read it on the server and give a component only what it shows. A component for the browser must not import it, not even through another file: before, every page sent all lessons along. `allLessons.test.ts` follows the imports. Only the result page needs them all in the browser. Types and small helpers are in `lessons.ts`.
- A lesson has its text beside the picture from a width of 768 pixels, because a learner has Blender in the other half of the screen. The text is 20rem wide there, and 26rem from 1024 pixels. In a smaller window the text is under the picture, and the picture gives way before the text has no room.
- `HomeModel.tsx` is the brazier of 2-11 on the home page, with the same `Viewport` as a lesson. A click on a number plays how the part is made. The model does not turn, so its numbers stay under the mouse. Below 1024 pixels it is not there and nothing of it is downloaded.
- `web/src/lib/course.ts` holds the nine levels (`LEVELS`) and is pure: `groupByLevel` puts the lessons under them, `nextLesson` is the first one that is not passed, and `countPassed` counts. The Start or Continue button on the home page uses `nextLesson` too.
- A level without lessons is listed and says so. A lesson whose `level` is not in `LEVELS` would not be listed, so a test checks the real lessons.
- Nothing is locked. The next lesson is the blue row.
- `usePassed.ts` reads the passed lessons in the browser. Until then no row says whether it is passed.
- The page gets `LESSON_ROWS` from `lessons.ts`, only what a row shows, so the full lessons are not sent for it.

The search field above the list (`SearchField.tsx`, `web/src/lib/search.ts`) finds a lesson by its number, title, level, "why" and goal. Those last two go only to this page (`LESSON_ROWS_WITH_WORDS`).

## The Keys page

`/keys` lists the keys that come back in many lessons, with the lesson that teaches each one. The list is `web/src/lib/keyList.ts`, written by hand. Its test opens the lesson and looks for the key, so a key can't point to a lesson that no longer has it. Add a key there when a lesson teaches one that the learner will need again.

`/modifiers` does the same for all modifiers of Blender 5.2, from `web/src/lib/modifierList.ts`. A row leads to its lesson, or to the manual when no lesson teaches it. `extension/tests/test_modifier_page.py` compares the names with Blender. When a new lesson teaches a modifier, change its row from `other` to `taught`. Both pages share the button Keys in the navigation.

In its search field, typed keys ("g", "ctrl+b") find only the rows with those keys, and other words are looked for in the texts (`findKeys`). `also` holds the names that Blender uses and the row does not, such as "undo".

## The free resources page

`/resources` lists free things on other sites. It is static: the entries are in `web/src/lib/resources.ts`, in the groups of `RESOURCE_GROUPS`, and the page only draws them.

- Add an entry only after reading, on its own site, the words that make it free. `terms` says what "free" means there and no more than was read. Leave out free trials, and sites where a beginner can't tell the free part from the paid part.
- Link to the official page, without tracking codes. A test fails on a link that is listed twice, is not https or has a query, on an empty text and on an empty group.
- Prefer the 5.2 address of a manual page.
- Nothing checks that the links still work. Open them now and then.

## The lesson page

A lesson is a row of screens, one at a time: start, one per step, common mistakes, your turn, review. Each has the model, a text, and Back and Next. The page is as tall as the window and does not scroll; the text scrolls inside. The site's own navigation is not there.

- `web/src/lib/flow.ts` makes the row (`screensOf`), and leaves out a screen the lesson has nothing for. It also has the name of a screen and what is saved for it. It is pure.
- `LessonView.tsx` holds the state: the screen, the step's change, the open part, the player and the open hints. The viewer is the same element on every screen and in every window size, so it never starts again.
- `components/lesson/ScreenText.tsx` picks the text of a screen: `StartScreen`, `StepScreen`, `MistakesScreen`, `ExerciseScreen` or `ReviewScreen`. `ScreenText.test.tsx` goes through every lesson and fails when a part of it has no place, or when a lesson gets a key that the test does not know.
- `TopLine.tsx` is the way back to the lessons, the name of the screen and the progress line. The name opens `ScreenList.tsx`, every screen to jump to. When the text is large for the window, the way back is only its arrow.
- `BottomBar.tsx` is Back and Next. A small arrow on it says that the text goes on below (`useMoreBelow.ts`).
- The layout is only CSS. The picture is above the text, with the same share of the height on every screen. From 768 px (`md:`), and on a phone on its side (`beside:` in `globals.css`), it is beside the text.
- When a part's animation ends, its last picture stays until the part is closed (`restFrame` in `timeline.ts`): the text is about that picture, and the step may have another object selected. The numbers are then those of that picture's shape, so a shape that only a part ends with has to be in the `models` of its own part and of every other that is true there. A test asks for at least one.
- Only the steps have numbers on the model. A part keeps its number through the lesson. While an animation plays the numbers are hidden: not drawn, not tapped and not reached with Tab. A part opened from its number gives the focus to its text, and closing it gives the focus back to the number.
- On the last screen Next lesson takes the place of Next. In the last lesson of the course it is All lessons.
- Next, Back and the way out ignore the second tap of a double tap: a press within half a second of the screen's arrival (`isSecondTap` in `flow.ts`). They also ignore Enter while it is held (`isHeldKey`), so key repeat does not run through the screens.
- Under the picture a line says that the numbers can be tapped, until one was tapped in this browser (`web/src/lib/tapped.ts`). The line has its room on a step from the start, and its words come with the numbers, so the text under it does not move.

What a tap does:

| Tap | What happens |
| --- | --- |
| A number, or the model near a part | Opens the part. Its text takes the place of the step's (`PartScreen.tsx`), and how it is made plays at once |
| The picture while a part plays | Pauses, and plays again |
| The open part's number, after the end | Plays it from the start |
| Close, Esc, or Back to step N in the bottom bar | Ends it and goes back to the step the learner is on |
| Next, Back, or a screen in the list | Shows that screen. A step plays what it changes |
| Watch again on a step | Plays that change once more |

- Each screen is an entry in the browser's history (`placeInHistory` in `flow.ts`), so Back and Forward of the browser go through the screens. The address stays that of the lesson. An address with a step after `#`, such as `/learn/2-03-extrude#s5`, opens at that step.
- Move the focus only when it was lost, and only when something had it. Safari gives a tapped button no focus, and focusing the text then draws a blue ring round it.

## Screen reader and keyboard

- `web/src/lib/spoken.ts` turns what the page draws into words: keys, the rows of a panel, nodes, the Timeline. A new kind of row or picture needs its words there, and `reader.test.tsx` listens to the pages.
- After Next, the `role="status"` line at the end of `LessonView` says the whole step, because the focus stays on Next.
- The model takes the focus: arrow keys turn it, + and - zoom.
- The Tailwind variant `low` is for a narrow and low window, such as a page at 400%. There a lesson scrolls instead of filling the window.
- The first Tab of a page shows "Skip to content". So each page with `SiteNav` has `id="content"` on its `main`.

## Rules worth knowing

- One press of Check my work is one `one_press()` (`extension/blearn/press.py`). In it a mesh that a rule opened stays open for the next rule, and what a function marked `@kept` worked out is not worked out again. So a rule must never change a mesh it got from `_open_mesh` or `_open_shown`, must not move the timeline, and must copy what it needs from `to_mesh()` before the next call. Outside a press nothing is kept.
- `extension/blearn/arrays.py` has a mesh as numpy arrays. Use it for whatever looks at every face or edge: a loop in Python takes seconds on a sculpt. With a model of 200,000 to 400,000 faces most lessons answer in 1 to 3 seconds, 10-03 in about 6 and 10-08 in about 8.

- A rule never ends in a Python error, whatever the scene is, and never changes the file. `extension/tests/test_fairness.py` runs every check of every lesson in an empty scene, with other kinds of objects under the right names, with a scale of 0, with hidden objects and in Edit Mode. It finds new lessons by itself. A new key of a check that names an object belongs in one of the lists at its top.
- The rules of lights and camera judge what a render shows. Something hidden with H still renders, and something switched off with the camera icon does not.
- `material_slots` counts different materials: one material in four slots is one.
- `ground_contacts` counts the separate places an object rests on. The floor is the object's own lowest point, not the grid, so a table that was moved or lifted still passes. Its text must not promise more than that. With `min_length`, the legs must be at least that long.
- `top_coverage` looks at the faces that point up and measures how much of their area lies at the object's highest level. It passes when that share is `at_most` or less, with a slack of 0.1%. A flat table is 100%, the bench 12.5%. In 2-03 the limit is 0.2, because pulling up both long edges gives exactly 25%. Don't set a limit that a likely mistake lands on. With `min_height` the part must rise that far above the seat, and with `along_long_side` it is one piece along a long edge.
- `top_parts` counts the separate parts at the object's highest level, the opposite of `ground_contacts`. With `min_height`, the parts must also rise that far above the next level that faces up.
- `top_parts_even` checks that those parts are equally wide with equal gaps. It needs the widths too: cuts that were made together and then slid keep equal gaps, and only the first and last part show it. With `both_ends`, the row must start and end where the object does. That catches one cut too many, which leaves equal widths and gaps and a flat end.
- All four ignore vertices that belong to no face.
- `sunken_panels` counts flat areas with a wall rising from every edge, on any side of the object. Joined faces in one plane are one panel, so three faces inset as one region count as 1. It judges what can be seen: points in the same place count as one and faces without area are ignored, so a cancelled extrude changes nothing.
- `panel_depth` measures how high those walls climb, in world space. In 2-04 the limit is 0.06 with a tolerance of 0.01, so the practice door's 0.04 fails.
- `no_crossed_faces` finds faces whose edges cross, as an inset that is too wide makes.
- When the two panel rules can't measure a shape reliably (crossed faces, walls on top of each other, a panel through the back), they say so with advice that is safe in every case. They never give a number the learner can't see on the model.
- `box_size`, `stands_on`, `stands_beside` and `turned_from` compare whole objects, for lesson 1-02. They measure where the faces are in the world and never read the location, rotation or scale. So an applied transform, or work done in Edit Mode, changes nothing. In a check, `other` is the object that `name` is compared with.
- They are relative: a pile that was moved, turned or lifted as a whole still passes. A box looks the same after every quarter turn, so `turned_from` knows 0 to 45 degrees only.
- `stands_beside` needs the two on one level, their sides running the same way within `max_turn` degrees, and at least half of the object in front of one side. Without the second, a turned crate passes with one corner against the side.
- An object that rests on an edge or a corner is called tilted, and the three rules that need it flat say which object it is.
- A limit that a text names passes at exactly that number. What Blender makes of a typed number is a little off (10 degrees become 9.9999), so a rule leaves a small margin.
- Blender works out no modifiers for an object that is switched off in the viewport or in a collection without a tick. `_open_shown` and `_open_result` then say what hides it, because the mesh without its modifiers would be judged wrongly.
- `object_exists` passes for any kind of object. With `mesh: true` it also fails for a curve, a surface or an empty, and its hint is shown then. When the name is missing, its message names an object whose name differs only in capitals or spaces, or whose mesh got the name. With `shown: true` it also fails for a hidden object.
- `round_shape` and `box_shape` measure a plain cylinder or box in the world, however it was made, turned or scaled.
- `alike_objects` counts the visible objects with the shape and size of the named one, itself included. A linked copy (Alt + D) does not count, because it shares its mesh. When a copy is only hidden, the message asks to show it with Alt + H, and `nothing_else` does not call that copy too many.
- `stands_free` fails when the named object, or one that is alike, overlaps another visible mesh. Objects that only touch pass. An open mesh has no inside: something in front of two walls passes, and something in a box without a lid fails.
- `nothing_else` fails for every object in the scene that is not in `names`, not one of the allowed `copies` (`{"Crate": 1}`), and not a camera or light. Hidden objects count. While a name is missing it says only that, so nobody is told to delete an object that just needs its name. With `plain: true` it also fails when a named object has a modifier that changes its shape, because an Array shows more objects than the scene has. A modifier for the shading, such as Smooth by Angle, may stay.
- The `material_` rules judge the material on the largest part of the object. They follow the wires back from the Material Output that is in use, never the names of nodes, and go through reroutes, node groups and mix nodes. A muted node or wire and the side of a mix that its Factor leaves out don't count.
- `material_texture` wants a texture behind the color of the surface shader. `material_ramp` wants a Color Ramp between the two, with `colors` stops that are not black, white or gray, that differ, and that both show in the middle of the range. With `look: "wood"` they must be brown, which is what the exercise of 3-01 asks for. A wire that starts at Alpha on a Color Ramp with solid stops carries one number, so it counts as no texture and no ramp.
- `material_setting` reads a number such as Metallic on that shader, and fails when a wire replaces it. The color and numbers under Viewport Display are not looked at.
- A Diffuse BSDF passes all of them: it counts as Metallic 0 and Roughness 1. Whether it should is an open question for the owner.
- `material_slots` wants a number of slots with a material in each, and `material_slots_used` a face on every slot that has one. An empty slot fails only the first.
- `material_look` judges one part of an object, a piece of the mesh that no edge joins to the rest. `at` is where its middle lies in the box round the mesh, from 0 to 1 along each axis. The part must look like `"iron"` (Metallic 0.9 or more, and some gray) or `"wood"` (Metallic 0.1 or less, and at least half brown). It knows neither the names of materials nor the order of slots. A color from an image is not judged. With `places`, the corners of the starter file, it also finds the part in a mesh that was turned, resized and applied.
- `no_doubled_vertices` fails when two vertices are closer than Merge by Distance's own default, so a mesh that was just merged passes. `no_holes` wants exactly two faces at every edge. Vertices in one place count as one there, so doubles alone leave no hole. More than two faces at an edge means a face inside the model or on top of another.
- `faces_outward` judges each joined piece by its volume, as Recalculate Outside does. An open piece has no inside, so there only faces that disagree with most of the others fail.
- `corners_in_place` asks that the mesh still has a corner at each listed place. It is what stops a sphere named Bowl from passing an exercise that repairs a model. The places are fitted to the box round the mesh, so Apply > Location and Apply > Scale are fine and extra corners inside the box are too. A mesh that was turned and then applied is fine too, and also one that was turned and resized along one axis, in either order, when the places hold the outer corners of the model (they do in 2-08, 2-10 and 3-02, and not in 3-03, 3-05 and 3-06). A mesh that was slanted fails, and so does anything added outside the box.
- `file_saved`, `file_later_version`, `file_beside`, `file_objects` and `file_unchanged` are about the saved file, for lesson 1-05. They read the path of the open file, the names of the files in its folder, and the names of the objects in one of those files. They never save, write, rename or delete, and they bring nothing into the open file: Blender lists the names of another file's objects without loading one, and that leaves no library behind and does not count as a change.
- A folder can't be asked for on someone else's computer, so the exercise asks for names. The first version must be `first` (`stack.blend`). The open file must have another name that starts the same way and ends in .blend, in the same folder. That takes what Save Incremental makes (`stack1.blend`) and what a learner types in Save As (`stack 2.blend`). Capital letters don't matter, because they don't on Windows.
- `file_objects` is what catches a first version that was saved again after the change. The file that is open can't be looked at this way, so with the first version open it says to open the second.
- `file_unchanged` reads `is_dirty`. Blender sets it when an action goes into the steps for Ctrl + Z. A click on an object does, so the exercise says to check right after saving. Check my work does not, and neither does N or picking the lesson, which is kept on the window manager.
- The hint of a check about a file is left out when there was no file to look at: all of them but `file_saved` while the scene has no file, and `file_objects` while its file is missing or is the open one (`no_file_to_judge`).
- `only_selected`, `objects_in_place`, `view_from` and `selection_fills_view` are for lesson 1-01. The first never names the wanted object in a message, because finding it can be the exercise.
- The last two read the view of the 3D viewport whose Blearn tab started the check (`context.space_data`). A view is not part of the scene. Without a viewport, in the camera view and in Quad View they fail and say so. `side_seen`, `view_problem` and `view_fill` do the work on plain values, so the tests also give them made-up views.
- `view_from` allows 10 degrees. `selection_fills_view` wants the point the view turns round inside the ball round the selection, and that ball at least a quarter of the view's longer side. Frame Selected leaves it at three quarters.
- The `array_` rules are for one piece that an Array modifier repeats. `array_modifier` wants one Array, switched on, with `count` copies in a line, and no setting that turns, resizes or scatters them. `array_in_a_row` measures what the modifier makes: from the first copy to the last the model must be as long as all copies together along `axis`, and no wider than one copy. So every way of setting the distance passes, and so does a model that is moved, turned or resized as a whole. `array_one_piece` counts the pieces without joining points itself, which is how it sees Merge. `array_no_inner_faces` finds a face that has more than two faces at every edge, as a closed end leaves in every joint. Copies that touch along one edge hide nothing.
- These four don't notice a model that was applied and given a new array. In 2-08 `corners_in_place` stops that: the mesh must still be the one drum.
- The collection rules look only at the collections of the scene, which are the ones the Outliner lists. A collection that no scene has, as Ctrl + G makes, counts as missing, and `collection_exists` says that it is in the file.
- `collection_holds` wants exactly the named objects directly in the collection, each in no other collection of the scene. An object in a collection inside it is not in it. Where the collection hangs does not matter: under the Scene Collection or inside `Collection`.
- `collections_apart` fails when one of the named collections is inside another of them. `all_shown` takes `names` of objects, `collections` or both, and names the first thing that hides one: a missing tick on the collection's own line, a closed eye on its line or on one above it, or an object's own eye. A tick is the collection's own, so one inside a collection without a tick can still be shown.
- `no_parents` fails for an object that is the child of another, as a drop on an object in the Outliner makes it.
- In a check, `collection` and `collections` name collections. While one is missing, the hint of every other check on it is left out, as for objects. A lesson without a `collection_exists` for that name keeps the hint: then it has to say how to make the collection, as in 1-06.
- `each` runs the rule in `check` on every object in `names`, with the other keys as its arguments, and names up to two problems. It keeps the list of checks short in a lesson with many objects.
- `objects_named` is `object_exists` for several meshes at once. Its list is `wanted` and not `names`, because the hint of a check with `names` is left out while one of them is missing.
- `own_meshes` fails for a linked copy, and calls the later one in the list the copy. `stands_on_grid` wants the underside at the height 0 of the world, unlike the rules above that compare two objects.
- A barrel can stand against a crate: `stands_beside` with `max_turn` 45 leaves out how its sides run.
- `slim_stem`, `hollow_bowl`, `stands_on_ground`, `height_and_width`, `face_budget` and `one_piece` are for a prop that the learner shapes freely. `slim_stem` compares the area inside the outline at 60 heights, so legs, squares and circles are measured alike. `hollow_bowl` looks from above and asks whether the model is all the way round a place 0.1 m above the floor it sees there.
- `no_ngons`, `no_doubled_vertices`, `no_intersecting_faces`, `no_holes`, `faces_outward` and `no_loose_parts` read the learner's mesh. With `modifiers` they read what the modifiers make of it.
- Load starter file never changes or removes the learner's objects. It warns when another visible mesh overlaps the new object, as the cube in a new Blender file does.
- `subdivision_modifier`, `shaded_smooth`, `faces_at_most`, `tight_ends` and `round_sides` are for a mesh under a Subdivision Surface modifier (lesson 2-09). The first wants exactly one, switched on, Catmull-Clark, with Levels Viewport from `min_levels` to `max_levels` and Render the same or higher, up to `max_levels`. `faces_at_most` counts the faces of the mesh itself, so it fails a mesh whose modifier was applied. `tight_ends` and `round_sides` measure the surface the modifiers make, in the object's own axes. `tight_ends` cuts it at a tenth of its size from each end of `axis` and compares the area of that cut with the outline seen along `axis`: a flat end with a tight edge fills at least 0.9 of it, a dome far less. `round_sides` compares that outline with the smallest rectangle round it, turned any way: an oval fills 0.79 of it, a shape with corners nearly all, and the rule passes up to 0.9.

## Show me

A failed check that knows where its problem is gets the button Show me in the panel. It selects that place and brings it into view. The rules still only read. This button is in `show_me.py`. What it says, such as "press Alt + Z to see through it", stands under the button too until the next Check, because the bar at the bottom of the window is easy to miss.

- **A place comes from the rule itself.** A rule fails with `Fault(detail, place)` from `places.py` instead of `(False, detail)`. It still unpacks as two values, so no caller has to know. `mesh_at`, `points_at`, `bones_at` and `objects_at` make a place from the parts that the rule counted for its message, so the two can't disagree. A rule about one object or bone as a whole, such as `scale_applied`, needs no code: its name in `places.WHOLE` says which key of the check to select.
- **No place, no button.** That is right for what is missing (an object, a hollow in a bowl, a corner that was deleted) and for what is not in the 3D viewport (files, render settings, nodes). A result says only `has_place`. No numbers of faces are kept, and none go into the result link.
- **The press runs the rule again**, because the mesh can have changed. When the problem is gone, it says so and changes nothing. In another mode it leaves that mode first and then looks once more, because only then does the mesh hold what was done there.
- With `modifiers`, a rule reads a mesh that can't be selected. Its parts are found again in the learner's mesh, by their order when the modifiers only move points and else by their place. When only a modifier made them, there is no button.
- Some places are where something is missing and not what is wrong: `relief`, `parts_at`, `rings_between` and `rings_round` show the part they looked at, and `ground_contacts` what the object rests on. `one_piece` takes the largest piece for the model and shows the others.
- Hidden objects, faces and bones stay hidden, and so does what is outside Local View. The report says what to press. Linked objects and unselectable ones get a report too.
- **The view.** For whole objects and bones it is View > Frame Selected. For parts of a mesh, that would go so close to a small face that the learner no longer knows where it is. So most of the model stays in the picture, and the view turns to the side that the faces look to. When the model itself covers every selected part, as with a face inside it, the report says to press Alt + Z.
- The panel picks a lesson from a menu of levels, each with a menu of its lessons. One list of all lessons did not fit on a small screen.
- It is one step for Ctrl + Z. From a brush mode into Edit Mode it is two, or an undo would take brush strokes back. Blender's own undo keeps which object is selected when a step leaves Edit Mode of a mesh. So after one Ctrl + Z, the shown object can still be the selected one.
- With Lock Camera to View on, Frame Selected would move the learner's camera, so the view then stays.
- `extension/tests/test_show_me.py` presses the button for each kind of place, in odd scenes, and for every failed check of every lesson. A new rule that has a place belongs in `WITH_A_PLACE` there or in `places.WHOLE`.

## What the browser remembers

Everything is in `localStorage`. Missing, corrupt or blocked storage reads as empty.

| Key | Value |
| --- | --- |
| `blearn:progress:v1` | Passed lessons, by lesson id |
| `blearn:srs:v1` | The review cards of passed lessons and when each is due, by lesson id and place in `cards` (`2-03-extrude:0`) |
| `blearn:step:v1` | The place each lesson was left at, by lesson id: a step id, or `start`, `mistakes`, `exercise` or `review`. A place the lesson no longer has is ignored |
| `blearn:ticks:v1` | What is ticked in the Unity list of each lesson, by its text |
| `blearn:tapped:v1` | There once a number on a model was tapped |

The page Review (`ReviewApp.tsx`) asks the cards that are due, one at a time. A pass adds the cards of its lesson. A card that was known comes back after 1 day, 4 days and then ever later, and one that was not known comes again in the same round (`srs.ts`). The home page says how many are due. Both read the deck again when the learner comes back to an open tab, and a card that was answered in another tab leaves the round.

Next keeps the pages from before in the document, hidden (`cacheComponents`). So their state is still there after Back, their effects run again, and an `id` or a radio `name` that two pages share must come from `useId`.

"Keep your progress" under the list of lessons saves all of this but the last key to a file (`backup.ts`). Loading such a file adds to what the browser has and removes nothing: a pass stays a pass, and a card keeps the schedule that has come further: more lapses first, then more good answers. The file is read by the same functions as the storage, so a damaged part counts as empty.

## Result link

The extension opens `<siteUrl>/r#v1.<base64url>`. The last part is the unpadded base64url of this JSON in UTF-8:

```json
{"v":1,"lesson":"2-03-extrude","passed":4,"total":5,"checks":[1,1,1,0,1],"ext":"0.1.0","blender":"5.3.1","at":1766563200}
```

- `checks` has one 0 or 1 per lesson check, in lesson order.
- `at` is in Unix seconds.
- The part after `#` stays in the browser and never reaches a server.

`contract/result-link.vector.json` holds one payload and its fragment. The Python encoder and the TypeScript decoder are both tested against it.
