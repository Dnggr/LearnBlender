# Final review: phase-0-1 (abe8bc3..fe3f15a)

How it was reviewed: I read every hand-written source and test file directly, in several passes, instead of the diff file. Not read: the lockfile, the icon components and the generated copies.

I ran:

- The root tests (16 pass) and web tests (54 pass).
- `tsc`, ESLint and `sync:check`, all clean.
- Two throwaway scripts in Blender 5.3.1 background mode.

I did not run the extension test suite, `next build`, the solution script, a browser or a Blender window. Statements about those are from reading.

### Strengths

- The contracts agree across tasks. Lesson schema, Python checker, TypeScript types and file paths match, and one shared vector tests both ends of the result link.
- The rules are read-only, read the live edit mesh, and handle a linked duplicate that is the one in Edit Mode. One broken check doesn't hide the others.
- `/r` judges from `checks` only. Bad links write nothing, and a later failure never removes a pass.
- The viewer draws only on change, ignores stale loads, releases its WebGL context, rebuilds after context loss and leaves the page usable when WebGL fails.
- The sync script validates everything before writing, and removes orphaned copies.
- Load starter also works when the active collection is hidden or excluded: Blender falls back to the scene collection (tried).
- On an extension update, Blender 5.3.1's extension code clears the add-on's submodules, so the `@cache` on lessons should not go stale (read, not run).

### Issues

#### Critical (Must Fix)

**R-1. In a new Blender file the starter slab is hidden inside the default cube**
- Where: `lessons/2-03-extrude.json:15` (s1), `:22` (s2), `:142` (exercise); `extension/blearn/ui.py:75-91`.
- What: the default cube spans -1..1 on every axis. The slab spans x -1..1, y -0.6..0.6, z 0.7..0.8, so it is entirely inside the cube. No lesson, page or extension text mentions the cube.
- Trigger: open Blender, install the extension, press Load starter file. I did this in the factory scene and cast rays at the slab from 200 directions. All 200 hit `Cube` first.
- Why it matters: this is the normal first run. Step 1 promises a floating slab, but the learner sees only the cube. Step 2 says to click the slab, which picks the cube, and Tab then edits the cube. The corner squares in s5 don't exist there. If they rename the cube `Table`, the checker gives 3/4 and asks "Did you extrude every leg?".
- Fix: at the start of s1, tell the learner to delete the default cube first (click it, press X, confirm). Repeat it in the exercise and in the "Use it" section of `/extension`. Also have `load_starter` report a warning when another visible mesh's bounds overlap the new object, for example `"Cube" is covering the slab. Delete or hide it.` Do not delete or move the learner's objects.
- Test gap: every add-on test starts from an empty scene. Add one that loads the starter into the factory scene.

#### Important (Should Fix)

**R-2. The downloadable zip sends results to `http://localhost:3000`, and no deploy step says to change it**
- Where: `blearn.config.json`, `extension/blearn/config.json`, `web/public/downloads/blearn-0.1.0.zip`, `CHECKLIST.md`, `web/src/app/extension/page.tsx` ("If Send to site opens the wrong address").
- Trigger: deploy the site, download the zip from it, press Send to site. The browser opens localhost, and the lesson is not ticked.
- Why it matters: it breaks the last Phase 1 "done when". README explains `siteUrl` only at the very end, and the checklist has no such step. The help text on `/extension` tells the learner to clear Site address, which returns them to localhost.
- Fix: add an ordered deploy list to README and CHECKLIST: deploy, set `siteUrl`, run `npm run build:extension`, commit the zip, redeploy. Make the build print a clear warning when `siteUrl` is localhost. Reword the help text to say "enter this site's address".

**R-3. Four legs of uneven length get a misleading hint**
- Where: `lessons/2-03-extrude.json:153`, `extension/blearn/rules.py:46-62`.
- Trigger: extrude the legs one at a time by mouse, ending more than 1 cm apart. With feet at 0, 2, 4 and 6 cm the result was "Touches the floor in 1 place, needs 4" and "Did you extrude every leg?".
- Why it matters: the verdict is right, but the learner did extrude every leg and gets no useful direction. This is a likely mistake when working without the steps, and a useful hint is the core promise.
- Fix: change the hint to cover both cases, for example "Did you extrude every leg, and are they all the same length? Select all four squares and extrude them together." Add a common-mistakes entry and an uneven-legs test.

