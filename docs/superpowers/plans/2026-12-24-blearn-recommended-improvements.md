# Blearn Recommended Improvements Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make lesson `2-03-extrude` teach better as a step-by-step tutorial: a walkthrough you can step through, clickable parts that explain in numbered actions, and a practice exercise (a bench) that is real practice rather than a repeat of the steps.

**Architecture:** Same as Phase 1: `lessons/<id>.json` is the only source for lesson text, hotspots and checks; `solutions/<id>.py` builds the models in Blender and proves the checks; `scripts/sync-lessons.mjs` validates and copies into `web/` and `extension/blearn/`. This plan adds one check rule, a few optional lesson fields, and client-only site features that store everything in `localStorage`.

**Tech Stack:** Next.js 16.5.0, React 19, Tailwind 4, Three.js, Vitest · Blender Python API (extension, minimum 5.2.0) · Node 22 built-in test runner.

**Spec:** `PLAN.md` (product spec) and `docs/reports/2026-12-24/suggestions-report.md` (this plan implements S-1, S-7, S-8, S-17, S-18 and the Back/Next and remembered-step parts of S-4; the owner asked to keep the focus on teaching through step-by-step tutorials, so S-2, S-5, S-14 and the wake lock are not built). The current lesson contract is documented in `ARCHITECTURE.md`; read it before changing the lesson file.

## Global Constraints

- Edit only the source lesson `lessons/2-03-extrude.json`, then run `npm run sync`. Never hand-edit the copies in `web/src/generated/`, `web/public/lessons/` or `extension/blearn/lessons/`. `npm run sync:check` must pass at the end of every task.
- Blender: use the 5.2 Python API only. Never open a Blender window: background mode only (`node scripts/run-blender.mjs …`, `npm run test:blender`, `npm run solutions`, `npm run build:extension`). For every command that starts Blender, set `TEMP` and `TMP` to a scratch folder so Blender writes nothing into the user's real temp folder.
- Checks must work in Object Mode and Edit Mode and never change the user's scene. Rules keep the `(ok, detail)` two-tuple signature. Test every rule against one correct and one broken scene. Allow tolerances, never exact vertex counts.
- No backend, login, database or AI calls. Site state lives in `localStorage` under the `blearn:` prefix; missing, corrupt or unavailable storage reads as empty and never throws.
- Lesson text: every Blender hotkey, menu path or behaviour must be one that `docs/reports/2026-12-24/factcheck-report.md` marks CONFIRMED, or carry the word `VERIFY`. Write original wording.
- Lessons must read well on a phone (360 px wide): no horizontal scroll, touch targets at least 44 px.
- Next.js: read `web/AGENTS.md` and the docs in `web/node_modules/next/dist/docs` before writing Next.js code. Read `location`, `localStorage` and `navigator` only in effects or handlers on the client.
- Any change to the lesson or the extension means `npm run build:extension` before the task's final commit, so the committed zip and its hash list match.
- Every task appends a dated entry to `AI_ACTIVITY.md`, updates `ARCHITECTURE.md` when the lesson contract changes, and moves the suggestions it implements out of `CHECKLIST.md`'s Suggestions list into a "Done" line.
- This PC's PATH breaks `npm run`: in Git Bash first run `export PATH="/c/Users/MY PC/AppData/Local/pi-node/current:$PATH"`. Do not change system settings.
- Commit locally on the current branch. Never push, never deploy. No personal names or email addresses in anything written.

## Review Focus

1. A learner who followed the steps and renames the finished table to `Bench`: the new check fails with a sentence that tells them what a bench needs, and the other checks still pass. (Task 1)
2. A bench that is moved, lifted, rotated about Z, or built with a different backrest (only the middle face pulled up, or a taller one): still passes. (Task 1)
3. A hotspot whose `do` is malformed (not an array, empty, more than 5 lines, a non-string line): the sync script reports it by hotspot id in one error, not a stack trace. (Task 2)
4. A saved step id that no longer exists in the lesson (the lesson was edited): the page opens on the finished model and does not throw. (Task 2)

---

### Task 1: Bench exercise

The follow-along keeps building a table. "Your turn" becomes a bench: the same starter slab, four legs down 0.7 m, then the three top faces along one long edge pulled up 0.6 m as a backrest, named `Bench`.

