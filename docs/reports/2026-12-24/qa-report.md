# QA report: Blearn phase 0-1, HEAD fe3f15a

Tested 2026-12-24 in a fresh clone, on Windows 11, Node 22.23.2, Blender 5.3.1 (background only) and installed Chrome (headless). Blender 5.2 is not installed, so nothing here was run on the version the plan targets.

**Part A: pass. Part B: pass. Bugs: 0 Critical, 6 Important, 13 Minor.**

## Part A: fresh-clone pipeline

| Command | Result | Notes |
| --- | --- | --- |
| root `npm test` | exit 0 | 16 of 16 |
| `npm run sync:check` | exit 0 | "Lesson copies are up to date" |
| `npm run test:blender` | exit 0 | 43 tests |
| `npm run solutions` | exit 0 | Finished table 4/4, three legs 3/4. The assertion that every `at` and `also` pick point is on the surface passed |
| `npm run sync:check` again | exit 0 | |
| `npm run build:extension` | exit 0 | 74,382 byte zip |
| web `npm ci` | exit 0 | `npm install` not needed. Peer warning: eslint 10 is outside the range eslint-plugin-react 7.37.5 accepts. 0 vulnerabilities |
| web `npm test` | exit 0 | 54 of 54 |
| web `npm run lint` | exit 0 | no warnings |
| web `npm run build` | exit 0 | no warnings |

- **Tracked files changed by `solutions`:** `lessons/assets/2-03-extrude/starter.blend` and its copy under `extension/blearn/`. The README says this happens. The `.glb` files came out identical.
- **Changed by `build:extension`:** `web/public/downloads/blearn-0.1.0.zip`.
- **Rebuilt zip against committed zip:** same 10 files, but two differ in content. `starter.blend` is expected. `lessons/2-03-extrude.json` is **stale in the committed zip**: see Q-7.
- **PATH:** without the workaround, `npm test` fails here with "'node' is not recognized". The cause is a stray quote in this PC's PATH (`C:\Program Files\dotnet"`). A new user with a normal PATH would not hit it; the owner will, on this PC, when following the README.

## Part B: end-to-end loop

The rebuilt zip was installed with Blender's own extension installer into a scratch profile, with the site address preference set to `http://localhost:3100/`. The URL was captured by replacing Python's `webbrowser.open`, so the real Send operator and the real `wm.url_open` both ran.

| Step | Result |
| --- | --- |
| Load starter, extrude 3 corners by 0.7, rename to Table, Check | 3/4. "Touches the floor in 3 places, needs 4", plus the four-legs hint |
| Open the 3-leg URL | "Not there yet", 3 of 4, names the failed check with the hint, storage empty. Pass |
| Extrude the fourth leg, Check | 4/4, in Edit Mode and in Object Mode |
| Open the 4-leg URL | "Lesson passed", progress stored, 7 review cards stored. Pass |
| Home and lesson page | "1 of 1 lesson passed", Passed badge. A lesson tab that was already open updated by itself. Pass |
| Open the 3-leg URL again | Shows the failure; the earlier pass and its date are kept. Pass |

3-leg URL:

    http://localhost:3100/r#v1.eyJ2IjoxLCJsZXNzb24iOiIyLTAzLWV4dHJ1ZGUiLCJwYXNzZWQiOjMsInRvdGFsIjo0LCJjaGVja3MiOlsxLDEsMSwwXSwiZXh0IjoiMC4xLjAiLCJibGVuZGVyIjoiNS4zLjEiLCJhdCI6MTc5ODEwMjYzM30

4-leg URL:

    http://localhost:3100/r#v1.eyJ2IjoxLCJsZXNzb24iOiIyLTAzLWV4dHJ1ZGUiLCJwYXNzZWQiOjQsInRvdGFsIjo0LCJjaGVja3MiOlsxLDEsMSwxXSwiZXh0IjoiMC4xLjAiLCJibGVuZGVyIjoiNS4zLjEiLCJhdCI6MTc5ODEwMjYzM30

### Messages in other situations

| Situation | Result | Clear to a beginner? |
| --- | --- | --- |
| Check from Edit Mode | 4/4, mode kept | Yes |
| Moved, lifted and turned around Z | 4/4 | Yes |
| Tilted 0.2 rad | "Touches the floor in 2 places, needs 4", "Did you extrude every leg?" | No, see Q-2 |
| Named Slab, `table`, `Table ` or `Table.001` | 0/4, the same name message 4 times plus the leg hint | Partly, see Q-2 |
| Scale (1, 2, 1.5) | "Scale is (1.00, 2.00, 1.50). Apply it with Ctrl+A > Scale" | Yes |
| N-gon | "1 face has more than 4 sides" | Says what, not which face or how to fix it |
| One leg 0.02 m longer | "Touches the floor in 1 place, needs 4", "Did you extrude every leg?" | No, see Q-2 |
| Text object named Table | "\"Table\" is not a mesh (type: FONT)" | Mostly |

