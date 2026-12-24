# Blender Look and "Watch It Made" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build all 20 designs of `docs/design/blearn-ui-designs.pdf` into the site: the lesson's 3D model looks like Blender, tapping a part animates how it is made, and the pages are laid out and coloured like Blender.

**Architecture:** The solution script exports one `build.json` per lesson (quad faces, named face groups, and shapes that share one topology so they can be blended). A new three.js viewer draws that data in Solid and Edit Mode looks. A pure timeline library turns a part's `make` actions into an animation the viewer plays. The lesson page is rebuilt around the viewer: a Blender-style layout on wide screens and a bottom sheet on phones.

**Tech Stack:** Next.js 16.5.0, React 19, Tailwind 4, Three.js ^0.187 (including `three/examples/jsm/lines`), Vitest · Blender Python API (minimum 5.2.0) · Node 22 built-in test runner.

**Spec:** `docs/superpowers/specs/2026-12-24-blender-look-design.md`. It decides how the 20 designs fit together. The pictures are in `docs/design/blearn-ui-designs.pdf`; its source `docs/design/blearn-ui-designs.html` holds the exact colours and a working SVG version of the Solid and Edit Mode looks (`scene()`), worth reading before drawing anything. The current lesson contract is in `ARCHITECTURE.md`.

## Global Constraints

- One colour rule: orange `#ff9a2e` means selected, blue `#4772b3` means the control you are on. Nothing else uses them.
- Edit only the source lesson `lessons/2-03-extrude.json` and the solution script, then run `npm run solutions` or `npm run sync`. Never hand-edit `web/src/generated/`, `web/public/lessons/`, `extension/blearn/lessons/` or `lessons/assets/`. `npm run sync:check` must pass at the end of every task.
- Any change to the lesson file means `npm run build:extension` before the task's final commit, so the committed zip and its hash list match.
- Blender: 5.2 Python API only. Never open a Blender window: background mode only, through `node scripts/run-blender.mjs`, `npm run test:blender`, `npm run solutions`, `npm run build:extension`. For every command that starts Blender, set `TEMP` and `TMP` to a scratch folder. Run Blender work on both: the default 5.3.1 and 5.2.6 LTS with `BLENDER="D:/programming/projects/_reference/blender-5.2/blender-5.2.6-windows-x64/blender.exe"`.
- Lesson wording does not change. Every sentence a learner reads about Blender (steps, actions, hints) stays word for word as it is now. New interface text is plain, short, sentence case, with no dashes used as punctuation.
- No backend, login, database or AI calls. Site state lives in `localStorage` under the `blearn:` prefix and never throws when storage is missing or corrupt.
- Phone first: no horizontal scroll at 360 px wide, touch targets at least 44 px, everything reachable by keyboard with a visible focus ring.
- With `prefers-reduced-motion: reduce`, nothing animates by itself and the camera jumps instead of gliding.
- Next.js: read `web/AGENTS.md` and the docs in `web/node_modules/next/dist/docs` before writing Next.js code. Read `window`, `localStorage` and `matchMedia` only in effects or handlers.
- Tests: `npm test` and `npm run sync:check` at the root; `npm test`, `npm run lint` and `npm run build` in `web/`; `npm run test:blender` when Python changed. All must pass at the end of every task.
- Look at your work in a browser before reporting. `playwright-core` is at `C:/Users/MY PC/AppData/Local/Temp/claude/s/034906089425/scratchpad/t2/node_modules` (launch with `channel: "chrome"`); keep scripts and screenshots in the scratchpad, not the repo. Check 1280x800 and 360x740 at least, and read the browser console for errors.
- This PC's PATH breaks `npm run`: in Git Bash first run `export PATH="/c/Users/MY PC/AppData/Local/pi-node/current:$PATH"`. Do not change system settings.
- Every task appends a dated entry to `AI_ACTIVITY.md` and updates `ARCHITECTURE.md` when a contract changes.
- Commit locally on branch `blender-look`. Never push, never deploy. No personal names or email addresses in anything written. Do not edit `PLAN.md`.

## Shared Contracts

**`build.json`** (spec, section Data):

```ts
// web/src/lib/build.ts
export interface Build { v: 1; faces: number[][]; groups: Record<string, number[]>; shapes: Record<string, number[]> }
```

**Frame** (what the viewer shows at rest):

```ts
// web/src/lib/frames.ts
export type Mode = "object" | "edit";
export type View = "above" | "below";
export interface Frame { model: string; mode: Mode; select: string[]; view: View }
```

**Lesson fields** added or changed: `goal.model`, `steps[].model`, `exerciseModel`, `hotspots[].models[]` are shape names; `steps[].mode`; `steps[].select?`; `hotspots[].faces?`; `hotspots[].make?` (Task 3, replaces `do`).

## Review Focus

