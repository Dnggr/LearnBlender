# Blearn Phase 0 + Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship lesson `2-03-extrude` (build a table) end to end: a lesson page with a clickable 3D model that explains how each part is made, a Blender extension that checks the exercise offline, and a result link that ticks the lesson on the site.

**Architecture:** One lesson JSON file in `lessons/` is the only source for lesson text, hotspots and checks. A Python solution script builds the correct model in Blender, proves the checks pass, and exports the `.glb` stages the site shows. A sync script copies lessons and assets into `web/` (Next.js) and `extension/blearn/` (Blender add-on). The extension opens `<site>/r#<result>`; the site decodes the fragment in the browser and stores progress in `localStorage`.

**Tech Stack:** Next.js 16.5.0, React 19.3.1, Tailwind 4.3.3, Three.js ^0.187.0, Vitest ^4.1.12, ESLint ^10 (same versions as rulve) · Blender Python API (extension, `blender_version_min = "5.2.0"`) · Node 22 built-in test runner for root scripts.

**Spec:** `PLAN.md` (repo root). Reference code to copy from: `D:/programming/projects/_reference/rulve` (read-only clone of https://github.com/Dnggr/rulve).

## Global Constraints

- Scope is Phase 0 and Phase 1 only. Do not build Phase 2 features (`/learn` map, `/review`, backup panel, Show me button, other lessons).
- Folder layout: `web/` Next.js site (the Vercel root directory) · `extension/` Blender extension · `lessons/` one JSON file per lesson, the only source for text and checks · `solutions/` one Python script per lesson that builds the correct model.
- A build script copies `lessons/` into `web/` and `extension/`. Never edit the copies. Copies are committed (Vercel cannot run Blender) and `npm run sync:check` must pass.
- Next.js: read `web/node_modules/next/dist/docs` before writing Next.js code. This Next.js version has breaking changes versus older ones.
- Blender: use the 5.2 Python API only. `Action.fcurves` no longer exists. Installed locally: Blender 5.3.1 at `C:/Program Files/Blender Foundation/Blender 5.3/blender.exe` (5.2 is not installed; run everything through `scripts/run-blender.mjs`, which honours the `BLENDER` env var).
- Checks must work in Object Mode and Edit Mode, and never change the user's scene (mode, selection, active object, mesh data).
- Test every rule with Blender in background mode against one correct and one broken scene. Allow tolerances, never exact vertex counts.
- No backend, login, database or AI calls. Progress lives in `localStorage` under the `blearn:` prefix.
- Link the Blender Manual page in every lesson. If unsure of a hotkey or menu, write `VERIFY` in the text instead of guessing.
- Write original lesson steps and models. Do not paste outside tutorials.
- Lessons must read well on a phone (360 px wide) with Blender full screen on the PC.
- Reuse rulve's `srs.ts`, `ui.tsx`, `SiteNav.tsx`, `globals.css` and the Three.js scene/orbit setup from `CubeView.tsx`. Do not rewrite what already works; change names, storage keys (`blearn:` prefix), links and accent colour only.
- Extension: `blender_manifest.toml` with `id = "blearn"`, `version = "0.1.0"`, `blender_version_min = "5.2.0"`, `license = ["SPDX:GPL-3.0-or-later"]`, `maintainer = "Dnggr"`.
- Every task appends a dated entry to `AI_ACTIVITY.md` (what was built, what was tested) and ticks the items it finished in `CHECKLIST.md`.
- Commit locally on the current branch. Never push, never deploy.

## Shared Contracts

Every task works to these. They are repeated here so each brief carries them.

**Lesson JSON** (`lessons/<id>.json`):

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
    { "id": "s1", "text": "…", "key": "Tab", "menu": "…", "model": "slab.glb" }
  ],
  "hotspots": [
    { "id": "leg", "label": "Leg", "at": [-0.925, -0.6, 0.35], "how": "…", "key": "E", "menu": "Face > Extrude Faces", "step": "s4" }
  ],
  "mistakes": [ { "problem": "…", "fix": "…" } ],
  "exercise": "…",
  "starter": "starter.blend",
  "checks": [
    { "rule": "object_exists", "label": "An object named Table exists", "name": "Table" },
    { "rule": "scale_applied", "label": "Scale is applied", "name": "Table" },
    { "rule": "no_ngons", "label": "No faces with more than 4 sides", "name": "Table" },
    { "rule": "ground_contacts", "label": "Touches the floor in 4 places", "name": "Table", "count": 4,
      "hint": "The table should touch the floor in 4 separate places. Did you extrude every leg?" }
  ],
  "hints": ["…", "…", "…"],
  "cards": [ { "q": "Extrude hotkey", "a": "E" } ]
}
```

- `key` and `menu` are optional on steps and hotspots. `hotspots[].step` is optional and, when present, must equal a `steps[].id`.
- `hotspots[].at` is a point on the **goal** model in Blender world coordinates (Z up, metres).
- In a check, every key other than `rule`, `label` and `hint` is a keyword argument for the rule. `label` is required; `hint` is optional.
- `hints` has exactly 3 entries. `model` values are file names inside `lessons/assets/<id>/`.

**Table geometry for 2-03** (Blender coordinates, metres): the starter object is a mesh named `Slab`, a box spanning x −1…1, y −0.6…0.6, z 0.7…0.8, cut into a 3×3 grid on top and bottom (cut lines at x = ±0.85 and y = ±0.45, running all the way round so every face is a quad). The four bottom corner faces are 0.15 × 0.15. The finished table extrudes those four faces down 0.7 so the feet sit at z = 0. Scale is (1, 1, 1).

**Model stage files** in `lessons/assets/2-03-extrude/`: `slab.glb` (the starter slab), `select.glb` (the slab with the four bottom corner faces in a bright accent material), `goal.glb` (the finished table), plus `starter.blend` (contains only the `Slab` object).

**Result link:** `<siteUrl>/r#v1.<base64url>` where `<base64url>` is the unpadded base64url of the UTF-8 JSON payload:

```json
{"v":1,"lesson":"2-03-extrude","passed":3,"total":4,"checks":[1,1,1,0],"ext":"0.1.0","blender":"5.3.1","at":1766563200}
```

`checks` has one 0/1 per lesson check, in lesson order. `at` is Unix seconds. `contract/result-link.vector.json` holds `{ "payload": {…}, "fragment": "v1.…" }`; the Python encoder and the TypeScript decoder are both tested against it.

**Sync outputs** (`node scripts/sync-lessons.mjs`):
- `web/src/generated/lessons.json`: array of all lessons sorted by `level`, then `order`
- `web/public/lessons/<id>/*.glb`
- `extension/blearn/lessons/<id>.json` and `extension/blearn/lessons/assets/<id>/*.blend`
- `extension/blearn/config.json`: `{ "siteUrl": … }` from root `blearn.config.json`

## Review Focus

1. An object named `Table` exists but is not a mesh (an Empty, a Curve) or has no faces: every check reports a readable failure and nothing raises. (Task 2)
2. The user presses Check while still in Edit Mode with edits not yet written back to the mesh: checks read the live edit mesh, and mode and selection are unchanged afterwards. (Task 2)
3. The table is moved, lifted off the grid or rotated around Z: `ground_contacts` still counts 4, because the floor is the object's own lowest point. (Task 2)
4. A result link that is truncated, hand-edited, for an unknown lesson, or carrying the wrong number of checks: `/r` shows a plain error and writes nothing to storage. Corrupt or unavailable `localStorage` reads as empty. (Task 5)
5. The `.glb` fails to load or WebGL is unavailable (weak PC, old phone): the lesson text, steps and hotspot list still work and the viewer shows a fallback message. (Task 6)

---

### Task 1: Repo scaffold, lesson source and sync script

**Files:**
- Create: `.gitignore`, `README.md`, `CHECKLIST.md`, `ARCHITECTURE.md`, `AI_ACTIVITY.md`, `package.json`, `blearn.config.json`
- Create: `lessons/2-03-extrude.json`, `contract/result-link.vector.json`
- Create: `scripts/sync-lessons.mjs`
- Test: `scripts/sync-lessons.test.mjs`

**Interfaces:**
- Consumes: nothing.
- Produces: the lesson JSON (Shared Contracts), the result-link vector, and
  `export function validateLesson(lesson): string[]` (empty array = valid) and
  `export function syncLessons({ root, check = false }): { changed: string[] }` from `scripts/sync-lessons.mjs`.
  CLI: `node scripts/sync-lessons.mjs` writes the Sync outputs; `node scripts/sync-lessons.mjs --check` writes nothing and exits 1, listing the stale paths, when any copy differs from its source.

- [ ] **Step 1: Root files.** `.gitignore` covers `node_modules/`, `.next/`, `dist/`, `__pycache__/`, `*.blend1`, `.superpowers/`, `.env*`. Root `package.json` is `private`, `"type": "module"`, no dependencies, with scripts: `"sync": "node scripts/sync-lessons.mjs"`, `"sync:check": "node scripts/sync-lessons.mjs --check"`, `"test": "node --test scripts/"`. `blearn.config.json` is `{ "siteUrl": "http://localhost:3000" }`.
- [ ] **Step 2: Docs.** `README.md`: what Blearn is, the four folders, how to run each command, and that “Blearn” is a working name. `CHECKLIST.md`: three sections (Phases with every Phase 0 and Phase 1 item from `PLAN.md` as checkboxes, Bugs, Suggestions). `ARCHITECTURE.md`: the lesson-file-feeds-both diagram from `PLAN.md` in words, the Shared Contracts above, and the rule that copies are never edited. `AI_ACTIVITY.md`: a dated log, first entry for this task.
- [ ] **Step 3: Write the failing tests** in `scripts/sync-lessons.test.mjs` (Node `node:test`, each test builds a temp root with `fs.mkdtempSync`):

