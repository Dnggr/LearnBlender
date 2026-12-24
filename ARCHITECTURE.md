# Architecture

## One lesson file feeds both sides

The lesson file is the centre of the project. Four parts connect to it or to each other:

- **Lesson file** (`lessons/<id>.json`) holds the steps, hotspots, exercise, hints, cards and checks.
- **Solution script** (`solutions/<id>.py`) builds the correct model in Blender, proves the checks can be passed, and exports the 3D models.
- **Website** (`web/`) shows the lesson and its 3D models, and saves progress in the browser.
- **Blender extension** (`extension/blearn/`) loads the starter file, checks the scene offline, and says what to fix.

What moves between them:

- Lesson file to website: text, steps and hotspots.
- Lesson file to extension: checks and hints.
- Solution script to website: 3D models. It also makes the starter file for the extension.
- Extension to website: a result link.

Because the text and the checks come from the same file, they can't drift apart.

## Never edit the copies

`npm run sync` copies the sources into `web/` and `extension/`. The copies are committed because Vercel can't run Blender. Edit the source, run the sync, and commit both. `npm run sync:check` must pass.

| Source | Copy |
| --- | --- |
| all of `lessons/*.json`, sorted by `level` then `order` | `web/src/generated/lessons.json` |
| `lessons/assets/<id>/*.glb` | `web/public/lessons/<id>/` |
| `lessons/assets/<id>/build.json` | `web/public/lessons/<id>/build.json` |
| `lessons/<id>.json` | `extension/blearn/lessons/<id>.json` |
| `lessons/assets/<id>/*.blend` | `extension/blearn/lessons/assets/<id>/` |
| `siteUrl` in `blearn.config.json` | `extension/blearn/config.json` |

`web/public/lessons/` and `extension/blearn/lessons/` belong to the sync script. It deletes any file there that has no source, so keep hand-written files out of them.

`npm run build:extension` writes two more generated files to `web/public/downloads/`: the zip, and `blearn-files.json` with the SHA-256 of every file in it. `npm run sync:check` compares those hashes with `extension/blearn/`, so it also fails when the zip is older than the extension.

The script validates every lesson and its `build.json` before it writes anything. Copies are compared byte for byte, so `.gitattributes` fixes line endings to LF.

## Lesson JSON

```json
{
  "id": "2-03-extrude",
  "level": 2,
  "order": 3,
  "title": "Extrude: build a table",
  "manual": "https://docs.blender.org/manual/en/5.2/…",
  "why": "Two sentences, including where it shows up in a game.",
  "goal": { "model": "goal.glb", "caption": "One sentence." },
  "steps": [
    { "id": "s1", "text": "…", "key": "Tab", "menu": "…", "model": "slab.glb", "view": "below" }
  ],
  "hotspots": [
    { "id": "leg", "label": "Leg", "at": [-0.925, -0.6, 0.35], "also": [[0.925, 0.6, 0.35]], "models": ["goal.glb"], "do": ["…", "…"], "how": "…", "key": "E", "menu": "Face > Extrude Faces", "step": "s4" }
  ],
  "mistakes": [ { "problem": "…", "fix": "…" } ],
  "exercise": "…",
  "exerciseModel": "bench.glb",
  "starter": "starter.blend",
  "checks": [
    { "rule": "ground_contacts", "label": "Rests on 4 feet of equal length", "name": "Bench", "count": 4, "hint": "…" }
  ],
  "hints": ["…", "…", "…"],
  "cards": [ { "q": "Extrude hotkey", "a": "E" } ]
}
```

- `key` and `menu` are optional on steps and hotspots.
- `hotspots[].step` is optional. When present, it must equal a `steps[].id`.
- `hotspots[].models` is an optional list of the model files the hotspot is true for. Each one must be the goal model or a step's model. Without it, the hotspot belongs to the goal model only.
- A step shows every hotspot that is true for its model. The ones whose `step` is that step stand out. Give every step's model at least one hotspot.
- `hotspots[].at` is a point in Blender world coordinates (Z up, metres). It must lie on every model in `models`. The solution script checks this.
- `hotspots[].also` is an optional list of extra pick points in the same coordinates. They get no dot. A click on the model selects the hotspot whose `at` or `also` point is nearest, up to 0.5 m away, so spread enough points that every part of the model answers a click.
- `hotspots[].do` is an optional list of 1 to 5 short actions that make the part, complete on their own and true on every model in `models`. The part card shows them as a numbered list first, then `how`, which should then only give the reason in a sentence or two. Leave it out for a part the learner does not make, such as the starter slab.
- `steps[].view` is optional. `"below"` starts the camera under the model. Without it the camera starts above. Choosing another step always goes back to that step's view, and so does the viewer's Reset button.
- In a check, every key other than `rule`, `label` and `hint` is passed to the rule as a keyword argument. `label` is required and `hint` is optional, but give every check one: the result page has nothing else to show.
- The hint of a failed check is left out when its object is missing or not a mesh, except for `object_exists`. The rule could not look at anything, so its advice would be wrong.
- The exercise asks for a different model from the one the steps build, and the finished follow-along model must fail its checks. Otherwise copying the steps would pass. The solution script asserts this for every lesson.
- `exerciseModel` is an optional `.glb` of what the exercise asks for. Your turn then has a button that shows it in the viewer, without hotspots. The button takes its wording from the `name` of the `object_exists` check, so "Bench" gives "See the bench in 3D".
- `hints` has exactly 3 entries, for the exercise: the idea, the method, then nearly the answer.
- `model` values are file names inside `lessons/assets/<id>/`.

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
| `slab.glb` | The starter slab |
| `select.glb` | The slab with the four bottom corner faces in a bright accent material |
| `goal.glb` | The finished table |
| `bench.glb` | The finished bench, for the exercise |
| `starter.blend` | Only the `Slab` object, with nothing selected in its mesh |
| `build.json` | The bench's faces, with the shapes `slab`, `table` and `bench` |

## Build data

`build.json` holds a lesson's mesh in a form the site can blend from one shape to another. The solution script writes it from real Blender geometry. The viewer does not read it yet: it still loads the `.glb` files. A lesson without a `build.json` is still valid.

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

The solution script proves that each shape draws exactly the faces Blender builds for it (30, 46 and 54), that every face is in one group, and that two exports give the same bytes. `npm run sync` runs `validateBuild` on the file, and the site reads it with `web/src/lib/build.ts`, whose `parseBuild` checks the same rules in the browser. Change both together.

## Rules worth knowing

- `ground_contacts` counts the separate places an object rests on. The floor is the object's own lowest point, not the grid, so a table that was moved or lifted still passes. Its text must not promise more than that.
- `top_coverage` looks at the faces that point up and measures how much of their area lies at the object's highest level. It passes when that share is `at_most` or less, with a slack of 0.1%. A flat table is 100%, the bench 12.5%. In 2-03 the limit is 0.2, because pulling up both long edges gives exactly 25%. Don't set a limit that a likely mistake lands on.
- Both ignore vertices that belong to no face.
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