1. A lesson that names a shape or a face group `build.json` does not have, or a `build.json` with shapes of different lengths or a face that points past the last vertex: `npm run sync` reports it by step or hotspot id in one readable line, and the site's `parseBuild` throws a readable error that the viewer shows as "could not be shown". (Tasks 1, 2)
2. `build.json` fails to download, or WebGL is unavailable or lost: the viewer says so with "Try again" where that can help, and steps, tabs and cards still work. (Task 2)
3. Tapping a second part while one plays, closing the card mid-play, pressing Next mid-play, or dragging the bar to either end: no stuck state, and after closing the viewer shows the learner's own step. (Task 3)
4. `prefers-reduced-motion: reduce`: opening a part shows its first frame and a Play button, nothing moves until the learner presses it. (Tasks 2, 3)
5. 360x640 phone: the tool column, the sheet at each height, the scrub bar and the round menu all fit without covering the dots or scrolling sideways. (Tasks 2, 3, 5, 6)

---

### Task 1: Export the build data

The solution script writes `build.json` next to the `.glb` files, the sync script validates and copies it, and the site gets a tested library to read it. Nothing on the site changes yet.

**Files:**
- Modify: `solutions/2-03-extrude.py`, `solutions/common.py`; generated: `lessons/assets/2-03-extrude/build.json`
- Modify: `scripts/sync-lessons.mjs`; Test: `scripts/sync-lessons.test.mjs`
- Create: `web/src/lib/build.ts`; Test: `web/src/lib/build.test.ts`
- Modify: `ARCHITECTURE.md`, `AI_ACTIVITY.md`

**Interfaces:**
- Produces: `lessons/assets/2-03-extrude/build.json`, copied to `web/public/lessons/2-03-extrude/build.json`, with shapes `slab`, `table`, `bench` and groups `top` (the 6 top faces not along the back edge), `back_top` (the 3 along y > 0.45), `under` (the 5 bottom faces that are not corners), `feet` (4), `leg_sides` (16), `slab_sides` (12), `backrest_sides` (8). Every face is in exactly one group.
- Produces, in `web/src/lib/build.ts`:
  - `parseBuild(value: unknown): Build` throws `Error` with a readable message on anything invalid
  - `shapePositions(build: Build, shape: string): Float32Array` (throws on an unknown shape)
  - `mixPositions(a: ArrayLike<number>, b: ArrayLike<number>, t: number, out: Float32Array): Float32Array`
  - `drawnFaces(build: Build, positions: ArrayLike<number>): number[]` face numbers with area above `1e-8`
  - `drawnEdges(build: Build, positions: ArrayLike<number>): [number, number][]` unique vertex pairs of drawn faces, longer than `1e-5`, and only one pair where two edges lie on the same two points
  - `triangles(build: Build, faces: number[]): { index: number[]; face: number[] }` fan triangles and, per triangle, the face it came from
  - `groupFaces(build: Build, groups: string[]): Set<number>` (throws on an unknown group)
  - `movedEdges(build: Build, from: ArrayLike<number>, to: ArrayLike<number>): [number, number][]` edges drawn in `to` with an end that is more than `1e-4` from where it is in `from`
  - `blenderToThree` stays in `hotspots.ts`; positions in `build.json` are Blender coordinates.

- [ ] **Step 1: Write the failing sync tests** in `scripts/sync-lessons.test.mjs` for a new exported `validateBuild(build)` returning a list of problems: a valid small build gives `[]`; each of these gives one problem that names the cause: `v` not 1, `faces` empty, a face with 2 vertices, a face index past the vertex count, a shape whose length is not a multiple of 3, two shapes of different lengths, a non-finite number in a shape, a group with a face number past the last face, no shapes.
- [ ] **Step 2: Run** `npm test` at the root. Expected: the new tests fail because `validateBuild` is not exported.
- [ ] **Step 3: Implement `validateBuild`** and make the sync copy `lessons/assets/<id>/build.json` to `web/public/lessons/<id>/build.json`, failing with the lesson id when the file is present but invalid. A lesson without the file is still fine in this task.
- [ ] **Step 4: Export from the solution script.** Add `common.export_build(path, bm_or_mesh, shapes, groups)` writing the JSON with sorted keys, 4 decimals, `-0.0` written as `0.0`, and a trailing newline. In `2-03-extrude.py`, build the bench once while remembering, per vertex, how far the leg extrude and the backrest extrude moved it (a `float_vector` layer on the vertices survives the sort the script already does). `bench` is the positions, `table` is the bench minus the backrest offsets, `slab` is the table minus the leg offsets. Name the groups from face normals and positions as listed under Interfaces.
- [ ] **Step 5: Prove the shapes in the script.** For `slab` and `table`, the set of drawn faces (each as its sorted, rounded corner coordinates) must equal the faces of `build_slab()` and `build_table(legs=4)`. For `bench` it must equal `build_bench(legs=4)`. Fail with `common.fail` otherwise. Also fail when a face is in no group or in two, when `build.json` is larger than 60 000 bytes, and when two runs would differ (write, read back, compare with a second export of the same data).
- [ ] **Step 6: Check the starter's selection.** In the script, read whether any vertex, edge or face of the starter mesh is selected when it is saved. Edit Mode steps will be drawn with nothing selected, so the starter must open that way: deselect everything before saving, assert it, and add the selection state to `_describe_starter` so `keep_if_same` notices the difference. If this changes `starter.blend`, run `npm run build:extension`.
- [ ] **Step 7: Run** `npm run solutions` on Blender 5.3.1 and on 5.2.6, then `git status`. Expected: both print the proofs, and after the second run `lessons/assets/2-03-extrude/build.json` is byte for byte the same as after the first.
- [ ] **Step 8: Write the failing web tests** in `web/src/lib/build.test.ts`, using the real `web/public/lessons/2-03-extrude/build.json` read from disk and a hand-made two-face build:
  - `parseBuild` returns the build for the real file, and throws for `null`, for a missing `shapes`, and for shapes of different lengths
  - `drawnFaces(real, slab).length === 30`, `drawnFaces(real, table).length === 46`, `drawnFaces(real, bench).length === 54` (assert these against Blender's own face counts printed by the script; if the script prints other numbers, the script's numbers win and the test uses them)
  - no pair in `drawnEdges(real, slab)` has both ends at the same point, and no two pairs lie on the same two points
  - `mixPositions(a, b, 0)` equals `a`, `(a, b, 1)` equals `b`, and `(a, b, 0.5)` is half way
  - every index in `triangles(real, drawnFaces(real, bench)).index` is below the vertex count and `face` has one entry per triangle
  - `groupFaces(real, ["feet"]).size === 4`, and an unknown group throws
  - `movedEdges(real, slab, table)` is not empty and every pair has an end below z = 0.7 in `table`; `movedEdges(real, table, table)` is empty
