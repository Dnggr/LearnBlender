# AI activity log

## 2026-12-24: Task 1, repo scaffold, lesson source and sync script

**Built**

- Root files and docs.
- `lessons/2-03-extrude.json`: 8 steps, 4 hotspots, 4 mistakes, 4 checks, 3 hints and 7 cards.
- `contract/result-link.vector.json`, the shared result-link example.
- `scripts/sync-lessons.mjs`, which validates lessons and copies them into `web/` and `extension/`.

**Tested**

- 13 Node tests pass, and `sync` then `sync:check` exits 0.
- The lesson's extrude (four corner faces, 0.7 along the face normal) was run in Blender 5.3.1 in background mode. The feet landed at z = 0 with no ngons.
- Hotkeys and menu names were checked against the Blender Manual through search results, and against the keymap and menu scripts of Blender 5.3.1. The manual site blocks automated page loads, so nobody has opened the pages directly yet. Blender 5.2 itself was not tested.

## 2026-12-24: Task 2, check rules and checker

**Built**

- `extension/blearn/rules.py` with the 4 rules: `object_exists`, `scale_applied`, `no_ngons` and `ground_contacts`.
- `extension/blearn/checker.py`, which runs a lesson's checks and keeps going when one is unknown or raises.
- `scripts/run-blender.mjs` and `npm run test:blender`, which run the extension tests in Blender without a window.

**Tested**

- 24 tests pass in Blender 5.3.1 in background mode, in Object Mode and Edit Mode. They include the real `2-03-extrude` lesson with a correct table and a three-legged one.
- The runner exits 1 when a script raises or Blender can't start.
- Blender 5.2 was not tested because it is not installed. The rules have not been tried from a Blender window yet, since there is no panel.

## 2026-12-24: Task 3, solution script and model stages for 2-03

**Built**

- `solutions/common.py` with the shared scene, export and assert helpers.
- `solutions/2-03-extrude.py`, which builds the slab and table and stops at the first problem it finds.
- `slab.glb`, `select.glb`, `goal.glb` and `starter.blend` in `lessons/assets/2-03-extrude/`, plus their synced copies.
- `npm run solutions`, which runs the script and then the sync.

**Tested**

- In Blender 5.3.1 in background mode, the finished table passes 4/4 checks. A three-legged one passes 3/4 and says "Touches the floor in 3 places, needs 4".
- All 4 hotspots lie on the table's surface.
- `goal.glb` imports again as one mesh of 2.0 x 1.2 x 0.8 m. Each `.glb` is under 5 KB and keeps every corner point of the 3x3 grid.
- `starter.blend` holds only the `Slab` object, its mesh and its material. It was saved by 5.3.1 and has not been opened in Blender 5.2.

## 2026-12-24: Task 4, extension panel, result link and zip

**Built**

- `extension/blearn/ui.py`: the Blearn sidebar tab, the Load starter file, Check my work and Send to site buttons, and a site address preference.
- `extension/blearn/lessons.py`, which reads the bundled lessons, and `result_link.py`, which makes the link the site will read.
- `blender_manifest.toml`. It asks for no permissions, because the add-on makes no network requests itself.
- `npm run build:extension`, which makes `blearn-0.1.0.zip` and copies it to `web/public/downloads/`.

**Tested**

- 43 tests pass in Blender 5.3.1 in background mode. The result link matches `contract/result-link.vector.json`.
- Blender's own validator accepts the manifest. The zip was installed into a throwaway Blender folder, and all three buttons' operators ran from the installed copy. The browser call was replaced, so no page was opened.
- The panel was opened once in a Blender window with a three-legged table. It showed 3 / 4 and the hint, and the text fitted the default sidebar width.
- Not tested: Blender 5.2, which is not installed, and the site reading the link, because that page does not exist yet. The manual's extensions page blocked automated loading, so the manifest follows the validator inside Blender 5.3.1.

## 2026-12-24: Task 5, web foundation, result page and progress

**Built**

- The Next.js site in `web/`, using rulve's setup, styles, navigation and spaced repetition code with a new name, logo and accent colour.
- `lessons.ts`, `progress.ts` and `result.ts` in `web/src/lib/`, which read lessons, save passes and decode result links.
- The home page, the `/r` result page and the `/extension` install page.

**Tested**

- 37 tests pass, including one that decodes `contract/result-link.vector.json`. Lint and the production build are clean.
- `/r` was opened in Chrome from the dev server. A passing link ticked the lesson and added its review cards without changing a card that was already there. Failing, damaged, unknown and outdated links saved nothing, and a failing link after a pass left the pass in place.
- With storage blocked, `/r` says the pass was not saved and the home page still works.
- The pages fit a 360 px wide screen without sideways scrolling.
- The Preferences menu names on `/extension` were checked against the files of Blender 5.3.1, not 5.2.
- Not done yet: `/learn/2-03-extrude` returns 404 until the lesson page is built. Nothing is deployed. The link was not sent from Blender itself.

## 2026-12-24: Task 6, lesson page with the clickable 3D model

**Built**

- `/learn/<lesson>`, with the seven lesson parts, a sticky 3D viewer and a "How to make this" card for each marked part.
- `ModelView.tsx`, which loads a `.glb`, draws its quad edges and floor grid, and turns clicks on the model into the nearest marked part. It only draws when something changes.
- `hotspots.ts` and `quadEdges.ts` in `web/src/lib/`. The second one leaves out the diagonal of each quad, so the model shows the same lines as Blender.
- A model with a material named `Selected` on its underside is shown from below, so step 5 shows the four orange corners.

**Tested**

- 47 tests pass. They count the edges in the real `slab.glb` and `goal.glb`. Lint and the production build are clean.
- The page was driven in Chrome at 1280 x 800 and 360 x 740 from the dev server: dots, clicks on the model, dragging, wheel and pinch zoom, steps, hints, cards, keyboard use and the passed badge. Nothing scrolls sideways at 360 px.
- With WebGL blocked or a model file missing, the page shows a message and the text, part list and steps still work.
- One WebGL context stays open while switching steps, and it is released when leaving the page.
- Not tested: a real phone, Safari or Firefox, and speed on a weak graphics card.

## 2026-12-24: Task 6 fixes after review

**Built**

- Hotspots can have extra pick points without a dot (`also`). In 2-03 every part of the finished table now answers a click, including the back legs and the ends of the top.
- Steps can start the camera under the model (`"view": "below"`). Steps 4 and 5 use it. The viewer no longer guesses this from a material name.
- A click on the model with no part nearby keeps the open card. Steps with nothing to tap say so and link to the finished model.
- Viewer errors are logged to the console, and clicks are ignored while a model loads.

**Tested**

- 54 web tests and 16 root tests pass. New ones sample points over the whole table and the four squares of step 5.
- Checked in Chrome at 1280 x 800 and 360 x 740 by clicking the back legs, both ends of the top and all four squares.
- Not run: `solutions/common.py` now checks the extra pick points too, but Blender was not started. The extension zip was not rebuilt, so the lesson copy inside it does not have the new fields. The extension does not use them.

## 2026-12-24: Four reports on Phase 1

Four independent agents checked commit `fe3f15a`. Their reports are in `docs/reports/2026-12-24/`:

- `final-review.md`: code review, 1 critical and 4 important issues.
- `qa-report.md`: end-to-end testing from a fresh clone, 6 important and 13 minor bugs.
- `factcheck-report.md`: 71 Blender claims, of which 1 was wrong and 2 were misleading.
- `suggestions-report.md`: 18 suggestions and 5 bugs.

## 2026-12-24: Fix wave after the reports

**Built**

- The lesson says to delete the default cube first, and Load starter file warns when another mesh may hide the new object.
- The floor check now says what it measures: "Rests on 3 places, needs 4". It ignores loose vertices, every check has a hint, and a table with the wrong name gets only the rename hint.
- Results in the panel belong to one lesson and one file. Opening a file clears them.
- Hotspots list the models they are true for, so all 8 steps have parts to tap. The solution script checks them on every model.
- On a phone only the viewer stays pinned, and the part card scrolls with the page. The hidden background animation is gone.
- `npm run sync:check` notices an old extension zip, and the build warns while the site address is localhost.
- Smaller fixes: a "Page not found" page, a "Try again" button when a model fails to download, Esc closes the part card, and a pass is saved even when its review cards can't be.
- What was not fixed is listed in `CHECKLIST.md`, along with all the suggestions.

**Tested**

- 25 root tests, 54 extension tests and 71 web tests pass. Lint, the production build and the solution script are clean.
- The production build was driven in Chrome at 1280 x 800, 360 x 740 and 360 x 640: every dot in every step, both back legs, scrolling with a card open, `/r` with failing and passing links, a slow and a failed model download, and repeated loss of the WebGL context. An idle page drew 0 frames in 5 seconds.
- Not tested: Blender 5.2, a person using the panel in a Blender window, a real phone, Safari and Firefox. Nothing is deployed.

## 2026-12-24: The 2-03 exercise is now a bench

**Built**