```js
test("validateLesson accepts the real 2-03 lesson", …)            // [] for lessons/2-03-extrude.json
test("validateLesson reports a hotspot whose step does not exist", …) // one message naming the hotspot id
test("validateLesson reports hints that are not exactly 3", …)
test("validateLesson reports a check without a label", …)
test("syncLessons writes lessons.json sorted by level then order", …)
test("syncLessons copies .glb to web/public and .blend to the extension, not the other way round", …)
test("syncLessons writes extension config.json with siteUrl", …)
test("syncLessons works when a lesson has no assets folder yet", …)
test("check mode reports a stale copy and writes nothing", …)      // edit a copy, expect changed.length > 0 and file untouched
test("syncLessons removes a copied lesson whose source was deleted", …)
test("result-link vector: fragment decodes to payload", …)        // 'v1.' + base64url, no '=' padding
```

- [ ] **Step 4: Run** `node --test scripts/` and confirm the tests fail because the module does not exist.
- [ ] **Step 5: Write `lessons/2-03-extrude.json`** to the Shared Contracts schema and the table geometry. Follow-along: load the starter slab, enter Edit Mode, switch to face select, select the four bottom corner faces, extrude 0.7 down, return to Object Mode, rename to `Table`. At least 5 steps, each `model` one of `slab.glb`, `select.glb`, `goal.glb`. At least 4 hotspots on the goal model (table top, a leg, a foot, the corner where a leg leaves the slab), each explaining how that part is made and pointing at its step. At least 3 common mistakes (for example: scaling in Object Mode without applying, extruding and cancelling with right-click leaves doubled vertices, extruding only three faces). Exercise: build the table again from a fresh starter slab without the steps, name it `Table`. Checks: exactly the four in Shared Contracts. Three hints, the last nearly the answer. At least 5 cards. Verify each hotkey, menu path and the manual URL against the Blender 5.2 manual online; anything you cannot confirm gets the word `VERIFY` in its text.
- [ ] **Step 6: Write `contract/result-link.vector.json`** with the Shared Contracts payload and its computed fragment.
- [ ] **Step 7: Implement `scripts/sync-lessons.mjs`** (Node built-ins only). It validates every lesson first and throws, listing every problem, if any lesson is invalid. Copies are compared byte for byte.
- [ ] **Step 8: Run** `node --test scripts/` (all pass), then `npm run sync` and `npm run sync:check` (exit 0).
- [ ] **Step 9: Commit** everything including the generated copies: `git commit -m "Scaffold repo, lesson 2-03 source and sync script"`.

---

### Task 2: Check rules and checker (extension core)

**Files:**
- Create: `extension/blearn/__init__.py` (empty `register()` / `unregister()` for now), `extension/blearn/rules.py`, `extension/blearn/checker.py`
- Create: `scripts/run-blender.mjs`
- Test: `extension/tests/run_tests.py`, `extension/tests/scenes.py`, `extension/tests/test_rules.py`, `extension/tests/test_checker.py`
- Modify: root `package.json` (add `"test:blender": "node scripts/run-blender.mjs extension/tests/run_tests.py"`)

**Interfaces:**
- Consumes: lesson JSON `checks` (Shared Contracts).
- Produces:

```python
# rules.py
Result = tuple[bool, str]   # (ok, detail). detail is "" when ok, else one sentence for the user
def object_exists(context, name: str) -> Result
def scale_applied(context, name: str, tolerance: float = 0.001) -> Result
def no_ngons(context, name: str) -> Result
def ground_contacts(context, name: str, count: int, tolerance: float = 0.01) -> Result
RULES: dict[str, Callable[..., Result]]   # keyed by the names above

# checker.py
def run_checks(context, lesson: dict) -> list[dict]
#   one entry per lesson["checks"] item, same order:
#   {"rule": str, "label": str, "ok": bool, "detail": str, "hint": str}   hint is "" when the check has none
def summarize(results: list[dict]) -> tuple[int, int]   # (passed, total)
```

  `node scripts/run-blender.mjs <script.py> [args…]` runs `blender --background --factory-startup --python <script.py> -- [args…]`, finds Blender from the `BLENDER` env var, then `C:/Program Files/Blender Foundation/Blender 5.2/blender.exe`, then `…/Blender 5.3/blender.exe`, prints which one it used, and exits with Blender's exit code. `extension/tests/run_tests.py` puts `extension/` on `sys.path`, runs every `test_*.py` beside it with `unittest`, and calls `sys.exit(1)` on any failure or error.

**Behaviour pinned by the spec:**
- `ground_contacts`: the floor is the object's lowest world-space Z. Take the vertices within `tolerance` of it and count connected groups (two such vertices are connected when an edge joins them). Fail detail: `Touches the floor in 3 places, needs 4` (`1 place` in the singular).
- `scale_applied` fail detail: `Scale is (2.00, 1.00, 1.00). Apply it with Ctrl+A > Scale`.
- `no_ngons` fail detail: `3 faces have more than 4 sides` (`1 face has`).
- `object_exists` fail detail: `No object named "Table" in this scene`. The other three rules return this same detail when the object is missing, `"Table" is a Curve, not a mesh` for a non-mesh, and `"Table" has no faces` for an empty mesh, where that applies.
- Rules read a mesh through `bmesh.from_edit_mesh` when the object is in Edit Mode and a temporary `bmesh` otherwise. They never call an operator, never switch mode and never write to the object.
- `run_checks`: an unknown rule gives `ok False`, detail `This lesson needs a newer Blearn extension (unknown check "x")`. A rule that raises gives `ok False`, detail `This check could not run: <error>`; the remaining checks still run.