**R-4. Results from the previous file stay on screen, and can be sent**
- Where: `extension/blearn/ui.py:18`, `:109-116`, `:141-151`.
- Trigger: get 4/4, then open another file. `last_results()` was still set after a file load, so the panel shows 4/4 for a scene that was never checked and Send to site stays enabled.
- Why it matters: it shows a wrong verdict for the open scene and can tick a lesson from it.
- Fix: clear the results in a persistent `load_post` handler, removed in `unregister()`. Compare `lesson_id` in `draw()` through a helper shared with `poll()`. Test both.

**R-5. The committed zip is already out of date, and nothing detects it**
- Where: `web/public/downloads/blearn-0.1.0.zip`.
- What: its `lessons/2-03-extrude.json` differs from the current copy. All other files match.
- Why it matters: it does no harm today, because the extension ignores the new fields. But the fixes here change rules, hints and the panel, and a forgotten rebuild would ship the old checker with no failing test.
- Fix: rebuild after the fix wave. Add a test that compares each zip entry with `extension/blearn/`, and that `VERSION` in `extension/page.tsx` matches the manifest.

#### Minor (Nice to Have)

- **R-6.** `rules.py:30-31`, `:55-57`: the two rulings from Task 2 (3 decimals in the scale message, ignore vertices without faces) are not in the code yet. Apply them, and update `test_scale_applied_broken`.
- **R-7.** `lessons/2-03-extrude.json:145-147`: three checks have no hint. On `/r` a failed one shows only its label under "Fix this in Blender", because the link carries no detail. Add short hints. The panel would then show both detail and hint, so keep them different.
- **R-8.** `scripts/sync-lessons.mjs:149-153`: `siteUrl` accepts any text. `blearn.vercel.app` without `https://` would build a link that is not a web address. Require `http://` or `https://`, and treat the add-on preference the same way.
- **R-9.** If the learner skips "Delete your practice table", Blender names the new one `Table.001` (tried), and the checker judges the old `Table`. The exercise text does say to delete it. A line in common mistakes would help.
- **R-10.** `starter.blend` was saved by 5.3.1, but the course targets 5.2 LTS. Opening it in 5.2 is unproven. Once 5.2 is installed, run `npm run solutions`, `npm run test:blender` and `npm run build:extension` with it.
- **R-11.** `ModelView.tsx:328`: when a step changes both the view and the model, the camera moves at once while the old model is still showing. On a slow connection the old model jumps first. Apply the view when the new model is shown.
- **R-12.** `ModelView.tsx:315`: context loss rebuilds the viewer with no limit. A device that keeps losing its context would loop. Stop after about 3 attempts and show the fallback message.
- **R-13.** `rules.py:27`: scale inherited from a scaled parent passes (tried). Harmless in this lesson, but worth knowing before the export lessons.
- **R-14.** `web/src/lib/result.test.ts:6` reads `../contract` with no skip, unlike `lessons.test.ts`. `npm test` fails in a checkout that has only `web/`. By reading, no non-test file in `web/` imports from outside it, so a Vercel build should not be affected.
- **R-15.** Check labels are React keys in `ResultApp.tsx` and `LessonParts.tsx`, but the validator does not require them to be unique. Use the index, or validate.
- **R-16.** `CHECKLIST.md` says "None known" under Bugs and "None yet" under Suggestions. The ledger is git-ignored, so its open items will be lost. Copy the ones left open into the checklist.
- **R-17.** The add-on declares GPL-3.0-or-later, but neither the repo nor the zip has the licence text. Add a `LICENSE` file before sharing it. The rulve reference has no licence file either. It appears to be the owner's own repo, so I see no conflict.

### Deferred-list triage