- "Your turn" asks for a bench: the same starter slab, four legs, and a backrest pulled up from three top faces. The steps still build the table and end at naming it.
- A fifth rule, `top_coverage`, which a flat table fails. The table from the steps, renamed Bench, passes the other four checks and fails this one.
- `bench.glb` and a "See the bench in 3D" button in Your turn, which uses the viewer already on the page.
- The solution script proves that the bench passes, a three-legged bench fails only the legs check, and the renamed table fails only the backrest check.
- After review: the backrest limit is 20% with a small slack. Pulling up both long edges covers exactly 25%, and at a 25% limit it passed or failed depending on the rotation.
- The solution script replaces an old `starter.blend` that the running Blender can't read (X-4). It compares names, shapes and materials, not the order Blender stores them in.

**Tested**

- 73 extension tests pass in Blender 5.3.1 and in 5.2.6 LTS, both in background mode. 27 root tests and 75 web tests pass. Lint and the production build are clean.
- X-4: in a scratch copy, 5.2.6 and 5.3.1 each kept a starter file saved by the other. Both replaced an unreadable one. A moved point, another roughness and another material or object name each caused a rebuild.
- The production build was driven in Chrome at 1280 x 800 and 360 x 740: showing the bench, leaving it by its own button, a step, a part and "Model from the steps", and `/r` with a failing and a passing link.
- Not tested: a person building the bench in a Blender window, a real phone, Safari and Firefox.

## 2026-12-24: Step walkthrough and action-first part cards

**Built**

- Back and Next under the model, with "Step 5 of 8" between them. Tapping that text scrolls to the step.
- The lesson remembers the step in this browser. Coming back shows it in the viewer without scrolling the page.
- Part cards start with numbered actions (`do` in the lesson file), then the reason. The sync script checks the list.
- Top, Front, Below and Reset buttons beside the model. Choosing another step goes back to that step's own view.
- A line above step 1 says what is needed on the PC, and the extension page says to open it there.
- X-1: on a phone, every way of reaching a step leaves its top visible under the viewer.
- X-2: every way of closing a part card goes back to where the learner was reading. The page no longer relies on the browser to hold its place, because Safari may not.
- On a wide screen the part card now opens right under the model, above the list of parts, so the model stays in view at 1280 x 800.
- After review: opening a part from the list that is on another model is only a look. The step is kept, and closing the card goes back to it. The button in the viewer now says "See finished model", or "See the steps' finished model" on the bench.
- After review: Next from the opening view also shows the line about what is needed on the PC. The leg corner card points at the extrude step.

**Tested**

- 29 root tests, 73 extension tests and 85 web tests pass. Lint and the production build are clean.
- The production build was driven in Chrome at 1280 x 800, 360 x 740 and 360 x 640: every step by Next, Back and tapping, Go to step from every part, five ways of closing a card, reloading on step 5, bad saved steps, the view buttons by keyboard, and the bench view.
- Not tested: a real phone, Safari and Firefox.

## 2026-12-24: Fixes from the whole-change review

**Built**

- The button in the viewer only appears where it changes the model: steps 1 to 5 and the bench. On steps 6 to 8 it showed the same table and lost the learner's place.
- On the bench it says "See the steps' finished model", because that is what it opens. Its tap area is now 44 px high; it was 42.
- The hint for uneven or missing legs says the backrest may have to be made again after undoing.
- `CHECKLIST.md`: S-3 is under Done, the Blender 5.2 note is up to date, and the list to check by hand covers the bench.

**Tested**

- 29 root tests, 73 extension tests (Blender 5.3.1, background mode) and 85 web tests pass. Lint and the production build are clean. The zip was rebuilt with 5.3.1.
- The production build was driven in Chrome at 1280 x 800, 360 x 740 and 360 x 640: where the button appears, its tap area and label, and on step 7 that Next goes to step 8 and a reload comes back to step 7.
- Not tested: the rebuilt zip in Blender 5.2, a person using the panel in a Blender window, a real phone, Safari and Firefox.

## 2026-12-24: Blender look, task 1, the build data

**Built**

- The solution script writes `build.json` next to the `.glb` files: the bench's quad faces, seven named groups of faces, and the shapes `slab`, `table` and `bench` on the same vertices. A part a shape does not have yet is folded onto the faces it grows from.
- The script fails when a shape does not draw exactly the faces Blender builds, when a face is not in exactly one group, when two exports differ, or when the file is over 60,000 bytes.
- `npm run sync` checks `build.json` with the new `validateBuild` and copies it to the site.
- `web/src/lib/build.ts` reads and blends the shapes. No page uses it yet, so nothing on the site has changed.
- The starter is saved with nothing selected, and the script checks this. It was already so, and `starter.blend` did not change.

**Tested**

- 34 root tests, 73 extension tests (Blender 5.3.1 and 5.2.6 LTS, background mode) and 114 web tests pass. Lint and the production build are clean.
- `npm run solutions` passes on both Blender versions and writes the same `build.json` bytes on each. The `.glb` files saved by 5.3.1 are the same as before.
- The lesson page was opened in Chrome at 1280 x 800 and 360 x 740: it loads as before with no console errors.
- Not tested: a real phone, Safari and Firefox.

## 2026-12-24: Blender look, task 2, the viewer

**Built**

- The lesson's 3D viewer draws `build.json` the way Blender draws a mesh: flat grey faces, dark edges, a grid floor with a red X line and a green Y line. Edit Mode steps show black points and orange selected faces. Object Mode steps show the orange outline.
- Every step names its mode (`mode`) and what is selected (`select`), and a part names its faces (`faces`), which turn orange while its card is open. A label in the viewer says Object Mode or Edit Mode.
- A ghost of the finished shape in dashes on the steps that don't have it yet.
- Tools on the left edge: Wire, Ghost and the four views, which fold into one View button under 1024 px. Play is there but does nothing yet. Choosing a view now glides, and jumps with reduced motion.
- A hint line under the picture instead of the two paragraphs. It also says when the model is loading.
- The `.glb` files are gone from the lesson, the site and the solution script. `npm run sync` now fails when a lesson has no `build.json`, or names a shape or a group of faces it does not have.
- A model file that is damaged says it could not be shown. One that can't be downloaded has Try again, as before.

**Tested**

- 36 root tests, 111 web tests and 73 extension tests (Blender 5.3.1 and 5.2.6 LTS, background mode) pass. Lint and the production build are clean. `npm run solutions` writes the same `build.json` on both versions. The zip was rebuilt with 5.3.1.
- The production build was driven in Chrome at 1280 x 800, 360 x 740 and 360 x 640: every step, the bench, open parts, each tool, a blocked, damaged and slow download, lost WebGL contexts, no WebGL, reduced motion, and the View button from the keyboard. The tools were also checked in seven other window sizes.
- Not tested: a real phone, Safari and Firefox.

## 2026-12-24: Blender look, task 3, watch a part being made

**Built**

- Tapping the leg, the foot, the place where the leg leaves the slab, or the corner square plays how it is made: the slab goes to Edit Mode, the view turns under it, the four squares turn orange one after another, and the legs grow. The Play tool opens the part of the current step.
- The keys of each action show in the picture, its line in the card is blue, and lines that were shown have a tick.
- A bar under the picture plays, pauses and can be dragged both ways. Left and Right move one action, Home and End go to the ends.
- At the end the main action repeats three times at half speed, with arrows and the ghost for the extrude. Then the viewer goes back to the learner's own step and the card says to do it in Blender, with Watch again.
- With reduced motion nothing starts by itself, the camera jumps and there are no repeats.
- Fixed after review: choosing the part that is already open plays it from the start. Before, a finished one jumped to the finished model and did not play.
- In the lesson file `make` replaces `do`. The sentences are the same. The sync script checks it.
- Fixed in the viewer: the picture no longer snaps when a view is chosen while the model still turns, and a tap no longer stops a camera movement part way. Drawing changes buffers in place while the same faces show.

**Tested**

- 36 root tests and 139 web tests pass. Lint and the production build are clean. The zip was rebuilt with 5.3.1. No Python changed, so the extension tests were not run again.
- The production build was driven in Chrome at 1280 x 800, 360 x 740, 360 x 640 and 320 x 568: playing to the end, dragging, keys, another part or Next or Esc in the middle, the learner's own angle, a slow and a blocked download, a lost WebGL context, and reduced motion.
- Not tested: a real phone, Safari and Firefox.

## 2026-12-24: Blender look, task 4, every page in Blender's greys

**Built**

- Home, the lesson, the extension page, the result page and the not-found page moved from navy to Blender's greys. Blur, gradients, glows and large round corners are gone.
- Blue is the control you are on, a link or a main button. Orange is only for selected things: the open part's number and its row in the list. The current step has a blue left edge.
- The logo, the app icon and the confetti have no orange or blue any more, because those two colours have a meaning.
- The fonts are Inter and, for headings, Barlow Semi Condensed.
- The keyboard focus ring is light blue with a dark band inside it, so it shows on every grey, on blue buttons and on the model.
- The room kept free for the viewer's tools grows with the browser's text size, as the tools do.

**Tested**