- [ ] **Step 1: Write `scripts/run-blender.mjs` and `extension/tests/run_tests.py`**, then `extension/tests/scenes.py` with `reset()` (empty scene) and `make_table(legs=4, name="Table", location=(0,0,0), rotation_z=0.0, scale=(1,1,1))` that builds a slab plus `legs` separate leg boxes as one connected quad mesh using `bmesh` (no operators).
- [ ] **Step 2: Write the failing tests.**

```python
# test_rules.py: each rule gets a correct scene and a broken one
test_object_exists_ok / test_object_exists_missing            # detail == 'No object named "Table" in this scene'
test_scale_applied_ok / test_scale_applied_broken             # scale=(2,1,1) -> detail starts 'Scale is (2.00, 1.00, 1.00)'
test_no_ngons_ok / test_no_ngons_broken                       # dissolve to make one 5+ sided face -> '1 face has more than 4 sides'
test_ground_contacts_ok / test_ground_contacts_three_legs     # detail == 'Touches the floor in 3 places, needs 4'
test_ground_contacts_slab_only                                # legs=0 -> 'Touches the floor in 1 place, needs 4'
test_ground_contacts_moved_and_rotated                        # location=(3,-2,1.5), rotation_z=0.6 -> ok
test_ground_contacts_leg_within_tolerance                     # one leg 0.005 short -> ok; 0.05 short -> 3 places
test_rules_on_non_mesh                                        # Empty named Table: 3 mesh rules fail with '"Table" is a Empty…' style message, none raise
test_rules_on_empty_mesh                                      # mesh with no faces: readable failure, none raise
test_edit_mode_reads_live_mesh                                # 3-leg table, enter Edit Mode, add the 4th leg via bmesh.from_edit_mesh, do NOT leave Edit Mode -> ground_contacts ok
test_checks_do_not_change_scene                               # in Object and Edit Mode: obj.mode, selected objects, active object, vertex/face counts, selected-vertex set identical before/after all 4 rules

# test_checker.py
test_run_checks_real_lesson_passes                            # loads lessons/2-03-extrude.json, 4-leg table -> summarize == (4, 4)
test_run_checks_three_legs                                    # (3, 4); last result has the lesson's hint text
test_run_checks_unknown_rule                                  # detail mentions 'newer Blearn extension'
test_run_checks_rule_that_raises_does_not_stop_the_rest       # bad kwarg in one check -> that one fails, others still reported
test_results_keep_lesson_order_and_labels
```

  The article in the non-mesh message follows the type name: write it as `"Table" is not a mesh (it is a Empty)` if you prefer one fixed sentence; pin whichever you choose in the test and use it in all three rules.
- [ ] **Step 3: Run** `npm run test:blender` and confirm the tests fail because `blearn.rules` has no rules.
- [ ] **Step 4: Implement `rules.py`** (one shared private helper yields a read-only `bmesh` and the world matrix for a named object, or the failure `Result`).
- [ ] **Step 5: Implement `checker.py`.**
- [ ] **Step 6: Run** `npm run test:blender`: all pass, no Python warnings in the output.
- [ ] **Step 7: Commit:** `git commit -m "Add check rules and checker with background-mode tests"`.

---

### Task 3: Solution script and model assets for 2-03

**Files:**
- Create: `solutions/common.py`, `solutions/2-03-extrude.py`
- Create (generated, committed): `lessons/assets/2-03-extrude/slab.glb`, `select.glb`, `goal.glb`, `starter.blend`, and their synced copies
- Modify: root `package.json` (add `"solutions": "node scripts/run-blender.mjs solutions/2-03-extrude.py && node scripts/sync-lessons.mjs"`)

**Interfaces:**
- Consumes: `blearn.checker.run_checks(context, lesson)` and `summarize(results)` from Task 2; `scripts/run-blender.mjs`; `scripts/sync-lessons.mjs`; the table geometry and model stage files in Shared Contracts.
- Produces: the four asset files. `solutions/common.py` exports `repo_root() -> Path`, `load_lesson(lesson_id) -> dict`, `reset_scene()`, `export_glb(path, objects)`, `save_starter(path, objects)`, `assert_checks(lesson, expect_failed: list[str])` (raises `SystemExit(1)` with a readable report unless exactly the rules named in `expect_failed` fail) and `assert_hotspots_on_surface(lesson, obj, max_distance=0.05)`.

The script, run as `node scripts/run-blender.mjs solutions/2-03-extrude.py`, does this in order and exits non-zero on the first thing that is wrong:

1. Builds `Slab` exactly to the table geometry, saves `starter.blend` (only that object, scale (1,1,1)) and exports `slab.glb`.
2. Exports `select.glb`: the same slab with the four bottom corner faces assigned a second, bright material.
3. Extrudes those four faces down 0.7 the way the lesson teaches (a real extrude of the faces, so the mesh stays one connected quad mesh), names the object `Table`, exports `goal.glb`.
4. Proves the checks can be passed: `assert_checks(lesson, expect_failed=[])` on the finished table.
5. Proves the checks can fail usefully: builds a three-legged variant (extrude only three corner faces) and calls `assert_checks(lesson, expect_failed=["ground_contacts"])`; also asserts that result's detail is `Touches the floor in 3 places, needs 4`.
6. `assert_hotspots_on_surface`: every `hotspots[].at` in the lesson is within 0.05 m of the finished table's surface.
7. Asserts that every `model` named in the lesson (`goal.model` and each `steps[].model`) and the `starter` file now exist in `lessons/assets/2-03-extrude/`.