Check left the vertices, selection and transform unchanged. Load starter also worked from Sculpt and Weight Paint modes and with hidden, disabled and excluded collections. Disabling and re-enabling the add-on was clean.

## Bugs

### Important

**Q-1. A table whose legs do not reach the floor passes.**
- Steps: load the starter, extrude the four corners 0.3 instead of 0.7, name it Table, Check.
- Happened: 4/4, including "Touches the floor in 4 places". The feet are 0.4 m above the grid.
- Expected: a failure, or wording that matches. The exercise says "four legs that reach the floor".
- Note: `ground_contacts` measures from the object's own lowest point on purpose, so moved tables pass. This is a design decision to revisit, not a coding slip. Four loose cubes joined with no table top also pass 4/4.

**Q-2. The floor hint gives wrong advice whenever the problem is not a missing leg.**
- Steps: (a) finish a correct table but leave it named Slab, Check; or (b) make one leg 0.72 long and three 0.7, Check.
- Happened: (a) 0/4, with "No object named Table" four times and then "Did you extrude every leg?" about a correct table. (b) "Touches the floor in 1 place, needs 4", with the same hint, though all four legs are there.
- Expected: (a) one name error, with the other checks marked as waiting for it. (b) a message about legs of different lengths.

**Q-3. The result page does not say how to fix three of the four checks.**
- Steps: send a failing result for the name, scale or n-gon check. The empty-scene result shows all of them.
- Happened: "Fix this in Blender" followed by only the check's label, such as "Scale is applied" next to a red cross. The specific message stays in Blender, and only the floor check has a `hint` in the lesson file.
- Expected: one line of advice for each failed check.
- Screenshot: C:\Users\MY PC\AppData\Local\Temp\claude\s\034906089425\scratchpad\qa\shots\B-empty.png

**Q-4. On a phone, an open part card covers the lesson and stays there while you scroll.**
- Steps: 360x740 touch, tap the Leg dot, then scroll down.
- Happened: the viewer and card stay pinned from the top to y=637, and the nav starts at y=684. About 47 px of lesson is visible, so the page looks stuck. At 320x568 the gap is about 7 px. Playwright could not click anything lower on the page until the card was closed.
- Expected: the card closes, shrinks or scrolls away when the learner scrolls on.
- Screenshot: C:\Users\MY PC\AppData\Local\Temp\claude\s\034906089425\scratchpad\qa\shots\phone-card-then-scroll.png

**Q-5. An animated background runs all the time but is never visible.**
- Steps: open any page, leave it idle, record a 5 second trace. Then sample pixels where the aurora should be.
- Happened: the 3D viewer drew 0 frames when idle, which is right, but Chrome still drew 301 frames in 5 seconds because of two endless `drift` animations on large 90 px blurs. Sampled background pixels at three spots are exactly #06080e, and screenshots taken while it runs are identical.
- Likely cause: `.aurora` and `.grid-fade` have `z-index: -1` and `body` has its own background, so both are painted behind it.
- Expected: visible and cheap, or removed. The target PC has a Vega 8 iGPU shared with Blender. I did not measure GPU load.
- With reduced motion on, it still draws about 270 frames in 5 seconds.

**Q-6. The downloadable zip sends results to localhost.**
- Steps: install the zip from `/extension`, Check, Send to site, leaving the site address preference empty.
- Happened: opens `http://localhost:3000/r#…`. The extension page tells people with a wrong address to clear the setting, which goes back to this same address.
- Expected: the deployed address. Probably known, because the site is not live yet, but it must change before anyone downloads the zip. Nothing in the build warns about it.

### Minor