- 36 root tests and 139 web tests pass. Lint, the production build and `npm run sync:check` are clean. No lesson or Python file changed, so the extension tests were not run.
- Contrast was calculated from the colours in the CSS: text is at least 4.5 to 1, except two kinds that are faded on purpose: disabled buttons (40% opacity) and the key caps of the action before (35%).
- The production build was opened in Chrome at 1280 x 800 and 360 x 740: every page, a passed and a failed result, a part being played, and Tab through the controls of each page with no part open. The bar under the picture and the buttons of a part's card were not tabbed to. The viewer's tools were also checked with a browser text size of 20 and 24 px.
- Not tested: a real phone, Safari and Firefox.

## 2026-12-24: Blender look, task 5, the lesson laid out like Blender

**Built**

- From 1024 px wide the lesson fills the window: the model, a timeline of the steps and the hint line on the left, and a side panel with the tabs Steps, Parts and Check on the right. The page itself does not scroll any more.
- The timeline has a diamond for each step, a blue line at the current one, and a flag for the finished model.
- Under 1024 px the model is on top and the same tabs are in a sheet with three heights. It can be dragged, tapped, or moved with the arrow keys. On a phone on its side the panel is beside the model instead, because a sheet would leave no room for text.
- The parts are a tree like Blender's Outliner. Choosing a row turns the part orange without playing. Its play button plays it.
- The current step has a blue heading and the other steps are dimmed. When the lesson opens again it starts at that step.
- Changing the window's size keeps the step, the open part, the tab and an animation that is playing.
- Back and Next keep the keyboard focus at the first and last step.
- The focus ring of the bar under the picture is blue like the others.
- Fixed in the viewer: when the picture was low, the second column of tools stood too far to the right.
- Fixed after review: the sheet's handle can be pressed over 44 px instead of 38, the picture and the panel stay clear of a notch and the home indicator, and choosing the row of the part that is open no longer stops its animation.

**Tested**

- 36 root tests and 153 web tests pass. Lint, the production build and `npm run sync:check` are clean. No lesson or Python file changed, so the extension tests were not run.
- The production build was driven in Chrome at 1440 x 900, 1280 x 800, 1024 x 768, 768 x 1024, 360 x 740, 360 x 640 and 740 x 360: each tab, each sheet height, dragging and flicking the sheet and dragging the bar with simulated touches, the timeline, Back and Next, and a resize across 1024 px while a part plays.
- One pass on the PC layout with only the keyboard. Tab was also pressed through the whole page with a part open, before and after its animation, at 1280 x 800 and 360 x 740: every stop has a focus ring, also the bar, its play button and the card's buttons.
- The checks of the animation from task 3 were run again on the new layout and pass.
- Not tested: a real phone, Safari and Firefox.

## 2026-12-24: Blender look, task 6, the card at the part, the round menu and compare

**Built**

- From 1024 px wide, the card of the open part floats inside the picture with a line to the part. While the animation plays, the card is small and keeps off the faces and legs that are being made. At the start and the end it shows everything. The tab beside it no longer changes. On phones the card is where it was.
- In that whole card the reason is folded under "Why it works", so the card hides less of the model.
- Press and hold, right-click, Shift + F10 or the Menu key on a dot opens a round menu: Watch it made, Go to its step, Look from below or above, Close.
- A Compare tool shows the step before on the left of a line and this step on the right. On a step that looks the same as the one before, pressing it says so in the hint line.
- Tapping the dot of an open part plays it again instead of closing it. When a button in the card goes away while it has the keyboard focus, the focus goes to the card's Close button.
- The mesh drawing moved from `stage.ts` to `model.ts`, because Compare needs two of them.

**Tested**

- 36 root tests and 182 web tests pass. Lint and `npm run sync:check` are clean. No lesson or Python file changed, so the extension tests were not run.
- The production build was driven in Chrome at 1440 x 900, 1280 x 800, 1024 x 768, 768 x 1024, 360 x 740, 360 x 640 and 740 x 360. For every part with an animation, screenshots with and without the small card were compared at nine places in the select and extrude actions, at the three largest sizes and at 1024 x 500: it covered none of the model. The menu was opened by a held mouse, a simulated finger, right-click and keys, at dots in the middle and near the edges. The line was dragged to both ends.
- For the build, this working copy needed a temporary setting that is not committed, because its `node_modules` is a link.
- The checks of tasks 3 and 5 were run again. Those about the card were changed to its new place.
- Not tested: a real phone, Safari, Firefox and a screen reader.

## 2026-12-24: Lesson 2-04, Inset: a panelled door

**Built**

- Lesson 2-04, Inset: a panelled door, with its solution script, starter and shapes.
- The check rules `sunken_panels`, `panel_depth` and `no_crossed_faces`.

**Tested**

- Proved in Blender 5.2.6 LTS and 5.3.1.
- Not yet tried by hand in a Blender window.

## 2026-12-24: Lesson 2-05, Loop cut: a bookshelf

**Built**

- Lesson 2-05, Loop cut: a bookshelf, with a castle wall as the exercise, and its solution script.
- The check rules `top_parts` and `top_parts_even`.

**Tested**

- Tested in Blender 5.2.6 LTS and 5.3.1.
- The keys and mouse steps were checked in Blender's keymap, source and manual, not by hand.

## 2026-12-24: Selected edges and vertices, and the select mode

**Built**

- A step or an action can name its select mode (`selectMode`: vertex, edge or face), and `build.json` can hold groups of edges and vertices (`edgeGroups`, `vertexGroups`). Before, a lesson could only select faces.
- The viewer draws each mode as Blender does. Vertex mode has dots, and an edge fades from its selected end. Edge mode has thick orange edges and no dots. A face turns orange when all its edges or corners are selected.
- When only the mode changes, the selection keeps what the new mode can hold. What is dropped does not come back.
- `together` selects new parts all at once, as Alt + Click does with an edge loop.
- `export_build` in `solutions/common.py` writes the new groups, and `assert_group_selected` proves each one against a selection made in Blender.
- `npm run sync` refuses a selection that its mode can't hold, and a lesson that names the mode in some Edit Mode steps but not in others.
- Fixed after review: face mode also coloured a face that nobody clicked when all its neighbours were selected. Two of the proofs refused correct bevels.

**Tested**

- 44 root tests and 187 web tests pass. 83 extension tests and `npm run solutions` pass in Blender 5.3.1 and 5.2.6 LTS, both in background mode. Lint and `npm run sync:check` are clean.
- What a mode switch keeps was read from both Blender versions. Blender's own drawing of the three modes was looked at in 5.2.6.
- 122 pictures of lesson 2-03, from before and after, are the same in every pixel.
- The new selections were seen in Chrome at 1280 x 800 and 360 x 740 with a throwaway lesson. No real lesson uses them yet.
- The production build was made in a copy of the site, because `node_modules` is a link in this working copy.
- Not tested: a real phone, Safari and Firefox.

## 2026-12-24: The lesson list page

**Built**

- `/learn` lists the eight levels of the course with their lessons. Each row says whether the lesson is passed, and the next one is blue with "Do next". Nothing is locked. Levels without lessons say so.
- Lessons in the navigation and the shortcut of the installed app go to this page. Both went to lesson 2-03 before.
- Continue on the home page opens the first lesson that is not passed, and the count of passed lessons links to the list.

**Tested**

- 36 root tests and 163 web tests pass. Lint and `npm run sync:check` are clean. The production build passes with a temporary setting that is not committed, because `node_modules` is a link in this working copy.
- The list, the home page and the lesson were opened in Chrome at 1280 x 800 and 360 x 740, with nothing passed and with 2-03 passed. The list was also tried with thirty made-up lessons and with the keyboard.
- Not tested: a screen reader, a real phone, Safari and Firefox. The home page was not seen with more than one lesson.

## 2026-12-25: Select modes joined with the card, the round menu and compare

**Built**

- The drawing of selected edges and vertices moved into `model.ts`, so each half of Compare shows its own step's selection.
- Compare also works between two steps that differ only in select mode.
- Fixed: the lesson page crashed. When a part's action selected a group of edges or vertices while the small card was open, the whole page was replaced by "This page couldn't load". The message of commit `f65fac7` only says that the card was not placed. No published lesson has such an action. The card now also keeps off selected edges and vertices.
- The architecture notes describe the models and rules of lessons 2-04 and 2-05.

**Tested**

- 44 root tests and 229 web tests pass. Lint and `npm run sync:check` are clean. The production build passes with the same temporary setting. No Python changed, so the extension tests were not run.
- 122 pictures of lesson 2-03, from before and after, are the same in every pixel.
- The browser checks of task 6 were run again and pass. A throwaway lesson with all three select modes was tried in Chrome at 1280 x 800 and 360 x 740: each step, Compare, and each part's animation. The crash was seen there on a build without the fix.
- Lessons 2-04 and 2-05 were walked through at both sizes, with Compare and every animation, without errors.
- Not tested: a real phone, Safari, Firefox and a screen reader.

## 2026-12-25: A minimal lesson screen

**Built**

- A lesson is now one screen at a time: start, one per step, common mistakes, your turn and review. Each has the model, what to do now, Back and Next. A list of all screens opens from the name of the screen.
- Arriving on a step plays what it changes. Tapping a number plays how that part is made at once. The text area then shows one action at a time with its keys, and nothing lies over the model.
- Numbers that would overlap on a phone move apart. A line under the picture says they can be tapped, until the learner does so.
- With reduced motion a part also starts at once, and goes from action to action in steps.

