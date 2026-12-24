# Blearn suggestions report

Reviewed at commit fe3f15a on branch `phase-0-1`, from the code, the lesson file, the spec and 12 of the Task 6 screenshots. I did not run the site or Blender. Claims about how Blender behaves are marked where they come from reading the code and geometry.

Effort: S is under an hour, M is half a day, L is days.

**Fix bugs B-1 and B-2 before any suggestion.** B-1 can stop a beginner at step 1, and B-2 gives wrong advice on a very common mistake. Both are small.

## Do these first

### S-1. Make "Your turn" a different model from the steps (M)

**Problem.** Step 8 already tells the learner to name the object Table and press Check my work. A learner who only copied the steps gets 4 / 4 and can press Send to site before reaching "Your turn". The exercise then asks for the same table again. A pass proves copying, not the skill, and the spec asks for "a similar model without steps".

**Change.** Use the same starter slab, but ask for a bench named `Bench`: four legs down, then the three faces along one long edge of the top pulled up about 0.6 m as a backrest. This makes the learner choose the faces, extrude a joined group, and extrude upwards.

- `lessons/2-03-extrude.json`: end step 8 after the rename. Rewrite `exercise`, `checks` and `hints` for the bench, and add a picture or model of it.
- `extension/blearn/rules.py`: add one rule that a plain table fails. For example, the faces at the object's highest level may cover at most 25% of its footprint. The backrest covers about 12.5%, a table top 100%.
- `solutions/2-03-extrude.py`: prove that the bench passes and that a table renamed Bench fails.

Then make it a rule for every lesson: the finished follow-along model must fail the exercise's checks. The solution script can assert that.

**Who benefits:** every learner, and the owner most, because a pass becomes evidence.

### S-2. Let a pass reach the phone (S)

**Problem.** Lessons are read on the phone, but Send to site opens the browser on the PC. Progress and review cards are saved per browser, so the phone never shows "Passed", never moves Continue forward and never gets the cards. This hits the exact setup the spec is designed for.

**Change.** In `YourTurn` (`LessonParts.tsx`), add a quiet button below the checks: "Passed on your PC? Tick it off here too". It should do what `recordPass` in `ResultApp.tsx` does, so move that function into `web/src/lib/`. The spec already accepts that a pass can be faked. Later, `/r` can show its own address as a QR code to scan (M).

This only matters once the site is deployed, because `blearn.config.json` still points to `http://localhost:3000`.

**Who benefits:** the owner, on every lesson.

### S-3. Keep parts clickable at every step (S)

**Problem.** Only steps 1, 5 and 6 have hotspots. The other five say "No parts to tap in this step", including steps 7 and 8, which show the finished table. The main feature is off for most of the lesson.

**Change.** In `hotspotsForStep` (`web/src/lib/hotspots.ts`), show every part whose own step is at or before the current one:

| Step | Parts shown |
| --- | --- |
| 1 to 4 | Table top |
| 5 | Table top, corner |
| 6 to 8 | All four |

The function will need the step order, and one test in `hotspots.test.ts` must change. No lesson data changes. It should also fix the known problem in step 6 where clicks on the table top near a corner open "Leg".

**Who benefits:** every learner, in every future lesson.

### S-4. Add a hands-busy mode for the phone (M)

**Problem.** The learner's hands are on the PC, but the phone needs a scroll and a tap for each step, may dim while they work, and forgets the current step if the page reloads.

**Change**, in `LessonView.tsx`:

- Add large Back and Next buttons beside "Step 5 of 8". They can call the existing `goToStep`.
- Save the current step per lesson in `localStorage` and restore it on return.
- Ask the browser to keep the screen on while a step is open (Screen Wake Lock API). Ask again when the page becomes visible, and ignore it where unsupported. It needs HTTPS, so test it on the deployed site.

**Who benefits:** the owner, at every step of every lesson.

### S-5. Make "I learned it" a gate in the pipeline (S)

**Problem.** The spec's own top risk is building for months without learning Blender. The rule against it exists only as a sentence in `PLAN.md`. `CHECKLIST.md` tracks what was built and has no line for what was learned.

**Change.**

- Add a required lesson field, `"learned": null` or a date. The owner fills it in after passing the exercise by hand.
- Make `scripts/sync-lessons.mjs` fail when more than one lesson has `learned: null`. Then lesson N+1 can't start until lesson N has been done.
- Add a "Passed by me" date beside each lesson in `CHECKLIST.md`.

Start with 2-03: do it by hand before writing any Phase 2 code. Every place the owner gets stuck is a real lesson fix.

**Who benefits:** the owner.

## The rest, ranked