- [ ] **Step 9: Run** `npm test` in `web/`. Expected: the new tests fail because `build.ts` does not exist.
- [ ] **Step 10: Implement `web/src/lib/build.ts`** with the signatures under Interfaces. No three.js imports: plain arrays and typed arrays only.
- [ ] **Step 11: Run every check** in Global Constraints. Expected: all pass.
- [ ] **Step 12: Document and commit.** Add the `build.json` format and the new row of the copies table to `ARCHITECTURE.md`. Commit as "Export each lesson's mesh as shapes the site can blend".

---

### Task 2: The viewer in Blender's look

Replace the `.glb` viewer with one that draws `build.json`: designs 1, 2, 3, 4, 19 and 20. The lesson page keeps its present layout.

**Files:**
- Create: `web/src/lib/frames.ts`; Test: `web/src/lib/frames.test.ts`
- Create: `web/src/components/viewport/stage.ts`, `web/src/components/viewport/Viewport.tsx`, `web/src/components/viewport/ToolColumn.tsx`, `web/src/components/viewport/HintLine.tsx`
- Delete: `web/src/components/ModelView.tsx`, `web/src/lib/quadEdges.ts`, `web/src/lib/quadEdges.test.ts`, every `.glb` under `lessons/assets/` and its copies
- Modify: `lessons/2-03-extrude.json`, `solutions/2-03-extrude.py`, `solutions/common.py`, `scripts/sync-lessons.mjs`, `scripts/sync-lessons.test.mjs`, `web/src/lib/lessons.ts`, `web/src/lib/hotspots.ts`, their tests, `web/src/components/LessonView.tsx`, `web/src/components/LessonParts.tsx`, `extension/tests/` fixtures that name `.glb` files, `ARCHITECTURE.md`, `AI_ACTIVITY.md`

**Interfaces:**
- Consumes: everything Task 1 produces.
- Produces, lesson file: shape names in place of `.glb` names (`slab.glb` → `slab`, `goal.glb` → `table`, `bench.glb` → `bench`; `select.glb` is gone); `steps[].mode`; `steps[].select`; `hotspots[].faces`. Values for 2-03: s1 `slab` object · s2, s3 `slab` edit · s4 `slab` edit, view below · s5 `slab` edit, view below, select `["feet"]` · s6 `table` edit, select `["feet"]` · s7, s8 `table` object. Hotspot `models`: `top` → `["slab", "table"]`, `square` → `["slab"]`. Hotspot `faces`: `top` → `["top", "back_top"]`, `leg` → `["leg_sides", "feet"]`, `foot` → `["feet"]`, `square` → `["feet"]`, `corner` has none.
- Produces, in `web/src/lib/frames.ts`: the `Frame`, `Mode`, `View` types from Shared Contracts; `frameForStep(lesson: Lesson, stepId: string | null): Frame` (null is the finished model: goal shape, object mode, nothing selected, from above); `exerciseFrame(lesson: Lesson): Frame | null`; `buildUrl(lesson: Lesson): string` giving `/lessons/<id>/build.json`.
- Produces, in `web/src/components/viewport/stage.ts`:

```ts
export type ViewName = "above" | "below" | "top" | "front";
export interface Look { model: string; mode: Mode; select: string[]; outline: boolean; highlight?: string[] }
export interface Stage {
  setBuild(build: Build | null): void;
  /** Draws `look`. With `to` and `mix` (0 to 1) it draws the blend: positions move, and `to`'s selection appears one face at a time. */
  show(look: Look, to?: Look, mix?: number): void;
  setGhost(shape: string | null): void;
  setWire(on: boolean): void;
  /** Glides there in 0.6 s. `instant`, or reduced motion, jumps. */
  look(view: ViewName, instant?: boolean): void;
  project(at: Vec3): { x: number; y: number; hidden: boolean };
  dispose(): void;
}
export function createStage(host: HTMLElement, events: { onPick(point: Vec3 | null): void; onFrame(): void; onContextLost(): void }): Stage;
```

- Produces, `Viewport` props: `buildUrl: string`, `frame: Frame`, `outline: boolean`, `ghost: string | null` (the shape the Ghost tool draws; null disables the tool), `highlight?: string[]`, `hotspots`, `selectedId`, `stepId`, `onSelect`, `numbers`, `label`, `className` (as `ModelView` has them today), `hint?: string` (replaces the resting hint text), `children?: ReactNode` (drawn over the picture).

**How it must look** (the SVG renderer in `docs/design/blearn-ui-designs.html` shows all of this):
- Background `#3d3d3d`. Grid on the floor every 0.5 m in `#494949`, the X axis line `#8f3e47`, the Y axis line `#5f8232` (Blender's Y is three.js's minus Z).
- Faces flat shaded: about `#9ea0ac` facing the light, about `#62636b` facing away, from a light that travels with the camera so the underside is as readable as the top. No environment map, no tone mapping.
- Edges `#17181c`, about 1.2 CSS px, with `LineSegments2` so the width holds on high-density screens. Faces pushed back with polygon offset so the lines stay clean.
- Object Mode with `outline`: an orange line, about 2.5 CSS px, round the silhouette (edges between a face that faces the camera and one that does not), found again each time the camera or the shape changes.
- Edit Mode: a black round point, 5 CSS px, on every vertex of a drawn face. Faces in `select` are orange (`#ff9a2e` mixed 60% over the grey), and their edges and points are orange.
- `highlight`: those faces orange in the solid look, in place of `select`, whatever the mode.
- Ghost: `movedEdges` from the shown shape to the ghost shape, as white dashed lines at 40% opacity. Nothing when the shapes are the same.
- Wire: faces at 12% opacity without depth writing, so every edge shows.
- The corner label: "Object Mode" or "Edit Mode", top left beside the tool column. The existing "See finished model" button moves to the top right.