**Removed**

- The tool column (Wire, Ghost, Compare and the views), the round menu, the step timeline, the three tabs and the side panel, the list of parts, the phone's sheet, the card over the picture, the hint line, and the keys on the picture. The owner found the controls too complicated, so they are gone instead of moved.

**Tested**

- Every number of the five lessons was tapped in Chrome at five window sizes from 360x640 to 1280x800, and every screen was opened. Reduced motion was tried at 360x740 and 1280x800. The whole flow was also done with only the keyboard.
- 33 pictures of the model in lesson 2-03, one per step and part action, are the same as before to the last byte.
- Not tested: a real phone, Safari, Firefox and a screen reader.
## 2026-12-25: The free resources page

**Built**

- `/resources` lists 16 free things in four groups: Blender and its manual, models and textures, help, and other tools. Each says what it is good for and what "free" means there. The licences CC0, CC BY and CC BY-SA are explained at the end.
- Resources is the fourth item in the navigation, and the home page has a line that goes there.
- Blender Stack Exchange is not listed, because its terms could not be read by the agent.

**Tested**

- 296 web tests pass. Lint and the type check are clean.
- The page and the home page were looked at in Chrome at 360 x 740, 768 x 1024 and 1280 x 800. The four navigation items fit at 360 px.
- The terms of 7 entries were read on their own sites. The 9 on blender.org and kenney.nl refuse automated reading, so theirs were read in search results of those sites.
- Not tested: opening those 9 links, a production build, a real phone, Safari, Firefox and a screen reader.

## 2026-12-25: Five more lessons, colours and outlines in the viewer, and the lesson screen bugs

Ten agents worked in parallel, each on its own branch. All of it is merged on `blender-look` and not pushed. `docs/STATUS.md` has the full list of what is left.

**Built**

- Lessons 1-02 (move, rotate and scale), 1-03 (add objects), 2-10 (clean topology) and 3-01 (shader nodes) were each reviewed against Blender 5.2.6 in background mode and fixed. Steps with several actions were split. Keys, menu names and counts are now proven by each solution script.
- Lesson 2-07 (mirror) is in. The viewer draws what a modifier makes as a copy, without edit lines.
- In Object Mode the viewer draws the outline round the selected objects, lighter round the active one. Lessons 1-02 and 1-03 use it, and their scripts prove each step's selection against Blender.
- The viewer shows a stage's material: a colour, a Noise or Wave Texture, a Color Ramp with two stops, and metal against dull. The shader nodes lesson is no longer grey.
- Lesson screen: five of the seven known bugs are fixed. The number marks on a phone are smaller, and the action text fits more often with large text; both are only partly fixed.
- Checkers: each review found wrong results that passed. Among them a ring scaled by a negative number (2-02), a sphere named Bowl (2-10), a wire from Alpha (3-01), a linked copy and leftover objects (1-03), and a crate that touches with one corner (1-02). They fail now.

**Tested**

- On the merged branch: 54 root tests, 469 web tests and 371 extension tests on Blender 5.2.6 pass. Every solution script passes. Lint, the type check and `npm run sync:check` are clean.
- Each agent opened every screen of its lesson and tapped every number in headless Chrome at 360x640 and 1280x800. After the merges nobody looked at the lessons in a browser again.
- The production build of the site passes, with all eleven lessons.
- Not tested: Blender 5.3 after the merges, a real Blender window, a real phone, Safari, Firefox and a screen reader. The whole-project review was not run.

## 2026-12-25: Nine more lessons, both level projects, and the fixes from the review

Built:

- Eleven agents worked in separate git worktrees and were merged into `blender-look` one by one. Six ran on Claude Fable 5.2 and five on Claude Opus 5.6. A usage limit stopped them twice; each went on from where it stopped.
- Lessons 1-01 (look around), 1-04 (collections), 1-05 (saving), 2-08 (array), 2-09 (subdivision), 3-02 (material slots) and 3-03 (UV unwrap), and the projects of level 1 (1-06, a stack of crates and barrels) and level 2 (2-11, a fire brazier). Levels 1 and 2 are complete.
- The viewer learned a front, right and top view, a close-up, the learner's mesh as lines over a smooth surface, smooth shading, red seams and a model that folds open into its UV map.
- A read-only review of the whole project found eight groups of problems. All are fixed except the slow pattern shader of lesson 3-01, which needs a real device to judge.
- Seven small bugs of the lesson screen from the status file: six fixed, and the one about reduced motion could not be reproduced.
- `npm run solutions` now runs every solution script it finds.

What went wrong in the merges:

- Most lessons add their rules at the end of `extension/blearn/rules.py`. Keeping both sides of a conflict line by line mixed up two functions and left `checker.py` with a syntax error. A script that compares every function with the branch it came from found it, and the file was rebuilt from whole blocks. Later merges appended each branch's block whole.
- The review fixes reworded two checker messages, and three tests and one solution script from other branches still expected the old words.
- Lessons 2-09 and 3-03 both changed the viewer's model code. Both features are kept, and the tests of both pass.
- The new test of every step found that step 16 of lesson 2-08 played an animation with nothing to see. It now keeps the picture of step 15.

Tested:

- On the merged branch: 61 root tests, 699 web tests and 655 extension tests on Blender 5.2.6 pass. Every solution script passes. Lint, the type check and `npm run sync:check` are clean. The production build passes with all twenty lessons.
- Each agent opened every screen of its lesson and tapped every number in headless Chrome at 360x640 and 1280x800, on its own branch.
- Not tested: the lessons in a browser after the merges, so nobody has seen the merged viewer features together on a page. Blender 5.3, a real Blender window, a real phone, Safari, Firefox and a screen reader. The check "Every change is saved" of lesson 1-05 can only be confirmed in a real Blender window.

## 2026-12-25: A walk through the merged site, and its fixes

Built:

- An agent on Claude Opus 5.6 walked all twenty lessons of the merged site in headless Chrome, read-only. No console errors, overflow or stuck animations. It found eleven places where the picture was wrong or misleading.
- A second agent on Claude Opus 5.6 fixed all eleven: creases on the smooth shape of 2-09, Back cutting to a third view in 1-01, no outline on the open side of a mesh, the small model of 2-08, vertex dots after face select in 2-03 to 2-05, flat views drawn in perspective in 1-01, the grey block of 2-01, three missing close-ups, and the wood pattern of 3-01 sampled in the wrong place.
- The owner decided that the site is for PC only. Phone sizes are no longer tested or listed.

Tested:

- On the merged branch: 62 root tests, 710 web tests and 656 extension tests on Blender 5.2.6 pass. Every solution script passes. Lint and the type check are clean, and the production build passes.
- The fixes were looked at in headless Chrome at 1280x800 on the agent's branch. Not looked at again after the merge, which changed only the status file.
- Not tested: a real Blender window, a PC with a graphics card, Safari, Firefox and a screen reader.

## 2026-12-25: Level 3 finished: lessons 3-04 to 3-07

**Built**

- The viewer lays a picture on a model by its UV map, a step can offer a picture to download, and there is a mode for Texture Paint.
- Lesson 3-04, image textures. Lesson 3-05, texture painting. Lesson 3-06, baking. Lesson 3-07, the level 3 project.
- Rules `image_on_color`, `uv_whole_picture`, `painted_colors`, `baked_colors`, `image_own` and `image_kept`.
- `solutions/facts.py`, `solutions/pictures.py` and `solutions/painting.py`, shared by the new solution scripts.

**Tested**

- The four solution scripts run in Blender 5.2.6 without a window. They do the steps, prove right and wrong exercises, and prove each key and menu they can read.
- They found mistakes before a learner could: a tool is called Brush and not Paint, Blender refuses a bake with nothing ticked, and Alt + Click does not go round the floor of the bowl.
- 65 root tests, 805 web tests and 710 extension tests pass. Each lesson was looked at in Chromium.
- Not tested: a real brush stroke and everything else that needs a window. The list is in `docs/STATUS.md`.
- Two older solution scripts do not pass on the machine used here, which has Blender as a Python module: 2-09 needs a language file that is missing there, and in 3-03 Smart UV Project gives another map than expected. They passed on the PC before.

## 2026-12-25: Checker mistakes from the status list

**Fixed: a right result that failed**

- Clean topology and material slots: a model that was turned in Object Mode and then given Apply > Rotation passes now. `corners_in_place` finds how the mesh was turned.

**Fixed: wrong results that passed**

- Select loops: a ring moved to one side, and a ring whose faces were deleted.
- Shader nodes and material slots: a material that can't be seen (Alpha 0) or that glows, and a texture so large that it is one flat color.
- Clean topology and the brazier: a smaller copy hidden inside the model.
- Move, rotate, scale and material slots: a hidden object.
- Level 1 project: a modifier on one of the objects, such as an Array.
- Collections: an object with Disable in Viewports.

**Tested**

- Each fix has tests with right and wrong models. The solution scripts of the lessons that use these rules pass.

## 2026-12-25: Level 4: light, camera and render

**Built**