**Files:**
- Modify: `lessons/2-03-extrude.json`, `contract/result-link.vector.json`, `ARCHITECTURE.md`
- Modify: `extension/blearn/rules.py`; Test: `extension/tests/scenes.py`, `extension/tests/test_rules.py`, `extension/tests/test_checker.py`, `extension/tests/test_addon.py`, `extension/tests/test_result_link.py`
- Modify: `solutions/2-03-extrude.py`, `solutions/common.py`; generated `lessons/assets/2-03-extrude/bench.glb` and the synced copies; rebuilt `web/public/downloads/` zip and hash list
- Modify: `scripts/sync-lessons.mjs`; Test: `scripts/sync-lessons.test.mjs`
- Modify: `web/src/lib/lessons.ts`, `web/src/components/LessonView.tsx`, `web/src/components/LessonParts.tsx`; Test: `web/src/lib/lessons.test.ts`, `web/src/lib/result.test.ts`

**Interfaces:**
- Consumes: the current rules, checker, solution helpers and lesson contract (see `ARCHITECTURE.md`).
- Produces:

```python
# rules.py, registered in RULES as "top_coverage"
def top_coverage(context, name: str, at_most: float, tolerance: float = 0.01) -> Result
```

  Lesson field `"exerciseModel": "bench.glb"` (optional string, a file in `lessons/assets/<id>/`; TypeScript `exerciseModel?: string` on `Lesson`).

**Behaviour:**
- `top_coverage`: among faces whose world-space normal points up (normal · Z > 0.5), let *total* be the sum of their areas and *top* the sum for those whose vertices all lie within `tolerance` of the object's highest world Z (vertices that belong to no face are ignored). The check passes when `top / total <= at_most`. Fail detail, with whole-number percentages: `The highest part covers 100% of the object seen from above, needs 25% or less`. Missing object, non-mesh and faceless mesh give the same details the other mesh rules give.
- Bench geometry (Blender coordinates, metres), from the starter slab: legs as in the table; backrest = the three top faces with y between 0.45 and 0.6 (x −1…−0.85, −0.85…0.85, 0.85…1) extruded up 0.6, so the bench's highest point is z = 1.4.
- Lesson checks, in this order: `object_exists` (`Bench`), `scale_applied`, `no_ngons`, `ground_contacts` (count 4), `top_coverage` (`at_most` 0.25). Each has a `label` and a `hint`; the `top_coverage` hint tells the learner to pull up only the faces along one long edge of the top.
- Follow-along steps end with renaming the object to `Table`. No step tells the learner to press Check my work or Send to site; the last step points to Your turn instead. Hotspots and cards that mention checking are reworded to match.
- Exercise text: start a new file (with the default-cube reminder already used in step 1), load a fresh starter slab, build the bench without steps, name it `Bench`. Three hints graded idea → method → nearly the answer, for the bench.
- `contract/result-link.vector.json` becomes a five-check payload: `{"v":1,"lesson":"2-03-extrude","passed":4,"total":5,"checks":[1,1,1,0,1],"ext":"0.1.0","blender":"5.3.1","at":1766563200}` with its recomputed fragment.
- `solutions/2-03-extrude.py` additionally: builds the bench and exports `bench.glb`; asserts the bench passes every check; asserts a three-legged bench fails exactly `ground_contacts`; asserts the finished follow-along table renamed `Bench` fails exactly `top_coverage` (the rule for every future lesson: the follow-along model must fail the exercise). `common.py` gains whatever small helper keeps that readable.
- `validateLesson`: `exerciseModel`, when present, is a non-empty string ending in `.glb`.
- Review finding X-4 (`docs/reports/2026-12-24/fixwave-rereview.md`): the solution script's keep-the-old-starter logic may refuse to rebuild `starter.blend` when run under a different Blender version than the one that saved it. Make the comparison depend only on the slab's geometry, material and name, and say in the report how you checked it.
- Site: Your turn shows a "See the bench in 3D" control that puts `exerciseModel` in the lesson's existing viewer (no second WebGL canvas), labelled as the thing to build, with no hotspots and without the "no parts to tap" line. Leaving it (choosing a step or the finished model) works as before. The checks list shows all five labels.

- [ ] **Step 1: Write the failing extension tests.** `scenes.py` gains `make_bench(legs=4, backrest="edge", name="Bench", location=(0,0,0), rotation_z=0.0)` where `backrest` is `"edge"` (three faces), `"middle"` (only the middle face) or `"none"`.