**Tool column** (design 19), on the left edge inside the viewer, each button 44 px with a text label under an icon or a label alone: Play (disabled in this task, with `aria-disabled` and the title "Coming next"), Wire (toggle), Ghost (toggle, on by default when `ghost` is set and differs from the frame's shape), then Top, Front, Below, Reset. Under 1024 px the four view buttons fold into one View button that opens them in a row. Toggles use `aria-pressed` and are blue when on.

**Hint line** (design 20), along the bottom of the viewer on `#232323`: at rest "Tap a part to see how it is made" and "Drag to turn"; "No parts to tap in this step" with the "See the finished model" link when the step has none; "Loading the 3D model" while loading. It replaces the two paragraphs that say these things today.

- [ ] **Step 1: Write the failing tests.** `web/src/lib/frames.test.ts`: `frameForStep(lesson, "s5")` is `{ model: "slab", mode: "edit", select: ["feet"], view: "below" }`; `frameForStep(lesson, null)` is `{ model: "table", mode: "object", select: [], view: "above" }`; `exerciseFrame(lesson)?.model` is `"bench"`. In `scripts/sync-lessons.test.mjs`: a lesson is checked against its build with a new exported `validateLessonBuild(lesson, build)`: a step whose `model` is not a shape, a `select` with an unknown group, `select` on an Object Mode step, a missing or wrong `mode`, a hotspot `faces` or `models` entry that does not exist, and an `exerciseModel` that is not a shape each give one problem naming the step or hotspot id. A lesson with no `build.json` is now a problem.
- [ ] **Step 2: Run** the root and web tests. Expected: the new ones fail.
- [ ] **Step 3: Change the contract.** Update the lesson file with the values under Interfaces, the validator (shape names match `^[a-z0-9_]+$`; `.glb` is no longer accepted), `lessons.ts` types (`modelUrl` goes, `Step.mode`, `Step.select`, `Hotspot.faces`), `hotspots.ts`, `frames.ts`, and every test that names a `.glb`.
- [ ] **Step 4: Drop the `.glb` files.** In the solution script remove `export_glb`, `check_import`, `build_selected_slab` and the size limit for `.glb`; key `MODELS` and the hotspot checks by shape name; the sync script stops copying `.glb`. Run `npm run solutions` on both Blender versions and `npm run build:extension`.
- [ ] **Step 5: Build `stage.ts`** to the interface and the look above. Keep from `ModelView.tsx`: drawing only when something changed, fitting the camera to the model, keeping the learner's angle on resize, the tap-versus-drag rule, picking by ray, the context-lost restart limit, and freeing the WebGL context on dispose. Fit the camera to the lesson's largest shape so the picture does not jump between steps.
- [ ] **Step 6: Build `Viewport.tsx`, `ToolColumn.tsx`, `HintLine.tsx`.** `Viewport` fetches and parses the build, shows loading and failed states (with "Try again" for a failed download), places the numbered dots as `ModelView` does, and owns the Wire and Ghost toggles.
- [ ] **Step 7: Use it in `LessonView.tsx`.** `frame` is the shown step's frame, the finished frame, or the exercise frame. `outline` is true only on a step in Object Mode. `ghost` is the goal shape on a step, null otherwise. `highlight` is the open part's `faces` when a part is open. Remove the old view buttons column, the two hint paragraphs and `ModelView`.
- [ ] **Step 8: Look at it** at 1280x800 and 360x740: steps 1, 5 and 6, the finished model, the bench, a part open, Wire on, Ghost off, each view button. Compare steps 5 and 6 with pages 4 and 5 of the PDF. Take away the build file's URL (block the request) and check the failed state.
- [ ] **Step 9: Run every check** in Global Constraints. Expected: all pass.
- [ ] **Step 10: Document and commit.** `ARCHITECTURE.md`: the lesson contract, the asset table, the copies table. Commit as "Draw the lesson model the way Blender does".

---

### Task 3: Watch a part being made

Designs 5, 6, 7, 8, 10 and 11.

**Files:**
- Create: `web/src/lib/timeline.ts`; Test: `web/src/lib/timeline.test.ts`
- Create: `web/src/components/viewport/usePlayer.ts`, `web/src/components/viewport/ScrubBar.tsx`, `web/src/components/viewport/KeyCaps.tsx`
- Modify: `lessons/2-03-extrude.json`, `scripts/sync-lessons.mjs`, `scripts/sync-lessons.test.mjs`, `web/src/lib/lessons.ts`, `web/src/components/viewport/stage.ts`, `web/src/components/viewport/Viewport.tsx`, `web/src/components/viewport/ToolColumn.tsx`, `web/src/components/PartCard.tsx`, `web/src/components/LessonView.tsx`, tests that use `do`, `ARCHITECTURE.md`, `AI_ACTIVITY.md`

**Interfaces:**
- Consumes: `Frame`, `Stage.show(look, to, mix)`, `Stage.look`, `Viewport`.
- Produces, lesson file: `hotspots[].make` in place of `do`. An action is `{ text, keys?, model?, mode?, select?, view?, seconds?, main? }`. For `leg`, `foot` and `corner`, with each `text` being that hotspot's present `do` line, unchanged:
  1. `keys: ["Tab"]`, `mode: "edit"`
  2. `keys: ["3"]`
  3. `keys: ["Ctrl", "Numpad 7"]`, `view: "below"`
  4. `keys: ["Click", "Shift + Click"]`, `select: ["feet"]`
  5. `keys: ["E", "0.7", "Enter"]`, `model: "table"`, `main: true`

  For `square`: actions 1 to 3 the same, 4 as above with `main: true`, 5 with the text only. `top` has no `make`.
- Produces, in `web/src/lib/timeline.ts`:

```ts
export const ACTION_SECONDS = 1.6;
export const MAIN_SECONDS = 2.4;
export interface Action { text: string; keys: string[]; from: Frame; to: Frame; start: number; end: number; main: boolean }
export interface Timeline { actions: Action[]; duration: number; main: number }
export function buildTimeline(lesson: Lesson, hotspot: Hotspot): Timeline | null;   // null without `make`
export function sampleTimeline(timeline: Timeline, seconds: number): { index: number; progress: number };  // clamped, progress eased 0 to 1
```

- Produces, in `usePlayer.ts`: `usePlayer(timeline: Timeline | null, options: { autoplay: boolean; onDone(): void })` returning `{ status: "idle" | "playing" | "paused" | "repeating" | "done"; index: number; play(): void; pause(): void; seek(seconds: number): void; replay(): void; subscribe(listener: (seconds: number, repeating: boolean) => void): () => void }`. React re-renders only when `status` or `index` changes; the picture and the bar follow `subscribe`.
- Produces, `Stage.setArrows(from: Look | null, to?: Look): void` drawing orange arrows from the centre of each face that moves between the two looks, along its movement.
- Produces, `Viewport` props: `playback?: { timeline: Timeline; player: ReturnType<typeof usePlayer> } | null`.

**Behaviour:**
- Opening a part that has `make` (by its dot, by a tap on the model, or by the Play tool) starts its animation from the start. The Play tool is enabled when the current step has a part with `make` and opens that part; while a part is open it is play and pause.
- Each action: its keys appear as key caps at the bottom left of the picture (the action before stays at 35% opacity, older ones go), its line in the card is blue with `aria-current="true"`, earlier lines get a tick, and the hint line shows its text. The picture blends from the action's `from` to its `to`: the camera glides when `view` changes, points and lines fade in when the mode changes, selected faces turn orange one after another, and positions move when the shape changes.
- The bar (design 6) sits under the picture while a part with `make` is open: a play or pause button, a track with a mark at each action's start, and a thumb. It is an `<input type="range">` or has the same keyboard behaviour: Left and Right move one action, Home and End go to the ends. Dragging pauses.
- After the last action the main action repeats 3 times at half speed with arrows (design 10), then the status is `done` (design 11): the picture goes back to the learner's own step with the ghost on, the card shows "Now do it in Blender" above a "Watch again" button and the "Go to step n" button, and the hint line says "Your turn: do it in Blender".
- Closing the card, choosing another part, or changing step stops the animation at once and shows the learner's step.
- With reduced motion: nothing starts by itself. The first frame is shown, Play works, and the repeats are skipped.
- A part without `make` opens its card as today, with no bar.

- [ ] **Step 1: Write the failing tests.** `timeline.test.ts` with the real lesson: `buildTimeline(lesson, leg)` has 5 actions, `main === 4`, `duration === 4 * 1.6 + 2.4`, `actions[0].from` is `{ model: "slab", mode: "object", select: [], view: "above" }`, `actions[2].to.view === "below"`, `actions[3].to.select` is `["feet"]`, `actions[4].to.model === "table"` and its `from.model === "slab"`; `buildTimeline(lesson, top)` is null; `sampleTimeline` gives index 0 and progress 0 at 0 seconds, the last index and progress 1 at and beyond `duration`, index 1 just after 1.6, and progress never decreases inside an action. An action with `seconds: 3` lasts 3. Sync tests: `make` that is not a list, is empty, has 6 actions, has an action without text, has `keys` that is not a list of text, names an unknown shape or group or view, has no `main` or two, or sits beside `do` each give one problem naming the hotspot id.
- [ ] **Step 2: Run** the tests. Expected: the new ones fail.
- [ ] **Step 3: Change the lesson file and the validator**, `lessons.ts` (`Hotspot.make`, `do` removed), and `PartCard` to list `make` texts. Run `npm run sync` and `npm run build:extension`.
- [ ] **Step 4: Implement `timeline.ts`.**
- [ ] **Step 5: Implement `usePlayer.ts`** on `requestAnimationFrame`, stopping the loop when not playing and on unmount.
- [ ] **Step 6: Implement the blend in the stage and `setArrows`,** then `ScrubBar`, `KeyCaps`, the lit list in `PartCard`, the done state, and the wiring in `LessonView` and `Viewport`.
- [ ] **Step 7: Look at it** at 1280x800 and 360x740: tap the leg and watch to the end; drag the bar back and forth; open another part mid-play; press Next mid-play; close mid-play; "Watch again"; the corner square; the table top (no bar). Repeat the first with reduced motion emulated. Screenshot the start, the selection, mid-extrude, the repeat with arrows, and the done state.
- [ ] **Step 8: Run every check** in Global Constraints. Expected: all pass.
- [ ] **Step 9: Document and commit.** `ARCHITECTURE.md`: `make`. Commit as "Play how a part is made when it is tapped".

---

### Task 4: The site in Blender's greys

Design 16.

**Files:**
- Modify: `web/src/app/globals.css`, `web/src/app/layout.tsx`, `web/src/app/page.tsx`, `web/src/app/not-found.tsx`, `web/src/app/extension/page.tsx`, `web/src/app/manifest.ts`, `web/src/app/icon.tsx`, `web/src/app/apple-icon.tsx`, `web/src/components/ui.tsx`, `web/src/components/SiteNav.tsx`, `web/src/components/HomeProgress.tsx`, `web/src/components/ResultApp.tsx`, `web/src/components/LessonParts.tsx`, `web/src/components/PartCard.tsx`, `web/src/components/StepNav.tsx`, `web/src/components/LessonView.tsx`, `AI_ACTIVITY.md`

**Interfaces:**
- Produces: CSS variables and Tailwind colours `gap`, `head`, `panel`, `card`, `field`, `viewport`, `fg`, `muted`, `line`, `accent`, `accent-text`, `select`, `good`, `bad` with the values in the spec's Look table (`line` is `rgba(255, 255, 255, 0.1)`, `good` `#8cc152`, `bad` `#e5484d`). `bg` stays as an alias of `gap`. Fonts: Inter as `--font-sans`, Barlow Semi Condensed 600 as `--font-display`, both through `next/font/google`.
- Produces: `.btn-primary` is flat blue with white text; `.btn-ghost` is `field` grey. `.glass` and the fade-up entrance are removed.

- [ ] **Step 1: Change the tokens and fonts** in `globals.css` and `layout.tsx` (theme colour `#232323`).
- [ ] **Step 2: Go through every page and component** in Files and replace navy backgrounds, blur, gradients, glows and large radii with the tokens: areas `panel` on a `gap` page with 6 px corners, cards `card`, controls 4 px. Every use of the old orange accent becomes either blue (a control, a link, a primary button, the current step) or `select` orange (only something that is selected: the open part's number, a selected row). The current step's card has a blue left edge, not an orange border.
- [ ] **Step 3: Check contrast.** Body text on `panel` and `card` at least 4.5:1, `accent-text` links on `panel` at least 4.5:1, white on `accent` at least 4.5:1. Measure, do not guess, and adjust `accent-text` if needed.
- [ ] **Step 4: Look at it** at 1280x800 and 360x740: home, the lesson, the extension page, `/r` with the test vector from `contract/result-link.vector.json`, and a not-found page. No navy, no orange except selected things, focus rings visible on every control (Tab through a page).
- [ ] **Step 5: Run every check** in Global Constraints. Expected: all pass.
- [ ] **Step 6: Commit** as "Move every page to Blender's greys".

---

### Task 5: Blender's layout on a PC, a sheet on a phone

Designs 12, 13, 14 and 15.

**Files:**
- Create: `web/src/lib/sheet.ts`; Test: `web/src/lib/sheet.test.ts`
- Create: `web/src/components/lesson/SidePanel.tsx`, `web/src/components/lesson/Outliner.tsx`, `web/src/components/lesson/StepTimeline.tsx`, `web/src/components/lesson/Sheet.tsx`, `web/src/components/lesson/StepList.tsx`
- Modify: `web/src/components/LessonView.tsx`, `web/src/components/LessonParts.tsx`, `web/src/components/StepNav.tsx`, `web/src/components/PartCard.tsx`, `web/src/app/learn/[lesson]/page.tsx`, `web/src/components/SiteNav.tsx`, `AI_ACTIVITY.md`

**Interfaces:**
- Consumes: `Viewport`, `usePlayer`, the tokens from Task 4.
- Produces, in `web/src/lib/sheet.ts`: `export type Snap = "peek" | "half" | "full"`; `snapHeights(viewportHeight: number): Record<Snap, number>` (peek 136 px, half 50% of the height, full the height minus 176 px, never below peek); `nearestSnap(height: number, velocity: number, heights: Record<Snap, number>): Snap` (a flick faster than 0.5 px/ms goes one snap in its direction, otherwise the nearest); `nextSnap(snap: Snap, direction: 1 | -1): Snap`.
- Produces: `SidePanel` with tabs `"steps" | "parts" | "check"`, built as an ARIA tablist with arrow-key movement; the same component fills the PC side panel and the phone sheet.

**Layout:**
- From 1024 px (design 12): the page is as tall as the window and does not scroll as a whole. Top: the site bar. Below it, left: the viewer filling the space, with the step timeline along its bottom edge and the hint line under that. Right: the side panel, 400 px, scrolling inside. 2 px `gap` between areas.
- Tabs. Steps: lesson number and title, Goal, Why it matters, what is needed before step 1, the steps, the Blender Manual link, Common mistakes. Parts: the outliner, then the open part's card under 1024 px. Check: Your turn with its checks, Hints, Review cards.
- Outliner (design 14): a tree with the object as its one root (named from the goal shape: "Table") and each part as a row: number, label, and a play button when the part has `make`. A row is `aria-selected` and orange when its part is open. Choosing a row opens the part without playing; the play button opens and plays. Use the ARIA tree pattern with arrow keys.
- Step timeline (design 15), from 1024 px: Back, one diamond per step with its number, a flag at the end for the finished model, Next. The current diamond is blue with a blue line down to the bar. Each diamond is a button named "Step n" with at least a 44 px target, and shows the step's first words as a tooltip.
- Under 1024 px (design 13): the site bar, the viewer, then the sheet above the phone's bottom tab bar. The sheet has a handle (a button: tap or Enter goes to the next height up and from full back to peek, Up and Down arrows move one height, dragging follows the finger and settles with `nearestSnap`), then Back, "Step n of 8" and Next, then the tabs and their content, which scrolls inside the sheet. The viewer takes the height the sheet leaves. Changing step scrolls that step to the top of the sheet's content. Opening a part switches to the Parts tab and raises a peeking sheet to half.
- The step the learner is on, the open part and the chosen tab survive a resize across 1024 px.

- [ ] **Step 1: Write the failing tests** in `sheet.test.ts`: `snapHeights(640)` is `{ peek: 136, half: 320, full: 464 }`; `snapHeights(300).full >= 136`; `nearestSnap(300, 0, heights)` is `"half"`; `nearestSnap(300, -0.8, heights)` (moving up, growing) is `"full"`; `nearestSnap(300, 0.8, heights)` is `"peek"`; `nextSnap("full", 1)` is `"full"`, `nextSnap("peek", -1)` is `"peek"`.
- [ ] **Step 2: Run** `npm test` in `web/`. Expected: the new tests fail.
- [ ] **Step 3: Implement `sheet.ts`.**
- [ ] **Step 4: Split `LessonView.tsx`.** It keeps the state (step, open part, exercise view, tab, player) and renders one of two arrangements of the same pieces. Move the step list to `StepList.tsx`. Remove the scroll bookkeeping that only served the old single-column page (`readingAt`, `closeCardAndReturn`'s scroll maths) once nothing needs it.
- [ ] **Step 5: Build `SidePanel`, `Outliner`, `StepTimeline`, `Sheet`.**
- [ ] **Step 6: Look at it** at 1440x900, 1280x800, 1024x768, 768x1024, 360x740 and 360x640: each tab, each sheet height, drag the sheet, step through with the timeline and with Back and Next, open a part from the model and from the outliner, play it, resize across 1024 px with a part open. Use only the keyboard for one full pass on the PC layout.
- [ ] **Step 7: Run every check** in Global Constraints. Expected: all pass.
- [ ] **Step 8: Commit** as "Lay the lesson out like Blender, with a sheet on phones".

---

### Task 6: Pointing card, round menu and compare

Designs 17, 18 and 9.

**Files:**
- Create: `web/src/lib/cardPlace.ts`; Test: `web/src/lib/cardPlace.test.ts`
- Create: `web/src/components/viewport/PointingCard.tsx`, `web/src/components/viewport/PieMenu.tsx`, `web/src/components/viewport/CompareHandle.tsx`
- Modify: `web/src/components/viewport/stage.ts`, `web/src/components/viewport/Viewport.tsx`, `web/src/components/viewport/ToolColumn.tsx`, `web/src/components/viewport/HintLine.tsx`, `web/src/components/LessonView.tsx`, `web/src/lib/frames.ts`, `web/src/lib/frames.test.ts`, `ARCHITECTURE.md`, `CHECKLIST.md`, `AI_ACTIVITY.md`

**Interfaces:**
- Produces, in `cardPlace.ts`: `placeCard(part: { x: number; y: number }, viewer: { width: number; height: number }, card: { width: number; height: number }, margin: number): { left: number; top: number; anchor: { x: number; y: number } }`. The card goes on the side of the viewer away from the part, vertically centred on the part but kept inside the viewer by `margin`; `anchor` is the point on the card's near edge where the line starts.
- Produces, `Stage.setCompare(before: Look | null, split: number): void`: with a look, the part of the picture left of `split` (0 to 1 of the width) draws `before` and the rest draws what `show` was given, with the same camera.
- Produces, in `frames.ts`: `frameBefore(lesson: Lesson, stepId: string): Frame | null`, the frame of the step before, or null for the first step or when it equals this step's frame.

**Behaviour:**
- Pointing card (design 17), from 1024 px: the open part's card is drawn inside the viewer at `placeCard`'s position with an SVG line from `anchor` to the part's dot, both following the camera. It scrolls inside when taller than the viewer. It never covers the part's dot. Under 1024 px the card stays in the sheet.
- Round menu (design 18): press and hold a part's dot for 500 ms, right-click it, or press the Menu key or Shift + F10 on it. Four buttons round the point: Watch it made (disabled without `make`), Go to its step (disabled without `step`), Look from below (or "Look from above" when the camera is below), Close. It is an ARIA menu: arrow keys move, Enter chooses, Escape closes and gives the focus back to the dot. It is kept inside the viewer at its edges. A hold does not also count as a tap. The hint line gains "Hold a part for more".
- Compare (design 9): a Compare toggle in the tool column, after Ghost, enabled on a step that has a `frameBefore`. On: a vertical handle across the viewer at the middle, with "Before" and "After" labels, draggable and movable with Left and Right (it is a slider with `aria-valuetext`). Changing step keeps Compare on if the new step can be compared, otherwise switches it off. Opening a part switches it off.

- [ ] **Step 1: Write the failing tests.** `cardPlace.test.ts`: a part at x 200 in a 1000 wide viewer puts the card on the right, at x 800 on the left; the card's top is never above `margin` nor its bottom below the viewer height minus `margin`; `anchor` lies on the card's edge that faces the part. `frames.test.ts`: `frameBefore(lesson, "s1")` is null; `frameBefore(lesson, "s6")` is the frame of `s5`; `frameBefore(lesson, "s3")` is null because `s2` shows the same thing.
- [ ] **Step 2: Run** `npm test` in `web/`. Expected: the new tests fail.
- [ ] **Step 3: Implement `cardPlace.ts` and `frameBefore`.**
- [ ] **Step 4: Build `PointingCard`, `PieMenu`, `CompareHandle` and `Stage.setCompare`** (two scissored draws of the same camera).
- [ ] **Step 5: Look at it** at 1280x800 and 360x640: the card pointing at a part on each side of the model while turning it; the menu by hold, by right-click and by keyboard, at a dot near each edge; Compare on steps 5 and 6, dragged to both ends, then Next to a step that can't be compared.
- [ ] **Step 6: Run every check** in Global Constraints. Expected: all pass.
- [ ] **Step 7: Document and commit.** `ARCHITECTURE.md`: a short "Lesson page" section naming the viewer's pieces and what each tap does. `CHECKLIST.md`: move S-6 and S-10 to Done and add a "Blender look" line listing designs 1 to 20 as built. Commit as "Add the pointing card, the round menu and compare".