- [ ] **Step 1: Write `solutions/common.py` and `solutions/2-03-extrude.py`** with steps 4 to 7 in place and steps 1 to 3 not yet building anything. Run it and confirm it exits non-zero with a readable report (no object named `Table`).
- [ ] **Step 2: Implement steps 1 to 3.** glTF export: binary `.glb`, +Y up, apply modifiers, only the given objects, no cameras or lights. Give the table a plain light-wood material and the highlighted faces a strong orange so the stages read clearly in the viewer.
- [ ] **Step 3: Run** `npm run solutions`. Expected: exit 0 and a printed summary (checks 4/4, three-legged variant 3/4, hotspots on surface, files written). If a hotspot is off the surface, fix its `at` in `lessons/2-03-extrude.json` (the source), never the copy.
- [ ] **Step 4: Verify the exports.** Re-import `goal.glb` in a background Blender run (a one-off check inside the script is fine): one mesh, bounding box 2.0 × 1.2 × 0.8 within 0.001 after the Y-up conversion. Each `.glb` is under 200 KB.
- [ ] **Step 5: Run** `npm run test:blender`, `npm test` and `npm run sync:check`: all pass.
- [ ] **Step 6: Commit** script, assets and synced copies: `git commit -m "Add 2-03 solution script and model stages"`.

---

### Task 4: Extension panel, result link and zip

**Files:**
- Create: `extension/blearn/blender_manifest.toml`, `extension/blearn/lessons.py`, `extension/blearn/result_link.py`, `extension/blearn/ui.py`
- Modify: `extension/blearn/__init__.py` (real `register()` / `unregister()`)
- Create: `scripts/build-extension.mjs`
- Test: `extension/tests/test_result_link.py`, `extension/tests/test_addon.py`
- Modify: root `package.json` (add `"build:extension": "node scripts/build-extension.mjs"`)

**Interfaces:**
- Consumes: `run_checks`, `summarize` (Task 2); bundled `extension/blearn/lessons/*.json`, `lessons/assets/<id>/starter.blend` and `config.json` (Sync outputs); `contract/result-link.vector.json`; `extension/tests/scenes.py` `make_table`.
- Produces:

```python
# lessons.py
def all_lessons() -> list[dict]            # bundled lessons sorted by level, order
def get_lesson(lesson_id: str) -> dict | None
def starter_path(lesson: dict) -> Path | None
def site_url() -> str                      # add-on preference if set, else config.json siteUrl; no trailing slash

# result_link.py
def make_payload(lesson: dict, results: list[dict], ext_version: str, blender_version: str, at: int) -> dict
def encode_result(payload: dict) -> str    # 'v1.' + unpadded base64url of compact UTF-8 JSON, key order as in Shared Contracts
def result_url(site: str, payload: dict) -> str   # f"{site}/r#{fragment}"

# ui.py: operators blearn.check, blearn.load_starter, blearn.send_to_site; panel in View3D > Sidebar > "Blearn" tab
def last_results() -> dict | None          # {"lesson_id": str, "results": list[dict]} from the last Check, kept in memory only
```

  `dist/blearn-0.1.0.zip` built by `npm run build:extension`, also copied to `web/public/downloads/blearn-0.1.0.zip`.

