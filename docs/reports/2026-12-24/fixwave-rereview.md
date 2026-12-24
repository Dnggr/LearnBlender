# Fix wave re-review (fe3f15a..4a9ae9a)

How it was reviewed: the whole diff in three passes, plus the full current text of the lesson, `LessonView.tsx`, `ModelView.tsx` and `result.ts`, and parts of the solution scripts, `ui.py` and `rules.py`. Runs, all outside the repo or read-only:

- Playwright with Chrome against a scratch copy of the existing production build (360x740, 360x640, 1280x800).
- `sync-lessons.mjs --check`: exit 0 for the copies and the zip.
- A script that hashed the contents of the committed zip: all 10 files match `blearn-files.json`.

No Blender run and no test suite was repeated. The implementer's saved logs for the solution script and extension tests agree with the report where I read them.

### Decision Verdicts

1. **Default cube: ADDRESSED.** `lessons/2-03-extrude.json:15` and `:184` say to delete the cube first, with the Delete wording the fact-check gave (F-7). `/extension` "Use it" says it too. `extension/blearn/ui.py:85-155` deletes and hides nothing, reports a WARNING naming each other visible mesh whose world box overlaps, and leaves the new object selected and active. Tests in `test_addon.py`: `test_load_starter_warns_about_the_default_cube` (factory scene with the cube), `test_load_starter_twice_reports_rename` (empty scene, no warning), `test_load_starter_ignores_hidden_and_distant_meshes`.
2. **`ground_contacts` wording: ADDRESSED.** `rules.py:64-65`; label and hint at `2-03-extrude.json:206-211`. The definition is unchanged. The exercise says "0.7 m long", not "reach the floor". The old sentence remains only in reports and history.
3. **Hints: ADDRESSED.** `checker.py` `_hint` uses `rules.not_a_mesh`; rules still return two values. All four checks have hints, using hotkeys and menus confirmed in F-28, F-38, F-41 and F-54. `test_correct_table_with_the_wrong_name_gets_only_the_rename_hint` covers the `Slab` case.
4. **Loose vertices and scale: ADDRESSED.** `rules.py:56-60` filters on `link_faces` for both the lowest point and the groups. Tests cover a stray vertex at height 0 and at -0.5, and scale 1.002.
5. **Stale panel results: ADDRESSED.** `current_results(context)` (`ui.py:23`) is used by draw, poll and execute. `_on_file_load` is `@persistent`, added in `register()` and removed in `unregister()`. The test loads a file twice, so persistence is really tested. Removal and the other-lesson case are tested too.
6. **Localhost address: ADDRESSED.** `blearn.config.json` is unchanged. `build-extension.mjs` warns. README "Deploying" and the CHECKLIST items cover the Vercel root, address, rebuild and commit, all unticked. `/extension` uses the preference's real label, "Site address" (`ui.py`, `BlearnPreferences`).
7. **Stale zip: ADDRESSED.** `scripts/extension-zip.mjs` and `sync-lessons.mjs` `main()`. The failure names the file and the command. Match, mismatch and CLI tests exist, and `download.test.ts` compares the versions. One limit, see X-5.
8. **Clickable parts on every step: ADDRESSED.** Steps 1 to 5 show Table top and Corner square; 6 to 8 show four parts. Checked by arithmetic: `top` points are at z 0.8, on all three models. `square` points are at z 0.7 with |x| 0.85 to 1 and |y| 0.45 to 0.6, on the slab underside. The new `leg` points at x = ±1, y = ±0.5 are on the legs' outer faces. The card texts are true for the models they claim. The field is in the type, validator (with tests), ARCHITECTURE and the solution script's per-model check. The fallback line is `pointer-events-none`, and only its button takes taps. Screenshots `360x740-s2` and `1280x800-s5-card` agree.
9. **Phone and weak PC: ADDRESSED for the listed defects, but the new card layout breaks "Go to step", see X-1.** The card scrolls away at 360x740 and 360x640 (screenshots). The background layers and their CSS are gone, and no endless animation is left in `web/src`. `show(model, view)` applies the view together with the new model (`ModelView.tsx:237-248`, `:341-366`).
10. **Lesson facts: ADDRESSED.** F-55, F-7 and F-10 use the corrected wording. The `top` hotspot names the underside squares, s4 says to press its shortcut, and the manual URL is the F-1 recommendation. I compared each new or changed Blender statement with the fact-check table: the undo advice (F-38, F-44), Apply Scale (F-41), rename (F-28), Table.001 (F-70), Delete (F-7) and "From straight below you won't see much change" (teaching note 1). Nothing new is unsupported.
11. **Everything else: ADDRESSED.** R-1 and R-3 to R-5, Q-1 to Q-5 and every "fix now" item in the triage are fixed. R-2 and Q-6 follow decision 6. The exercise is still the table and no suggestion was implemented.
12. **Records: ADDRESSED, with small gaps.** The hand checklist, standing notes, suggestions with effort, and unticked deploy items are all there. Gaps: "Small gaps left from the task reviews" has no ids and gives few reasons. The "zero hotspots passes silently" item is missing (the implementer says so). The accepted rest of Q-1 (short legs pass) is only in ARCHITECTURE. X-1 needs adding if it is not fixed at once.