| Id | Suggestion | Why | Effort | Area |
| --- | --- | --- | --- | --- |
| S-6 | Light up the part that was clicked, not only its dot. Assign each triangle to its nearest hotspot with `nearestHotspot`, then tint the selected group. "Where the leg leaves the slab" is a line, not a surface, so mark its points instead. | In `fix-360x740-back-leg.png`, choosing the leg only turns the front-left dot orange. A click on another leg gives no sign that it was understood. Needs no new assets. | M | 3D viewer |
| S-7 | Start each part card with actions, and put the reason second. Add a hotspot list `do`, shown as numbered lines. For Leg: "Tab, then 3", "Shift-click the 4 corner squares underneath", "E, 0.7, Enter". Keep `how` as one or two sentences of why. | The card is headed "How to make this", but Table top says "You never edit it directly" and the corner card explains without instructing. The Leg card skips Edit Mode and face select. | S for this lesson | Lesson content, 3D viewer |
| S-8 | Put a line above step 1: "On your PC: Blender 5.2 or newer with the Blearn extension installed", linked to `/extension`. On that page, say to open it on the PC. | Step 1 says "Open the Blearn tab", but the lesson first links to the extension after all 8 steps. On a phone, the download button saves the zip to the wrong device. | S | Site |
| S-9 | Add a no-doubled-vertices rule and use it here. | The first listed mistake is a cancelled extrude that leaves hidden faces. No current rule looks for it, so a table with that fault can still pass 4 / 4. Level 2 needs the rule anyway. | M | Extension |
| S-10 | Animate the extrude between steps 5 and 6, with a replay button. Prove it on this lesson first. The solution script could export the leg movement as a glTF morph target. | The model jumps from orange squares to finished legs, so the one action being taught is never seen. Watch for two things: `export_apply=True` conflicts with shape keys, and the edge lines need to move too. | L | 3D viewer, pipeline |
| S-11 | Allow an optional cropped Blender screenshot on a step. Start with steps 1 to 4: sidebar tab, mode selector, face select button, axis gizmo. The owner can take them while doing the lesson. | Steps 1 to 3 show the same slab, while the text describes buttons a beginner has never seen. The 3D model can't show Blender's interface. | M | Lesson content |
| S-12 | Let the extension read lessons from a folder set in its preferences, falling back to the bundled ones. Add a Reload button that clears the `all_lessons` cache. | Lessons ship inside the zip, so each wording or check fix means rebuild, reinstall and retest. With 53 lessons, that is the slowest loop in the project. | M | Pipeline |
| S-13 | Make `npm run solutions` run every script, or one by id. Move the generic parts of `solutions/2-03-extrude.py` (file checks, size limit, summary, main flow) into `common.py`. | `package.json` names 2-03 directly, and each new lesson would copy about 60 lines. Do this while writing lesson 2, when it is clear what is shared. | M | Pipeline |
| S-14 | Give each review card an `id`, and use it instead of its position in the deck key. | `ResultApp.tsx` saves cards as `2-03-extrude:0`, `:1` and so on. Inserting or reordering a card gives its schedule to a different card. It is cheap now and needs a migration once real decks exist. | S | Pipeline |
| S-15 | Change Phase 2's order: review page, then backup, then Level 1 lessons one at a time, then the level map. Until the map is needed, use a plain list. Recommend an order instead of locking lessons. | Cards are already saved, but there is no page to review them, although the pass message mentions them. A map of 53 mostly missing lessons teaches nothing. Locks would also block the owner, whose first lesson is 2-03. | S to re-plan | Motivation, site |
| S-16 | Replace two cards. Drop "Apply an object's scale", which the learner never does here. Add "How do you extrude exactly 0.7 m?" and "Why select all four corners before pressing E?" | Six of the seven cards ask for a hotkey or a command. The best one, about a cancelled extrude, asks what happens and why. At 7 cards a lesson, 53 lessons make about 370 cards, so limit it to 5. | S | Lesson content |
| S-17 | Say where the slab's cuts came from, on the Table top card: "Blearn cut these lines for you. You will make your own in the loop cut lesson." | The starter hides the hardest part. A learner may think they can build this from a cube, then find no corner squares to select. | S | Lesson content |
| S-18 | Add Top, Front and Below buttons to the viewer, using the existing `look()` function. | Turning the model needs a drag, so keyboard users can't see the underside. The buttons also help on a small phone and teach Blender's own viewpoints. | S | 3D viewer, accessibility |

## Bugs noticed in passing

- **B-1. The starter slab loads inside Blender's default cube.** The default cube spans -1 to 1 on every axis. The slab spans x -1 to 1, y -0.6 to 0.6 and z 0.7 to 0.8, so the cube encloses it. Neither the lesson nor `load_starter` mentions the cube. Step 2 then says "Click the slab", which would pick the cube. Found from the geometry, not tested in a Blender window. Fix: begin step 1 with deleting the default cube, and have Load starter file warn when another mesh overlaps the starter.
- **B-2. Forgetting to rename gives four failures and wrong advice.** With no object called Table, all four checks fail with `No object named "Table" in this scene`. The last one also asks "Did you extrude every leg?", even when the legs are perfect. Fix: when `object_exists` fails, show the other checks as "not checked yet". Name the active object in the message: `The selected object is called "Slab". Press F2 to rename it.`
- **B-3. The failed result on the site can't explain itself.** `/r` shows the check's label beside a red cross, such as "Scale is applied". Only one of the four checks has a `hint`, so the other three show no fix. The link does not carry the `detail` text. Fix: give every check a hint.
- **B-4. The checks don't test what the exercise asks.** It says the legs must "reach the floor", but `ground_contacts` uses the object's own lowest point. Legs 0.1 m long, still in the air, pass. Either soften the sentence or check the height.
- **B-5. The longest card is cut off at 360 x 640.** The bottom edge of "Go to step 5" is clipped until the card is scrolled (`360x640-longest-card.png`).

## What is already good and should not be changed

- **One lesson file for both text and checks**, with a solution script that proves a correct table passes and a three-legged one fails.
- **The whole model answers a click**, not only the dots. The numbered list below it does the same job for keyboard and screen reader users.
- **The sticky viewer on the phone.** The model and the current step fit on one 360-wide screen.
- **Step 5's view from below with orange squares.** It is the clearest teaching moment in the lesson.
- **The Common mistakes section.** Each entry gives a symptom and an exact fix.
- **The hints.** They move from idea to method to near-answer and open one at a time. Keep that grading when the exercise changes.
- **The three-leg failure message.** "Touches the floor in 3 places, needs 4" says exactly what is wrong.
- **Light 3D for weak hardware.** Models are under 5 KB each, and the viewer draws only when something changes.
- **Checks that never change the scene and work offline.**