- **Q-7. The committed zip is out of date, and no check notices.** Unzip `web/public/downloads/blearn-0.1.0.zip` at HEAD and compare its `lessons/2-03-extrude.json` with the source: the zip lacks `view` and `also`. The extension does not use those fields, so there is no effect today, but a changed check would ship stale the same way while `sync:check` stays green.
- **Q-8. The model does not answer clicks in most steps.** Steps 2, 3, 4, 7 and 8 have no parts; they say "No parts to tap in this step". In step 5, clicking the middle of the slab does nothing and says nothing. Clickable models are a main feature, so this may matter more to the owner than its rating.
- **Q-9. On short, wide windows, clicking a part scrolls the model away.** At 844x390 (phone on its side) the model is fully off screen once the card opens. At 1024x600 about a quarter to a third of it is cut off. At 1280x800 the page jumps by up to 89 px. Screenshots: C:\Users\MY PC\AppData\Local\Temp\claude\s\034906089425\scratchpad\qa\shots\H-land-phone-big-Leg.png and C:\Users\MY PC\AppData\Local\Temp\claude\s\034906089425\scratchpad\qa\shots\H-net-Leg.png
- **Q-10. An old result can be sent.** Check a passing table, delete it, press Send: a 4/4 link still opens. In the same way, fixing a leg and pressing Send without Check sends the old failure.
- **Q-11. A leftover practice table passes for the new one.** Keep the old Table, load a new slab, rename it (it becomes `Table.001`), Check: 4/4 with no legs on the new slab. The exercise does tell learners to delete the old one.
- **Q-12. The lesson page never mentions Send to site.** Step 8 and "Your turn" both end at "press Check my work". Only `/extension` explains how to tick the lesson off.
- **Q-13. The 404 page is a dead end.** `/zzz` and `/learn/nope` show the bare Next.js page: white in light mode, no nav, no link home. The first request for an unknown lesson id also returns HTTP 200 (later ones return 404). Screenshot: C:\Users\MY PC\AppData\Local\Temp\claude\s\034906089425\scratchpad\qa\shots\desk-badlesson.png
- **Q-14. Without JavaScript the lesson page stays on "Loading the lesson…".** The lesson text is in the HTML but hidden. `/r` stays on "Reading your result…". Home and `/extension` read fine. Screenshot: C:\Users\MY PC\AppData\Local\Temp\claude\s\034906089425\scratchpad\qa\shots\nojs-lesson.png
- **Q-15. Keyboard gaps.** The model cannot be turned from the keyboard. Esc does not close the card. Focus drops to the page body after opening hint 3 and after pressing "See the finished model", because the button disappears. On a phone-sized screen, 4 of 30 focused controls sit partly behind the bottom nav.
- **Q-16. The mouse wheel over the viewer never scrolls the page.** 30 wheel steps down left the page at 0. Swiping on the viewer on a phone does not scroll either.
- **Q-17. A blocked model blames the device.** Block the `.glb` requests: "The 3D model could not load on this device", with no retry button. Choosing another step and coming back does retry. "Drag the model to turn it" stays on screen. Screenshot: C:\Users\MY PC\AppData\Local\Temp\claude\s\034906089425\scratchpad\qa\shots\glb-blocked.png
- **Q-18. At 200% zoom (640x400) little is readable.** The pinned viewer and nav leave about 168 px for text, and the step 5 card is cut off. Screenshot: C:\Users\MY PC\AppData\Local\Temp\claude\s\034906089425\scratchpad\qa\shots\H-zoom200-s5.png
- **Q-19. A site address without `http://` can fail.** Setting the preference to `localhost:3100` passes `localhost:3100/r#…` to the browser as is. `blearn.app` correctly becomes `https://blearn.app`.

## What worked

- **Clicking the model:** a 40x22 grid of clicks from the default view, and another after orbiting underneath, found no dead spot on the finished table. All four dots, legs, feet, corners and top ends answer sensibly. Empty space closes the card. On touch I tapped six spots on the model and one empty one, all correct.
- **Viewer:** mouse and touch orbit, wheel and pinch zoom, all 8 steps, "Finished model", and "Go to step N" from all four cards at both sizes. The target step was never hidden by the viewer.
- **Lesson parts:** all seven are present. Hints open one at a time. I opened one review card, by keyboard. The manual link uses `_blank` and `noreferrer`.
- **Download:** the button delivers the zip the clone built, and Blender's validator accepts it.
- **Keyboard:** every button and link can be reached, the focus outline is always drawn, and there is no trap.
- **3D contexts:** 1 live after 30 fast step switches, 1 live after 20 trips to Home and back. The viewer recovers from a lost context. Back and forward keep the current step; reload returns to the finished model.
- **No WebGL:** a readable message, and the rest of the lesson still works.
- **Storage:** blocked or full storage gives an honest message. Eight kinds of corrupt data never broke a page, and a new pass still saved.
- **Bad links:** 24 variants (cut short, extra characters, wrong version, unknown lesson, wrong check count, huge or negative numbers, script text, 200,000 characters). None crashed. Only links whose four checks are all 1 counted as a pass.
- **Layout:** no sideways scroll at 320, 360, 390, 640, 767, 768, 820, 1024, 1280 or 1920 px on home, lesson, extension and result pages. By my estimate, the muted grey on the page background is about 6.5:1.
- **Console and network:** no errors in normal use, in production or `npm run dev`. No request to any other server.
- **Weight:** about 440 KB transferred for the lesson page. The largest JS chunk is 666 KB, or 167 KB compressed (it contains three.js). Home downloads the same scripts.

## Not tested

- **Blender 5.2 LTS:** not installed.
- **The Blearn panel as drawn on screen, real key presses, F2 and Undo:** these need a Blender window. The E step ran as `mesh.extrude_region_move` along the normal.
- **The live site:** not deployed.
- **Real phones, Safari, Firefox, screen readers and a real Vega 8:** not available. Phone results are Chrome emulation.
- **Whether the Blender Manual link opens:** I checked its address and attributes only.

All servers, browsers and Blender runs I started are stopped. Nothing in the main repo changed except this file.