| Item | Decision | Reason |
| --- | --- | --- |
| T1 card says faces are left "on top of the old ones" | fix now | Teaches something wrong, and contradicts the mistakes entry |
| T1 `top` hotspot says the top lines mark the leg squares | fix now | The learner must pick the underside squares |
| T1 s4 never says "Press Ctrl + Numpad 7" | fix now | One sentence, and s1 and s2 are being edited anyway |
| T1 vector test should assert re-encoding | leave | The Python test already checks the exact encoding |
| T1 sync ignores a missing `.glb` or `.blend` | leave | A web test and the solution script cover it. Do it before Phase 2 |
| T2 `run_tests.py` passes with 0 tests | fix now | One line, and otherwise a broken discovery looks green |
| T2 snapshot omits edges and edge/face selection | leave | The rules contain no writes |
| T2 Curve subtest | leave | Same code path as the tested Empty |
| T3 starter, slab and select not re-verified | leave | The web tests count edges in `slab.glb`, and the add-on tests load the starter |
| T3 goal import checks size, not position | leave | Geometry is fixed and the hotspots are checked on the source mesh |
| T3 script deletes assets before building | leave | Files are in git and easy to restore |
| T3 zero hotspots passes silently | leave | The sync validator rejects an empty list |
| T3 `starter.blend` changes every run | leave | Documented in README |
| T4 stale results in `draw()` and after a file load | fix now | Confirmed for file load, see R-4 |
| T4 `register()` can half-register | leave | Needs a corrupt lesson, which the sync validator blocks. Easy to include with R-4 |
| T4 test hard-codes localhost | fix now | The test fails as soon as the owner sets the real `siteUrl` (R-2) |
| T4 empty lesson list | leave | Cannot happen in a built zip |
| T4 corrupt `starter.blend` raises | leave | Reproduced as a raised error. Needs a damaged install, and Blender still shows the error |
| T4 stale zip undetected | fix now | It has already happened, see R-5 |
| T5 deck failure blocks `markPassed` | fix now | Progress matters more than cards, and it is a reorder |
| T5 `recordPass` untested | fix now | It is the only code that records a pass. Move and test it with the reorder |
| T5 `/r` verdict not announced | leave | Accessibility polish. Good early Phase 2 item |
| T5 `VERSION` hard-coded | fix now | Covered by the R-5 test |
| T5 body background covers the glow | leave | Cosmetic |
| T6 partial `createStage` leak, textures not disposed | leave | Rare, and current models have no textures. Needed once Level 3 adds them |
| T6 dragging from a dot does not orbit | leave | The rest of the canvas works |
| T6 wheel over the viewer zooms | leave | Normal for a 3D viewer |
| T6 hard-coded active nav link | leave | Correct with one lesson. Fix with the second |

Rulings: I disagree with none. Two notes:

- Testing on 5.3.1 was reasonable, but R-10 should be done before anyone uses 5.2.
- Leaving the deploy to the owner is right, but it needs the written steps in R-2.

### Declined to judge

- Phase 2 features (level map, review page, backup, Show me, more lessons): out of scope.
- A pass sent from the PC does not appear on the learner's phone: the plan stores progress per browser, and backup is Phase 2.
- The guided practice table can pass the lesson without the "Your turn" rebuild: step s8 tells the learner to check it, and the extension cannot tell them apart.
- Short legs, or a table floating above the grid, pass: the plan defines the floor as the object's own lowest point.
- Doubled points left by a cancelled extrude are not checked: that needs a rule from Phase 3.
- Tables made with unapplied modifiers are judged on the base mesh: the lesson does not teach modifiers.
- Edits made after a check are not in the sent result: the button sends the last check, by plan.
- Forged result links: the spec accepts this.
- Whether the slab is visible while the viewport is in Local View: needs a Blender window.
- Unknown lesson id returning 200 then 404: accepted in the ledger as framework behaviour.
- Accuracy of hotkeys, menus and the manual URL, and live browser behaviour: other agents are covering these.
- Speed on a weak GPU, a real phone, Safari and Firefox: cannot be tested from this seat.

### Assessment

**Ready to use?** With fixes.

The code is sound and the parts agree with each other, but R-1 stops a beginner at the first step in a normal new Blender file. Fix R-1 to R-5 and the "fix now" items, then rebuild the zip. R-2 also needs the real site address once the owner deploys.
