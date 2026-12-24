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
| `lessons/<id>.json` | `extension/blearn/lessons/<id>.json` |
| `lessons/assets/<id>/*.blend` | `extension/blearn/lessons/assets/<id>/` |
| `siteUrl` in `blearn.config.json` | `extension/blearn/config.json` |

`web/public/lessons/` and `extension/blearn/lessons/` belong to the sync script. It deletes any file there that has no source, so keep hand-written files out of them.

The script validates every lesson before it writes anything. Copies are compared byte for byte, so `.gitattributes` fixes line endings to LF.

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
    { "id": "leg", "label": "Leg", "at": [-0.925, -0.6, 0.35], "also": [[0.925, 0.6, 0.35]], "how": "…", "key": "E", "menu": "Face > Extrude Faces", "step": "s4" }
  ],
  "mistakes": [ { "problem": "…", "fix": "…" } ],
  "exercise": "…",
  "starter": "starter.blend",
  "checks": [
    { "rule": "ground_contacts", "label": "Touches the floor in 4 places", "name": "Table", "count": 4, "hint": "…" }
  ],
  "hints": ["…", "…", "…"],
  "cards": [ { "q": "Extrude hotkey", "a": "E" } ]
}
```

- `key` and `menu` are optional on steps and hotspots.
- `hotspots[].step` is optional. When present, it must equal a `steps[].id`.
- `hotspots[].at` is a point on the goal model in Blender world coordinates (Z up, metres).
- `hotspots[].also` is an optional list of extra pick points in the same coordinates. They get no dot. A click on the model selects the hotspot whose `at` or `also` point is nearest, up to 0.5 m away, so spread enough points that every part of the model answers a click.
- `steps[].view` is optional. `"below"` starts the camera under the model. Without it the camera starts above.
- In a check, every key other than `rule`, `label` and `hint` is passed to the rule as a keyword argument. `label` is required and `hint` is optional.
- `hints` has exactly 3 entries.
- `model` values are file names inside `lessons/assets/<id>/`.

## Table geometry for 2-03

Blender coordinates, in metres:

- The starter is a mesh named `Slab`: a box from x -1 to 1, y -0.6 to 0.6 and z 0.7 to 0.8.
- It is cut into a 3 by 3 grid on top and bottom. The cut lines sit at x = ±0.85 and y = ±0.45 and run all the way round, so every face is a quad.
- The four bottom corner faces are 0.15 by 0.15. The finished table extrudes them down 0.7, so the feet sit at z = 0.
- Scale is (1, 1, 1).

Files in `lessons/assets/2-03-extrude/`:

| File | Contents |
| --- | --- |
| `slab.glb` | The starter slab |
| `select.glb` | The slab with the four bottom corner faces in a bright accent material |
| `goal.glb` | The finished table |
| `starter.blend` | Only the `Slab` object |

## Result link

The extension opens `<siteUrl>/r#v1.<base64url>`. The last part is the unpadded base64url of this JSON in UTF-8:

```json
{"v":1,"lesson":"2-03-extrude","passed":3,"total":4,"checks":[1,1,1,0],"ext":"0.1.0","blender":"5.3.1","at":1766563200}
```

- `checks` has one 0 or 1 per lesson check, in lesson order.
- `at` is in Unix seconds.
- The part after `#` stays in the browser and never reaches a server.

`contract/result-link.vector.json` holds one payload and its fragment. The Python encoder and the TypeScript decoder are both tested against it.