```python
# test_rules.py
test_top_coverage_bench_ok                      # make_bench() -> (True, "")
test_top_coverage_plain_table_fails             # make_table(name="Bench") -> detail == 'The highest part covers 100% of the object seen from above, needs 25% or less'
test_top_coverage_middle_backrest_ok            # backrest="middle"
test_top_coverage_moved_and_rotated_ok          # location=(3,-2,1.5), rotation_z=0.6
test_top_coverage_edit_mode_reads_live_mesh     # table in Edit Mode, extrude the backrest via bmesh.from_edit_mesh, stay in Edit Mode -> ok
test_top_coverage_non_mesh_and_missing          # same details as the other mesh rules, nothing raises
test_top_coverage_does_not_change_scene
# test_checker.py
test_real_lesson_bench_passes                   # summarize == (5, 5)
test_real_lesson_three_legged_bench             # only ground_contacts fails, with its hint
test_real_lesson_table_renamed_bench            # only top_coverage fails, with its hint
# test_result_link.py: the vector test now covers the five-check payload
```

- [ ] **Step 2: Run** `npm run test:blender`; confirm the new tests fail because `top_coverage` does not exist.
- [ ] **Step 3: Implement `top_coverage`**, update the lesson source (checks, steps, exercise, hints, `exerciseModel`), the contract vector, and any existing test that pinned four checks or the old exercise.
- [ ] **Step 4: Run** `npm run test:blender`: all pass, no warnings.
- [ ] **Step 5: Extend the solution script**, then run `npm run solutions`. Expected: exit 0 with a summary that names all three proofs (bench passes, three-legged bench fails `ground_contacts`, table renamed Bench fails `top_coverage`) and `bench.glb` written, under 200 KB.
- [ ] **Step 6: Sync script and site.** Write the failing tests first: `validateLesson` accepts `exerciseModel: "bench.glb"` and rejects `exerciseModel: 5`; `lessons.test.ts` expects five checks, a `top_coverage` check, and that the `exerciseModel` file exists in `public/lessons/<id>/`; `result.test.ts` decodes the five-check vector and judges it as failed on the fourth check. Then implement, including the Your turn viewer control.
- [ ] **Step 7: Run everything:** root `npm test`, `npm run sync:check`; `npm run build:extension`; `npm run sync:check`; in `web/`: `npm test`, `npm run lint`, `npm run build`.
- [ ] **Step 8: Browser check** (production build, Chrome via Playwright from a temp folder, 1280×800 and 360×740): "See the bench in 3D" shows the bench with its backrest, returning to a step works, the five checks are listed, no console errors, no horizontal scroll. `/r` with the new vector fragment shows the fourth check failed with its hint and stores nothing; an all-ones five-check fragment ticks the lesson. Screenshots saved outside the repo and looked at.
- [ ] **Step 9: Commit:** `git commit -m "Make the 2-03 exercise a bench the follow-along table fails"`.

---

### Task 2: Step-by-step walkthrough and action-first part cards

**Files:**
- Modify: `lessons/2-03-extrude.json`, `ARCHITECTURE.md`, `CHECKLIST.md`
- Modify: `scripts/sync-lessons.mjs`; Test: `scripts/sync-lessons.test.mjs`
- Create: `web/src/lib/lessonStep.ts`; Test: `web/src/lib/lessonStep.test.ts`
- Modify: `web/src/lib/lessons.ts`, `web/src/components/LessonView.tsx`, `web/src/components/LessonParts.tsx`, `web/src/components/ModelView.tsx`, `web/src/app/extension/page.tsx`; Test: `web/src/lib/lessons.test.ts`
- Rebuilt: synced copies, extension zip and hash list

**Interfaces:**
- Consumes: the viewer's existing camera `look()` function and the lesson view's existing step selection.
- Produces:
  - Lesson contract: `hotspots[].do`, an optional array of 1 to 5 short action lines (strings); TypeScript `do?: string[]` on `Hotspot`.

```ts
// lib/lessonStep.ts
export const STEP_STORE = "blearn:step:v1"
export function loadStep(lessonId: string, validStepIds: string[], storage?: Storage): string | null
export function saveStep(lessonId: string, stepId: string | null, storage?: Storage): void   // null removes the entry; never throws
```