**Behaviour:**
- The chosen lesson is a `WindowManager` enum property (`blearn_lesson`), not a scene property, so nothing is saved into the user's `.blend`. Results live in a module-level variable and are cleared when the lesson changes.
- Panel layout follows the spec: header line `Lesson 2-03  Extrude: build a table      3 / 4`, one row per check with a tick or error icon and the label, and under a failed check its detail and then its hint. Buttons: Load starter file, Check my work, Send to site. Send to site is disabled until Check has run for the selected lesson.
- `blearn.check` works from Object Mode and Edit Mode and leaves mode and selection as they were.
- `blearn.load_starter` appends the objects from the lesson's `starter.blend` into the active collection and selects them. If an object with that name already exists Blender renames the new one (`Slab.001`); report that in the operator's info message. It is the only operator that adds objects.
- `blearn.send_to_site` opens `result_url(site_url(), payload)` with `bpy.ops.wm.url_open`. A partial result is sent too (the site decides what to tick).
- Add-on preferences: `site_url` string, empty by default, described as “Leave empty to use the built-in address”.
- `scripts/build-extension.mjs`: runs sync, then `blender --command extension validate extension/blearn` and `blender --command extension build --source-dir extension/blearn --output-dir dist` (same Blender lookup as `run-blender.mjs`; factor the lookup into a shared export rather than copying it), then copies the zip to `web/public/downloads/`. `__pycache__` must not be in the zip (`[build] paths_exclude_pattern` in the manifest).
- Check the Blender extension docs (https://docs.blender.org/manual/en/5.2/advanced/extensions/getting_started.html) for the manifest fields; declare a permission only if the docs require one for opening a URL in the browser.

- [ ] **Step 1: Write the failing tests.**

```python
# test_result_link.py
test_encode_matches_contract_vector            # encode_result(vector["payload"]) == vector["fragment"]
test_fragment_has_no_padding_or_url_unsafe_chars
test_make_payload_counts_and_order             # results ok,ok,ok,fail -> passed 3, total 4, checks [1,1,1,0]
test_result_url_strips_trailing_slash          # site 'http://x/' -> 'http://x/r#v1.…'

# test_addon.py: registers the add-on in background mode
test_register_unregister_twice_is_clean
test_lesson_enum_lists_bundled_lessons         # includes '2-03-extrude'
test_check_three_legged_table                  # make_table(legs=3); bpy.ops.blearn.check() -> last_results() 3/4, last detail 'Touches the floor in 3 places, needs 4', hint present
test_check_correct_table                       # 4/4
test_check_from_edit_mode_keeps_mode
test_load_starter_adds_slab                    # object 'Slab' appears, is selected, scale (1,1,1)
test_load_starter_twice_reports_rename
test_send_url_for_last_results                 # the URL the operator would open == result_url(site_url(), payload); do not open a browser in tests
test_send_is_disabled_before_check             # blearn.send_to_site.poll() is False
test_bundled_lessons_match_source              # extension/blearn/lessons/2-03-extrude.json equals lessons/2-03-extrude.json
```

- [ ] **Step 2: Run** `npm run test:blender` and confirm the new tests fail.
- [ ] **Step 3: Implement** `lessons.py`, `result_link.py`, `ui.py`, `__init__.py` and the manifest.
- [ ] **Step 4: Run** `npm run test:blender`: all pass, output free of warnings.
- [ ] **Step 5: Write `scripts/build-extension.mjs`, run** `npm run build:extension`. Expected: validate reports no errors and `dist/blearn-0.1.0.zip` exists. Then prove the zip installs: in a background Blender run, install it with `blender --command extension install-file -r user_default --enable dist/blearn-0.1.0.zip` into a throwaway `BLENDER_USER_RESOURCES` directory inside the system temp folder (so the user's real Blender setup is untouched), and confirm `bpy.ops.blearn.check` exists. Record the commands and output in your report.
- [ ] **Step 6: Commit:** `git commit -m "Add Blearn panel, result link and extension build"`.

---

### Task 5: Web foundation, result page and progress

**Files:**
- Create: `web/` Next.js app. Copy from `D:/programming/projects/_reference/rulve` and adapt: `package.json` (name `blearn`, same dependency versions, keep `dev`/`build`/`start`/`lint`/`test` scripts), `package-lock.json` (regenerate with `npm install`), `tsconfig.json`, `next.config.ts`, `eslint.config.mjs`, `AGENTS.md`, `.gitignore`, `src/app/globals.css`, `src/app/layout.tsx`, `src/app/manifest.ts`, `src/app/icon.tsx`, `src/app/apple-icon.tsx`, `src/lib/ui/app-icon.tsx`, `src/components/ui.tsx`, `src/components/SiteNav.tsx`, `src/lib/srs.ts`, `src/lib/srs.test.ts`, `src/components/useDeck.ts`
- Create: `web/src/lib/lessons.ts`, `web/src/lib/progress.ts`, `web/src/lib/result.ts`
- Create: `web/src/app/page.tsx`, `web/src/app/r/page.tsx`, `web/src/components/ResultApp.tsx`, `web/src/app/extension/page.tsx`
- Test: `web/src/lib/lessons.test.ts`, `web/src/lib/progress.test.ts`, `web/src/lib/result.test.ts`

**Interfaces:**
- Consumes: `web/src/generated/lessons.json`, `web/public/downloads/blearn-0.1.0.zip`, `contract/result-link.vector.json` (read from the test by relative path).
- Produces:

```ts
// lib/lessons.ts
export interface Step { id: string; text: string; key?: string; menu?: string; model: string }
export interface Hotspot { id: string; label: string; at: [number, number, number]; how: string; key?: string; menu?: string; step?: string }
export interface Check { rule: string; label: string; hint?: string; [param: string]: unknown }
export interface Lesson { id: string; level: number; order: number; title: string; manual: string; why: string;
  goal: { model: string; caption: string }; steps: Step[]; hotspots: Hotspot[];
  mistakes: { problem: string; fix: string }[]; exercise: string; starter?: string;
  checks: Check[]; hints: string[]; cards: { q: string; a: string }[] }
export const LESSONS: Lesson[]
export function getLesson(id: string): Lesson | undefined
export function modelUrl(lesson: Lesson, file: string): string   // `/lessons/${lesson.id}/${file}`
export function lessonNumber(lesson: Lesson): string             // "2-03"

// lib/progress.ts
export const PROGRESS_STORE = "blearn:progress:v1"
export interface LessonProgress { passedAt: string; passed: number; total: number }
export type Progress = Record<string, LessonProgress>
export function loadProgress(storage?: Storage): Progress        // {} when missing, corrupt or storage throws
export function markPassed(id: string, passed: number, total: number, now?: Date, storage?: Storage): Progress

// lib/result.ts
export interface ResultPayload { v: 1; lesson: string; passed: number; total: number; checks: number[]; ext: string; blender: string; at: number }
export function decodeResult(fragment: string): ResultPayload | null   // accepts with or without leading '#'
export type Verdict =
  | { kind: "invalid" }
  | { kind: "unknown-lesson"; lessonId: string }
  | { kind: "outdated"; lesson: Lesson }                                // checks.length !== lesson.checks.length
  | { kind: "failed"; lesson: Lesson; failed: Check[]; passed: number; total: number }
  | { kind: "passed"; lesson: Lesson; total: number }
export function judgeResult(payload: ResultPayload | null, lessons?: Lesson[]): Verdict
```

**Behaviour:**
- `judgeResult` trusts `checks`, not `passed`/`total`: a lesson is passed only when `checks` has the lesson's length and every entry is 1.
- `/r` (client component `ResultApp`): reads `location.hash`, judges it, and on `passed` calls `markPassed` and adds each lesson card to the SRS deck (`blearn:srs:v1`, card id `<lessonId>:<index>`, existing cards untouched). On `failed` it lists the failed checks' labels and hints and writes nothing. Every other verdict shows one plain sentence and writes nothing. Always a link back to the lesson (or home). A later failed result never removes an earlier pass.
- `/`: “Continue” button to the first lesson not passed (or the lesson, marked passed), plus a one-line progress count. Server-render the shell; read progress on the client.
- `/extension`: download link to `/downloads/blearn-0.1.0.zip`, version 0.1.0, requirement “Blender 5.2 LTS or newer”, and numbered install steps (Edit > Preferences > Get Extensions > the dropdown arrow > Install from Disk; then press N in the 3D viewport and open the Blearn tab). Mark any menu name you cannot confirm with `VERIFY`.
- `SiteNav` links: Home, Lesson (`/learn/2-03-extrude`), Extension. New logo text “Blearn” and a new accent colour (Blender-like orange works with the model highlight).
- `srs.ts` changes only `SRS_STORE` to `"blearn:srs:v1"` and its comment wording. Do not copy rulve's cube, solver, timer, scan or backup code.

- [ ] **Step 1: Scaffold `web/`** from the rulve files listed, run `npm install`, then read the Next.js docs in `node_modules/next/dist/docs` for the App Router pieces you will use (layouts, client components, metadata, static assets) before writing pages.
- [ ] **Step 2: Write the failing tests.**

```ts
// result.test.ts
it("decodes the contract vector")                       // decodeResult(vector.fragment) toEqual vector.payload
it("decodes with a leading #")
it.each(["", "#", "v1.", "v2.abc", "v1.!!!", "v1.e30", truncatedVector, base64url('{"v":1}'), base64url("[1,2]")])("returns null for %s")
it("rejects checks that are not all 0 or 1, and non-integer counts")
it("judges an unknown lesson")
it("judges a wrong check count as outdated")
it("judges 1,1,1,0 as failed and returns the fourth check")
it("judges all ones as passed")
it("does not trust passed/total when checks disagree")   // passed: 4, total: 4, checks: [1,1,1,0] -> failed
// progress.test.ts (pass a fake Storage)
it("loads {} for missing, corrupt JSON, a non-object, and a storage that throws")
it("markPassed stores passedAt, passed and total and keeps other lessons")
it("markPassed keeps the first passedAt when passed again")
// lessons.test.ts
it("has lesson 2-03-extrude with 4 checks and 3 hints")
it("every hotspot step refers to a real step")
it("every model named by a lesson exists in public/lessons/<id>/")
it("generated lessons.json matches ../lessons source files")   // skip when ../lessons is absent
it("lessonNumber formats 2-03")
```

- [ ] **Step 3: Run** `npm test` in `web/`: new tests fail, the copied `srs.test.ts` passes.
- [ ] **Step 4: Implement** the three libs, then the pages and `ResultApp`.
- [ ] **Step 5: Run** in `web/`: `npm test`, `npm run lint`, `npm run build`. All clean, no warnings.
- [ ] **Step 6: Check `/r` by hand in the dev server** with the contract vector fragment (a failing 3/4 result) and with an all-ones fragment you encode yourself; confirm `localStorage` changes only for the pass. Record what you saw in the report.
- [ ] **Step 7: Commit:** `git commit -m "Add web foundation, result page and progress"`.

---

### Task 6: Lesson page with the clickable 3D model

This is the headline feature: every lesson shows its model in 3D, the model is clickable, and clicking a part explains how to make it.

**Files:**
- Create: `web/src/lib/hotspots.ts`, `web/src/components/ModelView.tsx`, `web/src/components/LessonView.tsx`, `web/src/app/learn/[lesson]/page.tsx`
- Test: `web/src/lib/hotspots.test.ts`
- Reference: `D:/programming/projects/_reference/rulve/src/components/CubeView.tsx` (renderer, camera, `OrbitControls`, `RoomEnvironment`, resize and dispose handling)

**Interfaces:**
- Consumes: `Lesson`, `Hotspot`, `Step`, `getLesson`, `LESSONS`, `modelUrl`, `lessonNumber` (Task 5 `lib/lessons.ts`); `loadProgress` (Task 5); `ui.tsx` primitives.
- Produces:

```ts
// lib/hotspots.ts
export type Vec3 = [number, number, number]
export function blenderToThree(p: Vec3): Vec3                      // [x, y, z] -> [x, z, -y]  (glTF export is +Y up)
export function nearestHotspot(point: Vec3, hotspots: Hotspot[], maxDistance: number): Hotspot | null   // point in three.js space
export function hotspotsForStep(hotspots: Hotspot[], stepId: string | null): Hotspot[]                  // null = all (goal view)

// components/ModelView.tsx  ("use client")
interface ModelViewProps { url: string; hotspots: Hotspot[]; selectedId: string | null;
  onSelect(id: string | null): void; label: string; className?: string }
```

**Behaviour:**
- `ModelView` keeps rulve's scene setup and loads the `.glb` with `GLTFLoader`. It frames the model from its bounding box, lets the user orbit, zoom and pan with mouse and touch, and disposes everything on unmount and when `url` changes (no leaked WebGL contexts when switching steps).
- Hotspots are real `<button>` elements laid over the canvas and positioned every frame by projecting `blenderToThree(at)`. Each shows a numbered dot; the selected one is larger and accent-coloured; dots on the far side of the model are dimmed. Buttons are keyboard-focusable with an `aria-label` of the hotspot label and at least 44 px touch targets.
- Clicking or tapping the model itself (a pointer up without a drag) raycasts the mesh and selects `nearestHotspot` within 0.5 of the hit point. Clicking empty space clears the selection. Dragging to orbit never selects.
- While the model loads it shows a quiet placeholder. If loading fails or WebGL is unavailable it shows “The 3D model could not load on this device.” and the rest of the page keeps working (Review Focus 5).
- `LessonView` (client) renders the seven lesson parts in order: Goal, Why it matters, Follow along, Common mistakes, Your turn, Hints, Review cards.
  - The viewer shows the goal model with all hotspots by default. Choosing a step swaps the model to that step's `model` and shows only `hotspotsForStep`; a “Finished model” control returns to the goal.
  - Selecting a hotspot (dot, model click, or its entry in the list under the viewer) opens a “How to make this” card: label, the `how` text, the `key` as a keycap, the `menu` path, and a “Go to step N” button that selects and scrolls to that step.
  - A plain list of the hotspots sits under the viewer so everything is reachable without WebGL.
  - Steps are a numbered list; each shows its text, keycap and menu path. The active step is visibly marked.
  - Your turn shows the exercise, the checks as a plain list of labels (“What the extension will check”), a link to `/extension`, and a passed badge when `loadProgress()` has this lesson.
  - Hints reveal one at a time behind a “Show hint 1 / 2 / 3” button.
  - Review cards show the question with the answer hidden until tapped. A line says they join your review deck when you pass.
  - The manual link opens in a new tab.
- Layout: on a phone (360 px) the viewer is about 55vh at most and stays sticky at the top while steps scroll; on wide screens the viewer sits in a sticky column beside the text. No horizontal scrolling at 360 px.
- `page.tsx` is a server component: `generateStaticParams` from `LESSONS`, `notFound()` for unknown ids, per-lesson `<title>`. Follow this Next.js version's rules for `params` (read the docs in `node_modules/next/dist/docs`).

- [ ] **Step 1: Write the failing tests** in `web/src/lib/hotspots.test.ts`:

```ts
it("blenderToThree maps [1, 2, 3] to [1, 3, -2]")
it("nearestHotspot picks the closest hotspot in three.js space")       // hotspot at Blender [0,0,0.8] is nearest to three [0,0.79,0]
it("nearestHotspot returns null beyond maxDistance and for an empty list")
it("hotspotsForStep(null) returns all, and a step id returns only that step's hotspots")
it("the real 2-03 lesson: every hotspot lies inside the goal model's bounding box (±0.05)")   // box x −1…1, y −0.6…0.6, z 0…0.8 in Blender space
```

- [ ] **Step 2: Run** `npm test` in `web/` and confirm they fail.
- [ ] **Step 3: Implement `lib/hotspots.ts`**, run the tests, confirm they pass.
- [ ] **Step 4: Implement `ModelView.tsx`, `LessonView.tsx` and the page.**
- [ ] **Step 5: Run** in `web/`: `npm test`, `npm run lint`, `npm run build`. All clean, no warnings.
- [ ] **Step 6: Check it in a real browser.** Start the dev server and drive `/learn/2-03-extrude` with a browser (Playwright from a temp folder using the installed Chrome via `channel: "chrome"` is fine; do not add Playwright to `web/package.json`). Confirm with screenshots at 1280×800 and 360×740 that: the table renders, dots sit on the table, clicking a dot opens the card, clicking the table mesh selects the nearest hotspot, dragging orbits without selecting, choosing a step swaps the model, hints reveal one at a time, there is no horizontal scroll at 360 px, and the console has no errors. Put the screenshots' absolute paths and what each shows in your report.
- [ ] **Step 7: Commit:** `git commit -m "Add lesson page with clickable 3D model"`.