- The viewer can show a picture that Blender rendered in place of the 3D model, with a switch between the two.
- Lesson 4-01, three-point lighting. Lesson 4-02, the camera. Lesson 4-03, EEVEE and Cycles. Lesson 4-04, the level 4 project, a portfolio render.
- 20 rules for lights, cameras and render settings, at the end of `rules.py`.
- `solutions/studio.py`, shared by the four solution scripts.
- Load starter file makes the camera of a starter the active one.

**Tested**

- The four solution scripts run in Blender 5.2.6 without a window. They do the steps, render a picture for each, prove right and wrong exercises, and prove the keys, menus and labels they can read.
- What the rules say about the strength of a lamp was measured with Cycles.
- A new camera does not render before it is made active, and Ctrl + Alt + Numpad 0 is refused until then. The camera lesson says so.
- Lesson 3-06 had a wrong name: the field is Render Engine, not Engine. Its script checked the name of the setting and not the label. Both are fixed.
- 66 root tests, 872 web tests and 751 extension tests on Blender 5.2.6 pass, lint and the type check are clean, and the production build passes with all 28 lessons.
- Each lesson was looked at in Chromium. Not tested: a real Blender window and a graphics card. The list is in `docs/STATUS.md`.

## 2026-12-25: Level 5: sculpting and a character

**Built**

- Lesson 5-01, sculpt brushes: a head from a ball of clay. The exercise is a goblin.
- Lesson 5-02, Remesh: a duck from six parts. The exercise is a cactus, from an empty file.
- Lesson 5-03, blockout: a person of 1.8 m from boxes. The exercise is a dwarf.
- Lesson 5-04, retopology: 56 faces over a sculpted arm with Shrinkwrap. The exercise is the leg.
- Lesson 5-05, a hand from one cube with typed numbers. The exercise is a glove with three fingers.
- Lesson 5-06, a face that can move: a head of 192 faces with rings round the eyes and the mouth. The exercise is an ogre.
- Lesson 5-07, project: a low-poly fire fighter of 696 triangles out of one cube. Level 5 is complete.
- The viewer can keep lines on a light mesh while the sculpt under it has none (`clayGroups`).
- Twelve rules: `triangles_at_most` (5-07), `rings_round` (5-06), `hugs`, `faces_off`, `rings_between`, `only_quads`, `faces_between` (all for 5-04), `parts_at` (legs, arms and head at a height), `even_faces` (what Remesh leaves), `relief` (a bump or a dent somewhere on the model), `symmetric` and `proportion`.
- `solutions/sculpting.py`, brush strokes for a script.
- The viewer has Sculpt Mode, and shows a dense mesh without its lines (`clay` in `build.json`).
- The viewer does far less work for each frame.
- The self-check of `PLAN.md`: the learner pastes a picture of their own work, sees it beside the model of the lesson and answers 4 or 5 yes/no questions. A No gives advice. Six lessons have it.

**Tested**

- The solution script proves nine checks on right and wrong heads, and the keys of the brushes.
- The first try took 4.6 seconds to show the ball. The dashes to the goal compared each edge with each line. Now it takes 0.05 seconds.
- Not tested: a real brush. Blender can't draw a stroke without a window. The list is in `docs/STATUS.md`.

## 2026-12-25: Level 6 begun: rigging

- Lesson 6-01, armatures: a skeleton of 19 bones inside the fire fighter. The exercise is a bone for the flame.
- The viewer can show bones over the body, Pose Mode and Weight Paint.
- The checker has a second file of rules, `rig_rules.py`: `armature_exists`, `bones_exist`, `bone_parents`, `bones_mirrored`, `bones_inside`, `bone_ends`.
- Lesson 6-02, parenting: the body is bound with automatic weights, the sword and the shield hang on one bone each. The exercise is a fighting stance.
- Three rules: `follows_rig`, `hangs_on_bone`, `bones_posed`. The viewer has dashes only for bones that are still to be made.
- Lesson 6-03, weight painting: the boots and the face become stiff. Three rules: `region_follows`, `bones_per_point`, `weights_add_up`.
- Lesson 6-04, constraints: a head that looks at a small bone, knees that can't break, and a back that bends with one bone. Four rules: `free_controls`, `bone_looks_at`, `bone_copies`, `bone_limited`.
- Lesson 6-05, Inverse Kinematics: handles for the feet and poles for the knees. Two rules: `bone_has_ik`, `bone_moved`.
- Lesson 6-06, Rigify: a plan of bones, one button and a rig with over 200 bones. The viewer shows its controls as lines. One rule: `joints_at`.
- Lesson 6-07, the project of level 6: the learner rigs the fighter from lesson 5-07. Two rules that fit a body of any size: `below_follows`, `only_modifiers`. Level 6 is complete.
- Viewer: dashes for bones only where the body stands in the same pose as in the goal. In Weight Paint, sword and shield keep their own color.
- Lesson 6-03: the mirror button is now named as Blender draws it, the X beside the butterfly.

## 2026-12-25: Level 7 begun: animation

- The viewer can play an animation in a loop, with a Timeline under the model: play and pause, a playhead to drag, and a diamond for each keyframe. It can also draw the curves of the Graph Editor.
- The numbers on a model move with the part they are about.
- The checker has a third file of rules, `animation_rules.py`: `frame_range`, `keys_at`, `loops`, `channel_moves`, `travels`.
- Lesson 7-01, keyframes: a crystal floats up and down. The exercise is a platform that travels to the other side and back.
- Lesson 7-02, timing: a chest that bursts open, waits and slams shut. The exercise is a trap with spikes.
- Lesson 7-03, the Graph Editor: a coin that spins evenly and hops. The page now draws the curve with its handles. Two new checks: does it spin evenly, and does it start and stop softly. The exercise is a saw trap. Blender folds the list of curves, so the steps say how to open it.
- Lesson 7-04, squash and stretch: a slime crouches, jumps and lands flat. Two new checks: does it keep its size when it gets flat, and is the jump fast at the floor. The exercise is a pumpkin that hops.
- Lesson 7-05, idle: the rigged fighter breathes in a loop of two seconds. The page hides the bones in the goal and in the exercise when they play a clip, so you see it as in a game. Three new checks: the clip has its name and Fake User, the feet hold still, and at least one part has its own time.
- Lesson 7-06, walk: four poses for one step, and Blender flips them for the other one. Three new checks: how far apart the feet are, how high a foot or the hips go, and if the second step is the first one flipped.
- Lesson 7-07, attack: a blow with the sword. Two new checks: how far a bone turns between two frames, and if two clips meet in the same pose. The button Load starter file now brings all clips of a file and keeps them. Before, Blender lost the clips that nothing played. A missing clip gives one piece of advice now, not ten.
- Lesson 7-08, the level 7 project: four clips that fit together, and a clean file. Level 7 is complete. New check: the file holds these clips and no others. The checks for loops and for the last pose work with a clip of any length
- Lesson 8-01, FBX export: the first lesson of level 8. The extension opens the FBX file that you exported and looks inside: what is in it, how big it is, its scale, bones and clips. The page has a list to tick for what you see in Unity, and it remembers your ticks. Unity was not run here
- Lesson 8-02, Scale and axes: why Unity shows a scale of 100 and a rotation of -90, and the two export settings that repair it. The solution script reads its own FBX file and proves that the front of the model looks along Unity's forward axis
- Lesson 8-03, Animation clips: which export settings a fighter with bones needs, and which not. The extension reads the FBX file: only the bones that move the body, all four clips, and each as long as it is in Blender
- Lesson 8-04, the last project: an Animator Controller with four states, and FighterMove.cs to download. The script was compiled and run with small stand-ins for Unity's classes (solutions/unity/FighterMoveTest.cs), not in Unity. Its speed of 1.2 meters in one second was measured from the feet in the walk clip

## 2026-12-26: Open wishes for the viewer

- Lesson 2-10 now shows the faces that look inwards in red, as Blender does with Face Orientation. Shift + N takes the red away in the picture too.
- The names of Unity's windows and buttons in level 8 were compared with Unity's manual for 2022.3, and they fit.
- Things that turn between two steps now really turn. Before, each point went straight to its new place, so a lamp or a chest shrank on the way. The sword in lessons 7-07 and 7-08 follows the real swing.
- An object with more than one color can now have the orange line that shows it is selected. The crate in 3-02, the brazier in 8-01 and the chest in 8-02 use it.
- In Edit Mode, the lines and points show only on the object that is edited, as in Blender. Lessons 3-02 and 8-01 use it.
- The brazier project (2-11) shows the floor of the bowl from above when you cut it.
- When two names are swapped, the check no longer says that one of the two objects "does not belong here".
- The page about the extension now says exactly where the arrow for Install from Disk is.
- Lesson 1-01 zooms in the picture too, where the step zooms.
- Lessons 2-08 and 2-10 load two models, but their pictures showed only one. Now they show both.
- Lesson 3-03 now shows the test picture with the colored squares on the crate. Before, the page said that it could not.
- Lessons 3-02 and 3-06 show the models in grey until the step that turns on Material Preview or Shading, as Blender does.
- The project of level 3 (3-07) keeps both models in the picture. Before, the one you did not work on was only a dotted ghost. "Select everything" now shows everything selected.
- Red seams show only on the object that is edited, as in Blender.
- In level 5 the orange outline goes round the object that is selected in Blender, and only that one: the body and not the ladder (5-03), the light mesh and not both sculpts (5-04), the new eyeball and not the whole head (5-06).
- Step 3 of the fire fighter (5-07) shows the half that the Mirror modifier makes.
- Lesson 4-01 said that the brazier stays dark in step 8. The picture shows it half lit, so the text now says what is really dark: the paper behind it.
- After "Load starter file" Blender has everything selected. The first picture of a lesson now shows that in levels 3, 6 and 7 too.
- Where a step says "Press A", all bones are blue (6-02, 7-05 to 7-08). After Symmetrize the new right side is selected (6-07), as in 6-01.
- Every step of all 54 lessons was compared with its picture in a browser.
- A tapped part gets lighter in its own color. A red crate looked pink before.
- The exercise of 3-01 asks for two browns, but any two colors passed. Now the Color Ramp must have two browns. A bright orange no longer counts as wood, in 3-01 and in 3-02.
- The scripts of the fighter and the heads now give the same file each time they run. Before, points and faces had another order each time. Because of that, some poses in level 6 moved by up to 2 cm.