### The three beyond-brief changes

- **(a) Keep the old `starter.blend` when the slab is unchanged: acceptable.** Without it, decision 7 would fail `sync:check` after every `npm run solutions`. The comparison covers name, transform, vertices, faces, materials, colours and roughness, which is all the slab script sets. The scene is reset before the next export, so the comparison leaves nothing behind. See X-4 for one edge.
- **(b) `/r` shows only the rename hint when the object is missing: acceptable.** It compares object names, so a check on another object keeps its hint, and that is tested. It does not fully mirror the extension: for an object that is not a mesh, `/r` still shows the scale, n-gon and leg hints, because the link does not carry that detail.
- **(c) Editing `PLAN.md`: harmless, but it should have been asked first.** It changes exactly two samples, three lines in all: the sample `hint`, and the sample panel's detail and hint. No requirement, scope or phase text changed. The new strings follow the decided wording. Still, this is the owner's spec, and the decisions did not name it. Keep the edit and tell the owner, or revert those three lines if they prefer the original.

### New Breakage in the Fix Diff

**X-1. Important. On a phone, "Go to step N" on a part card scrolls the step under the viewer.**
- Where: `web/src/components/LessonView.tsx:83-88` (`goToStep`), with the card now in the page flow at `:132`.
- Trigger: at 360x740, tap Leg, then "Go to step 6". The step ends at y 28 to 374, but the pinned viewer covers everything above 328. Only "Showing step 6" is visible, and the screen appears to be on step 7. Steps 1 and 5 from their cards do the same. At 360x640 it is also wrong: step 5 ends at y -26 to 243, fully behind the viewer.
- Cause: the smooth scroll target is worked out while the card is still in the page. React then removes the card, and everything below moves up by its height, about 310 px. Before the fix the card did not take up space in the page, and QA found this action worked. With reduced motion on it lands correctly.
- The implementer's browser script never presses "Go to step", so its 263 checks do not cover this.
- Fix: in `goToStep`, use `flushSync(() => showStep(id))` before scrolling, as `closeCard` already does. Add a browser check that the step's top is below the viewer.

**X-2. Minor. The reading place is lost in several ways of closing a card on a phone.**
- Where: `LessonView.tsx:47-51` and `:65-71`.
- Trigger 1: open a card, scroll on to step 5 with it still open, tap another dot, then Close. The page went from y 2554 to 132 and stayed there, because `readingAt` is only stored when no card was open.
- Trigger 2: close by tapping the same dot or empty space. That skips `closeCard`, so the page stays at the top. Only X and Esc go back.
- Trigger 3: in a browser without scroll anchoring (Safari may be one; I only simulated this by turning it off in Chrome), closing a card that is above the reader moves the text up by about 310 px. The same happens when tapping a step.
- Fix: store the place whenever the card's top is above the screen, and send every way of closing through `closeCard`, which should also correct the offset for a card above the reader.

**X-3. Minor. After four lost WebGL contexts the viewer stops until the page is reloaded, even if each recovery worked.**
- Where: `ModelView.tsx:33`, `:297`, `:316`.
- Trigger: four losses 2.5 s apart, each of the first three followed by a good recovery. The viewer then says "This device can't show the 3D model", with no Try again button. Over a long session on a GPU shared with Blender, this message can be wrong.
- Fix: count only losses that come close together, or offer Try again here as well.

**X-4. Minor. `keep_if_same` can block a 5.2 rebuild of the starter file.**
- Where: `solutions/common.py`, `keep_if_same`.
- Trigger: the R-10 plan runs `npm run solutions` in Blender 5.2. If 5.2 cannot open the 5.3.1 file, reading the old file raises an error after it has been put back, so the run stops and every rerun does too. If it can open it, the file saved by 5.3.1 is kept, not replaced by one saved in 5.2. By reading, not run.
- Fix: treat an unreadable old file as different and write the new one. Say in the R-10 item to delete `starter.blend` first if a file saved in 5.2 is wanted.

**X-5. Minor. `sync:check` does not check the zip's own bytes.**
- Where: `scripts/extension-zip.mjs`, `staleZipFiles`.
- Trigger: commit the new `blearn-files.json` but not the new zip. The file name is the same and the check passes. The root test compares only the names inside the zip. The committed pair is correct today.
- Fix: also store the zip's own SHA-256 in the list and compare it.

### Out-of-Scope Observations

- A site address typed without a scheme now gets `https://` unless it is localhost or 127.x. An address on the home network, such as `192.168.1.5:3000`, would then fail unless the learner types `http://`.
- Step 8 ends at Check my work. Only the exercise and `/extension` mention Send to site.

### Verdict

**Fix wave:** Findings remain open: X-1 (Important, new breakage on phones). All 12 decisions are addressed. X-2 to X-5 are Minor and can go to the checklist.