**Behaviour:**
- **Part cards lead with actions.** When a hotspot has `do`, its card shows those lines as a numbered list first, then `how` as the reason. Without `do` the card is unchanged. `validateLesson` reports, naming the hotspot id, a `do` that is not an array of 1 to 5 non-empty strings.
- **Lesson content, in the source file.** Every hotspot whose part the learner makes gets a `do` list that is complete on its own (for the leg: enter Edit Mode, switch to face select, select the four corner squares underneath, extrude 0.7), and its `how` is trimmed to one or two sentences of why. The Table top card says the slab's cut lines were made for the learner and that they will cut their own in the loop cut lesson.
- **Prerequisite line.** One line above the first step says what must be ready on the PC (Blender 5.2 or newer with the Blearn extension installed) and links to `/extension`. `/extension` says to open that page on the PC, because the download must land there.
- **Back and Next.** Beside the "Step N of M" indicator, Back and Next buttons move one step using the existing step selection (the model swaps and the step scrolls into view). Back on step 1 and Next on the last step are disabled. From the finished-model view, Next goes to step 1. On a phone they are reachable without scrolling away from the viewer.
- **Remember the step.** The selected step is saved per lesson with `saveStep` and restored on return with `loadStep`, which returns `null` for a missing, corrupt or unknown step id. Returning to the finished model clears it. Restoring must not scroll the page on load.
- **"Go to step N" lands in view (review finding X-1).** On a phone, the part card's "Go to step N" button currently scrolls the target step under the pinned viewer (at 360×740 step 6 sits behind it; at 360×640 step 5 is fully hidden), because the card still takes up space when the scroll target is measured and is removed afterwards. Every way of reaching a step (Go to step N, Back, Next, tapping a step, restoring a saved step by the user's action) must leave the whole top of that step visible below the pinned viewer at 360×740 and 360×640. Details and a suggested fix are in `docs/reports/2026-12-24/fixwave-rereview.md` (X-1, X-2); also fix X-2 there (the reading place is lost by some ways of closing a card on a phone).
- **View buttons.** The viewer gets Top, Front, Below and a reset-to-default control that call the existing `look()`. They are real buttons with labels for screen readers, reachable by keyboard, at least 44 px on a phone, and placed so they do not cover the model or the part dots at 360 px. A step's own `view` still applies when the step is chosen.

- [ ] **Step 1: Write the failing tests** (pass a fake `Storage`):

```js
// scripts/sync-lessons.test.mjs
test("validateLesson accepts a hotspot with a do list", …)
test("validateLesson reports a do that is empty, too long, not an array, or holds a non-string, naming the hotspot", …)
```

```ts
// web/src/lib/lessonStep.test.ts
it("returns null when nothing is saved, the JSON is corrupt, or storage throws")
it("returns the saved step only when it is one of validStepIds")
it("saves per lesson without touching another lesson's entry")
it("saveStep(null) removes only that lesson's entry")
it("saveStep never throws when storage throws")
// web/src/lib/lessons.test.ts
it("every hotspot with a do list has 1 to 5 non-empty lines")
it("the leg hotspot's do list mentions Edit Mode, face select and extrude")
```

- [ ] **Step 2: Run** root `npm test` and `web` `npm test`; confirm the new tests fail.
- [ ] **Step 3: Implement** the validator, the lesson content, `lessonStep.ts`, then the UI (part card, prerequisite line, Back/Next, remembered step, view buttons) and the docs.
- [ ] **Step 4: Run:** root `npm test`, `npm run sync`, `npm run sync:check`; `npm run test:blender`; `npm run build:extension`; `npm run sync:check`; in `web/`: `npm test`, `npm run lint`, `npm run build`.
- [ ] **Step 5: Browser check** (production build, Chrome via Playwright from a temp folder, 1280×800 and 360×740 with touch emulation): Back/Next walk every step and disable at the ends; after each of Go to step N, Back, Next and tapping a step, the step's top edge is below the viewer's bottom edge at 360×740 and 360×640 (measure it); reload on step 5 returns to step 5 without the page jumping; the leg's part card shows numbered actions before the reason and is not clipped at 360×640; the view buttons show top, front and underside and work by keyboard; the prerequisite line is above step 1 and its link works; no console errors; no horizontal scroll at 360. Screenshots saved outside the repo and looked at.
- [ ] **Step 6: Commit:** `git commit -m "Add step walkthrough, action-first part cards and view buttons"`.