## 2026-12-26: Lesson 3-07, normal maps

- Level 3 had 7 lessons, and the plan says 8. The new one is 3-07, normal maps. The project of level 3 is 3-08 now.
- A door with 1,189 faces and a plain box with 6 faces. You bake the rivets and plates of the first into a picture for the second. The exercise is a carved stone.
- The page can draw a normal map now, so you see the details on the plain box.
- Two new checks: is the normal map wired in the right way, and does the picture really hold the details of the stone. Eight wrong ways to bake were tried in Blender, and each one fails.
- Found on the way: if you choose Non-Color after the bake, Blender throws the picture away. The lesson says so.
- Lesson 3-06 showed Object Mode in UV Editing. Blender is in Edit Mode there, and now the page is too.

## 2026-12-26: Checks that let wrong work pass

- Pillar (2-02): a ring that is turned, a thin oval, and wider lines above and below no longer pass.
- Saving (1-05): a cylinder saved in the first file before it had its name no longer passes.
- Level 1 project (1-06): the stack must be saved in a file. The text asked for it, but nothing checked it.

## 2026-12-26: The Outliner on the page

- Lesson 1-04 teaches the Outliner, but the page never showed it. Now 15 of its 23 steps show the list as it is in Blender after the step, with a blue ring round what to click.
- Lessons 1-03 and 3-07 show it too, where a step sends you there.
- The lines are read from Blender by the solution scripts, so they can't be wrong without a script failing.

## 2026-12-26: The nodes on the page

- Lessons 3-01, 3-06 and 3-07 told you to draw wires between nodes, and the page never showed a node. Now 52 steps show the Shader Editor under the 3D view, as in Blender, with a blue ring round what to use.
- The names, values, colors and wires are compared with Blender's own node trees by the solution scripts.
- Lesson 1-01 now shows orbiting, zooming and panning: the camera of a step can turn and slide.
- The modifier and constraint steps of 2-07, 2-08, 2-09, 5-04, 6-04 and 6-05 now show the panel of the Properties editor.
- 6-04 and 6-05 were read again as a beginner. The old text bent the knee to 15 degrees and not 75, and left the knee pole on its parent. Both have one action a step now, and Blender runs those actions in the solution scripts.
- The checkers were tried with odd and damaged scenes. No check ends in an error any more, right work that failed now passes (a typed 10 degrees, a rig beside the middle, Euler rotation, a scale that was not applied), and weights that are missing are found. 1-04 and 1-06 share their rules. 1-06 also asks that no object is a child of another.
- 3-03, 3-04, 3-06, 3-07 and 3-08 now show the UV Editor beside the 3D view, compared with Blender's own UV map corner by corner. The crate of 3-03 stays closed as in Blender and opens only while Unwrap plays.
- Levels 4 and 8 were read again as a beginner. 4-02 said that a new camera looks straight down and is not active, and both are false in a window: the proof had no 3D View. Level 8 now begins with installing Unity and making a project, and 8-04 places the fighter, the floor and the camera.
- Level 7 shows Blender's Timeline and Graph Editor under the model, compared with Blender's keyframes and curves. Its lessons were read again as a beginner: walk, attack and hit left out values, so nobody could make the poses on the page. Now each move has its bone, key and number, and the scripts type what the text says and compare.
- 8-04 shows Unity's Animator window and Inspector while the learner builds the controller, and 8-03 the import settings. Position, Rotation and Scale show as fields in 8-01, 8-02 and 8-04, with the numbers of the text. A script does what each step says, compares the graph with the picture and with `FighterMove.cs`. The look comes from Unity's manual: nobody has compared it with a real Unity yet.
- Level 6 was read again as a beginner and split: every bone, handle and weapon has its numbers, and the scripts do each step with Blender's own tools. Found on the way: bones drawn upward by hand get another roll than ours, and then the head of 6-07 looks backward. There is now a step for it. The Data tab in the panels shows the picture of a camera, a light or an armature, and that is compared with Blender.
- The home page shows a model to click, the brazier of 2-11, and a new visitor reads Start, not Continue. While measuring it: every page downloaded the text of all 55 lessons. That is separated now. The home page went from 699 to 477 KB, with the model on it. Measured with a production build in Chromium.
- Level 5 was read again as a beginner and split: 86 steps became 189, each with its keys and numbers. `solutions/replay.py` reads them from the text, does them with Blender's tools and compares shape, mode and selection with the page. 5-07 now fails a body whose halves were mirrored without Merge. The brush strokes of 5-01 can't run without a window and are still to be checked by hand.
- 3-02 to 3-06, 4-01 and 4-03 were read again as a beginner. The buttons are called Add and New Image, not OK. A baked picture does not come back with Ctrl + Z. The models are grey where Blender is in Solid view. 4-01 and 4-03 show the World, Render, Output and light settings, compared with Blender. 3-02 and 3-03 no longer ask for a second starter.
- 7-05 to 8-03 show the panel Animation (name, shield, X and list of clips) and the settings of the FBX export window. The export window is drawn by the code of Blender's own FBX add-on, so names and order are Blender's. The proofs export with the settings that the texts say. When this came together with the Render and World tabs, two readers of rows clashed. The proofs caught it, and it is repaired.
- Levels 1 and 2 were read again as a beginner. The model is close enough to click its small parts, the first step is only a new file, and installing, making a collection and Save As have one action a step. Hint 3 of an exercise first says how to get close. In Edit Mode, Frame Selected does nothing when nothing is selected, and a proof now refuses a step that forgets this.
- 3-07 and 3-08 were read again as a beginner. 3-08 went from 11 crowded steps to 49, and a script does all of them with Blender's tools. The exercise now notices a seam that runs across the flat ends: four of the eight upright lines of the brazier are wrong, and all four passed before.
- The README said that one lesson was being built. It now says what is here: 55 lessons, how to see the site and the extension on a PC, the commands, and how to put it online. An empty file `x` that came along by accident is gone.
- A review of the site's code found that a window of half a screen lost the text of steps with nodes or the Animator window. The text now stands beside the picture from 768 pixels, and no longer only from 1024. Also: Back to a step that turns the camera shows that turn again, a paused clip plays again on the next step, and the animation on the home page has Pause and Watch again. All 55 lessons were walked from start to end in a production build, without an error.
- 3-02, 3-04, 3-06, 4-04, 5-03, 5-06, 5-07 and 6-02 show the tabs of the Properties editor where a step sets something: slots of a material, the bake settings, the world, the camera and the render. 3-06 no longer says to open Influence, which is open already.
- Levels 6 and 7 are proven with the clicks that the texts say, and no longer with a helper that made the right bone active by itself. No step had the wrong bone active. Many pictures were wrong: the balls of a selected bone have Blender's colors now, and level 7 shows only the bone that is selected last, and not all bones clicked in a step.
- The check of the lesson files refuses more: a misspelled field in a step or an action, a playhead outside the Timeline, and two curves with one name. No lesson had any of it. A panel row with a list of rings always shows all of them.
- The exercises of all 55 lessons were checked for fairness, with 110 variations of a solved scene for each: other ways that are just as right, and work that is not done. About ten kinds of right work failed and three kinds of missing work passed. They are repaired, many texts now say what is checked, and wrong messages name the real cause. `test_fairness.py` keeps every check from ending in an error in odd scenes.
- "Your turn" was one block of up to 250 words. All 55 texts are now short paragraphs with a list of what must be true. How to load the starter and how to check stood in each text and again below it, so it now stands only below it.
- Level 1 has one action a step, and no step has more than 60 words (before: up to 100). 1-01 now shows the gray cube of a new file first, then the empty scene, then the house.
- Level 2 has one action a step as well, and no step has more than 56 words. `solutions/replay.py` now also presses the keys that a text names without a number, so ten of the eleven lessons are played from their own texts.
- All texts for the learner use US spelling now, as Blender does: gray, toward and "period key" on the numpad. A lesson number such as 1-02 is no longer cut in two at the end of a line.
- The view in a lesson keeps its place when the window changes size, also after it was slid to the side.
- An accessibility scan (axe) of all pages and six lessons found two small things: a number on the model now says its number to a screen reader, and orange names in the Outliner stand out a little more.
- Two parts of PLAN.md that were never built are there now. The page Review asks the cards of passed lessons again, each just before it would be forgotten. "Keep your progress" on the page Lessons saves everything the browser remembers to a file and adds such a file to another browser.
- Levels 7 and 8: no step has more than about 60 words, and a pose is a list with one line for each bone. A line of text no longer ends inside a key combination, a lesson number or a number with its unit.
- `docs/STATUS.md` starts with what works now, in place of the lists of finished work since the first day.
- The extension has a button "Show me" beside a failed check. It selects the faces, points, bones or objects that are wrong and brings them into view. Not yet looked at in a Blender window; the list for that is in `docs/STATUS.md`. Lesson 3-01 is not slow any more: 60 pictures a second without a graphics card.
- The extension was tried in a real Blender window for the first time, in version 4.0, because 5.2 with a window is not to be had here. Four things in its panel were wrong and are right now: labels were cut off, "Check my work" went out of view under a long list, the same message stood up to eight times, and the title was there twice. "Show me" went so close that nothing could be recognized. Now it turns the view to the wrong place and keeps the model in the picture.
- Levels 5 and 6: no step has more than 60 words, and moves, values and poses are lists. 5-06, 5-07 and 6-07 have a few steps more, because some steps asked for two things. After a loop cut in level 5 the page shows vertex select with the new points selected, as Blender does.
- In that window, real mouse clicks showed what a loop cut leaves selected, and the lessons have it right. One bug on the list was already fixed.
- Levels 3 and 4: no step has more than 60 words, and the values of a lamp, a camera or a tab are a list. The steps that use the Material tab, the Render tab for baking and the Object tab show them. In 4-04 each lamp has two steps: first its place, then its light.
- The last button of a lesson leads to the next lesson, and so does the main button after "Lesson passed". Both led back before.
- The switch "Render" had black text on blue, which was hard to read. It is white now, as on the other blue buttons. The production build was walked from the first to the last screen of all 55 lessons without an error.
- Opened all 49 manual links for the first time. The links of 4-03 (Cycles) and 6-06 (Rigify) had moved, and now lead to the right pages.
- The page Extension shows two pictures taken in Blender 5.2.6: where Install from Disk is, and the Blearn tab with a mistake in it. In the panel, a key combination such as Ctrl + Z no longer breaks over two lines.
- An empty message in the Blearn panel drew blank lines after the change of the line breaks earlier today. It takes no line again.
- Lessons 1-01 to 1-06 and 2-01 to 2-05 were played through in a real Blender 5.2.6 window, every step and exercise, with real clicks. Corrected: a double click on a number gives a wrong value (one click is right), the panel with the settings of a new object is folded at first, File > New closes the sidebar, dropping a name on an object in the Outliner needs Shift to tie them, the title after Last Session, and more. Show me keeps some room round an object, and the warning after Load starter file fits the bar.
- Show me says "Ctrl + Z brings you back to Sculpt Mode" when it was pressed while sculpting or painting. Tried in a real window.
- Lessons 5-01 to 5-07 were played through in a real Blender 5.2.6 window. Corrected: where a stroke has to start, closing the Remesh panel and the color picker, which faces are the eyes and the mouth, coming close to the starter first, and more. New check "No double points" in 5-05 and 5-06, because E and then Esc passed everything.
- New check "No double points" in 2-03: E and then Esc leaves faces nobody sees, and the bench passed with them. The sample result link in contract/ and the picture on the page Extension have the new count.
- Lessons 6-01 to 6-07 were played through in a real Blender 5.2.6 window. Corrected: the menu of the meta-rig, which bone a click takes and from which side, the mouse back over the model before a key, the settings of Normalize All, and more. The picture shows points without any weight black, as Blender does.
- Lessons 2-06 to 2-11 and 4-01 to 4-04 were played through in a real Blender 5.2.6 window and corrected. The panel shows failed checks first, keeps the chosen lesson after File > New, and keeps a size such as 0.05 m on one line. Show me stays in the camera view when the camera itself is the problem. In 2-09 a stone with one square end no longer counts as round.
- Lessons 3-01 to 3-08 were played through in a real Blender 5.2.6 window and corrected: one click on a number, how to close the color picker, where a color stop can be clicked, how to find UV Stretch, naming a new picture, and more. The hammer (3-02) and the crate (3-04) of the starter files no longer stand in the way, and the nodes of the 3-06 starter no longer overlap.
- The starter files from level 4 on have their colors in Solid view too. Before, the models were gray in Blender while the site showed them in color. Two color steps in 5-07 say how to close the color picker.
- Levels 7 and 8 were played through in a real Blender 5.2.6 window, up to the export to Unity. Corrected: more room for the Timeline, lists that start folded, which view lets you click a bone, and what a preset keeps (the settings, not the folder and the name). With that, all 55 lessons were played. In level 8, a file that was never saved gets advice. Messages say "at frame 1 and 49".
- 5-03: a dwarf whose feet overlap no longer passes. The exercise asked for a gap already, and now a check of its own looks at the feet.
- 7-03, 7-05 to 7-08 and 8-02 (up to the export) were played a second time with the corrected texts, every pose typed by hand. Corrected: the Timeline is made higher before a diamond must be clicked, the model is brought close before small parts must be clicked, and 8-02 says to save the file as chest.blend.
- 1-03, 1-04, 2-08, 3-01, 3-05 and 3-08 were played a second time with the corrected texts. Corrected: a panel that is already open is not clicked shut (1-03), the way back when the nodes slide out of view (3-01), and which part to click for the bronze (3-08).
- 6-01, 6-03, 6-05 and 6-07 were played a second time with the corrected texts, and the new checks of 5-03, 5-05 and 5-06 were tried by hand. Corrected: which name to read when the feet lie behind each other, keep the brush on the boot, the mouse back over the fighter before a key, and a click at a new spot after binding.
- 6-03 and 6-07 have a new check: the feet move nothing above the lower legs. A brush that slips off the boot also paints the body behind it, and that body tears when the fighter walks. The hint was tried in a real Blender window.
- The owner chose the license: GPL-3.0-or-later for the whole repository. `LICENSE` holds the text, the extension zip has a copy, and the page Extension names it. Level 9, "Build a world", is planned: eight lessons that end in an arena for the fighter.
- The site has a page Keys: every important key, what it does and the lesson that teaches it. The page Lessons has a search field. Lesson 1-02 now also names Redo, Shift + Ctrl + Z, which no lesson did.
- The page that shows a result no longer loads the text of every lesson. A lamp that points away now gets the advice to turn it, and not to give it a huge Power.
- Lesson 9-05 teaches Geometry Nodes: stones scattered over sand, then grass in a yard. The site draws the Geometry Node Editor.
- 14 lessons of levels 1 and 2 were played a second time with their corrected texts. All exercises pass. Small changes: a view that hides the door, a barrel that starts inside the crates, a file name used twice, the sidebar that closes with a new file, and US spelling. The check for the panels in 2-04 let 0.05 m pass as 0.06 m; it no longer does.
- The Blearn tab now says under the button Show me what was selected, not only the thin bar at the bottom.
- Lesson 9-03 teaches curves: an iron bracket for a torch, then a rope between two hooks. Lesson 9-04 teaches proportional editing: a hill and a ridge, then the ground of the arena.
- Lesson 9-01 teaches a modular kit: wall, floor and post on a 2 m grid, put together with snapping. Lesson 9-02 teaches the Boolean modifier: an arched gate, then a tower wall with arrow slits. The page draws an object that shows only its lines, and flat faces that bend inwards.
- Lesson 9-06 colors a whole kit with one small picture. Lesson 9-07 makes light copies of a rock for far away and a simple shape to bump into, ready for the LOD Group of Unity.
- Nine lessons of levels 6 to 8 were played a second time. Two checks passed wrong work and no longer do: in 7-04 a pumpkin that is flat in the air, in 8-03 a file that also holds the camera and the light. Several steps now say how far to zoom, because the model left the view.
- Under Show me, the Blearn tab says that Home shows everything again.
- The seven lessons of level 5 were played a second time. In 5-05 a step told the learner to click a face that is hidden in a pit, and now it looks from above first. Many smaller places say what a beginner sees and why it is right.
- A color code in a lesson shows its color and is copied with one click, so nobody types six signs by hand.
- A push no longer deploys the site: `web/vercel.json` turns that off for every branch. The owner wants the code in `main`, but the site not live yet.
- Nine lessons of levels 3 and 4 were played a second time. A render that does not fit its window needs Home, and the lessons say so. After Show me, the Blearn tab says to leave out the first Tab of a hint, because Blender is in Edit Mode already.
- Lesson 9-08, the project of level 9: a ruined arena from linked pieces, with a rope, scattered stones, evening sun, a picture and an export to Unity. 13 checks, and seven different arenas pass them. With it level 9 is complete, and the course has 63 lessons.
- Lessons 9-01 to 9-07 were played by an agent who had not written them. Three checks passed wrong work and no longer do: in 9-01 a panel that was pushed out and back again, in 9-02 a round window below the slits, in 9-05 copies too small to see. US spelling: inward, outward and afterward everywhere.
- One reader went through all 63 lessons in order. Words such as prop, low-poly, voxel and roll are explained where they first appear, repeated review cards ask something new, and no text calls level 8 the end any more. 5-07 tells the learner to save after the body.
- The extension was reviewed. Load starter file works while a linked collection is active and tells when a starter is damaged, one error beside a rule no longer stops the whole Check, a Blender in Japanese passes 6-07 with Shade Auto Smooth, Blearn starts with the lesson of the last time, and the mouse shows that a long Check is running.
- The checks of levels 5 to 9 were attacked with wrong work and with unusual right work. Nine groups of gaps are closed: among them a cactus with one arm, a body that faces backward, an ogre with three mouths, a well with a stone beam, and an .fbx that is older than the scene.
- The site was used and reviewed as a learner and as an engineer. Browser Back goes screen by screen, a step has an address of its own, two open tabs no longer count a card twice, the Keys search knows words such as "undo" and "ctrl+b", a PC without 3D gets advice, and there are an error page, a sitemap and security headers. A card is due up to eight hours early, so that the next day always counts.
- The checks of levels 1 to 4 were attacked with wrong work and with unusual right work. Repaired: hidden lamps and crates that a render still shows (level 4), a bench with stumps for legs or four posts for a backrest (2-03), a wall with holes (2-05), a picture that is too small (3-06, 3-07), metallic wood and a picture that is not packed (3-04), and one material in two slots (3-02).
- Seven lessons of levels 7 and 8 were played a second time. 8-02 passed a file in which the signpost still looked the old way, and it now has a tenth check for what else is in the file. 7-03 says that R can make full turns, and a disc that spins like a coin fails. 7-07 asks for the step of the hips at the frame that the check looks at. In 7-08 the pose of the hit is made in two steps for the arms.
- Level 10, "Your fighter, finished", has begun with lesson 10-07: a hit point on the sword, a marker at the frame that hits, and a script for Unity that lets an enemy be hit and fall. The script was compiled and tested against stand-ins, not in Unity itself.
- Lessons 10-01 (work from drawings), 10-02 (join a head and a hand), 10-03 (unwrap a whole fighter) and 10-06 (a turntable as a video) were written, each played in a real window of Blender 5.2.6.
- Seven lessons of levels 3 and 6 were played a second time. A face bone that ends in the wrong place (6-01) and a thigh that was pulled off the hips (6-05, 6-07) now fail. Show me no longer costs brush strokes when you undo it.
- Lesson 10-05 bakes the rusty brazier into four pictures for Unity. Metallic and Smoothness come into one picture with a Mix Shader and a Transparent BSDF, because the Compositor changes the numbers on the way.
- Lessons 10-01 and 10-02 were played by somebody who had not written them. The drawings on the site are sharp now, advice for a locked picture works, and Show me says why it can't select something locked.
- The Blearn tab picks a lesson from a menu of levels. The one long list ended at 5-01 on a small screen.
- Lessons 10-06 and 10-07 were played by somebody who had not written them. A beaten enemy no longer sinks into the floor, the F key stops the fighter at once, and 10-06 no longer lets the learner delete the whole scene by mistake.
- Every first step that needs a starter file now says to pick the lesson first. After a restart the panel shows the lesson of last time.
- Somebody who knows Unity read every Unity step of levels 8 to 10. FighterMove.cs uses a Character Controller when the fighter has one, because without it the fighter walked through every wall of the arena. The lessons now also say what happens to the clips when fighter.fbx is replaced. All of this still has to be tried in Unity; docs/STATUS.md lists it by risk.
- The checks of 10-01, 10-02, 10-05, 10-06 and 10-07 were attacked. A flat shield, a video with a brazier left in the scene and a fighter without its sword in the render now fail. A small hit point, a hand that was clicked last and a crate with its location applied no longer do.
- Lessons 10-03 and 10-05 were played by somebody who had not written them. 10-05 has 21 steps in place of 25. A picture that was made a second time and got a number in its name is now named by the check.
- Lesson 10-04 paints the whole fighter in one picture of 2048 pixels. Two agents had each made a short form for pictures on the site; there is one now, `runs`, which can lie over an earlier picture.
- The panel of the extension stays English in a translated Blender, and lesson 1-01 says how to set Blender to English, because the lessons use the English names.
- Lesson 10-04 was played: body strokes now go right through the model, so front, sides and back are painted at once. Show me says the right number of Ctrl + Z after painting.
- A review of the code since the last push to main: a check that hung on an unwrapped model, two that ended in an error, and slow checks on models with many faces are repaired.
- Lesson 10-08, the last project, is written: the finished fighter with paint, clips, arena, picture, video and export. All 71 lessons exist. A step can now offer a .blend file.
- Lesson 10-08 was played twice, with the starter and with own files that still have a Mirror and a separate head: the order of the plan is safer now, and the check of fighter.fbx sees an unbound body and an old map.
- Check my work is much faster on sculpts: the rules of one press share the meshes they open, and count with numpy. A lesson that froze Blender for 25 seconds now takes 1 to 3.
- The home page shows the finished fighter as the goal of the course, and a shared link has a preview picture.
- Levels 6 to 10 were read in one go: models that landed inside each other in Unity have their own places, and files that later lessons need are kept.
- Levels 1 to 5 were read in one go: lesson 4-03 now teaches light from a material before the embers need it, and every key of the numpad has another way.
- All lessons were clicked through in Firefox and in WebKit, the engine of Safari, without an error.
- The painted fighter of 10-04 can be carried onto the rig in the last project, own walls and gates into the arena project, and 4-02 teaches how to set the camera to the view.
- Lessons 10-04 and 10-08 were replayed word for word: all checks pass, and the check of fighter.fbx now asks for a new export when the body changed its shape.
- The last project was played with the body painted in 10-04, from the first stage to 12 of 12 checks. Its text now protects the painted file from being overwritten.
- The model of lesson 10-01 is written in the same order each time, so running its script leaves no changed file. Lesson 7-08 names a way to look from the side without a numpad.
- The checks of an exported .fbx see when a movement or a shape was changed after the export, and ask for a new one. Before, they only looked at the length and the size.
- The lessons were looked at in the window of a small laptop and with everything drawn 1.5 times as large. Where a name or a button is cut off, the text says how to reach it.
- The site was used with a screen reader and without a mouse. It now says each step, each picture and each key, the arrow keys turn the model, and the first Tab skips the menu.
- The last project notices when the painted body of 10-04 hangs on the rig of a fighter with other proportions, and says to take the own body.
- A second reader looked for false alarms in the new check of exported movements and found some in rare cases. They are repaired, each with a test.
- The remaining lessons were looked at in the window of a small laptop. Five steps now say how to reach what is cut off.
- The first visit to a lesson no longer freezes: the 3D view prepared patterns that most lessons don't have.
- The 3D view now gets ready beside the page, so the page can be used at once and the first animation does not stutter.
- The owner wants the site online: a push to `main` now deploys it, and the extension sends results to its address.
- Level 13 has begun: lesson 13-01 teaches drawing with Grease Pencil (an emblem with layers, ink and colors), and lesson 13-02 teaches a drawing that moves (a sword slash in six drawings). The extension checks both, and the lesson page can show the layer list and Draw Mode.
- Level 11 has begun: lesson 11-01 teaches Solidify (armor from a thin sheet), and lesson 11-02 teaches the Lattice (a straight tower turns crooked). The site and the extension know 13 levels now.
- Level 12 has begun: lesson 12-01 teaches Rigid Body (a ball knocks down a wall, then keyframes for a game), and lesson 12-02 teaches Cloth (a cape on the fighter). The checks never play a simulation: they read what is saved.
- A new page lists all modifiers of Blender with one line each. The number beside a modifier opens the lesson that teaches it, and the others link to Blender's manual. A test compares the names with Blender.
- Lesson 12-03 teaches liquid (water runs into a fountain), and lesson 12-04 teaches smoke and fire (a burning brazier). Both are baked in the folder of the learner's file, and the extension reads the saved frames.
- Lesson 11-03 teaches Simple Deform (a twisted post and a bent arch), and lesson 13-03 teaches Line Art (comic lines that Blender draws by itself). 81 lessons exist now.
- Lesson 13-04, the project of level 13, is written: a comic panel with the fighter, the word KLANG!, Line Art, speed lines and a frame. Level 13 is complete.
- Lesson 11-05 teaches Displace and Wireframe: a rough rock, a second one from the same settings, and an iron cage. The lesson page can show the Texture tab.
- Lesson 11-04 teaches Screw and Skin: the thread of a big bolt and a dead tree, both from a few lines.
- Lesson 12-05, the project of level 12, is written: the siege, in which a wall breaks, a flag flies and a fire burns in one night picture.
- Lesson 11-06, the project of level 11, is written: a lantern on a crooked post, with six modifiers. All 86 lessons in 13 levels exist. README, STATUS and PLAN say so.
- On the page Lessons, numbers such as 12-02 stay on one line. Lesson 13-03 has the name of its tool, Line Art, in its title.
