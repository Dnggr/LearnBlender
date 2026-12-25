# Checklist

## Needs you

In this order. Nothing here can be done from a cloud session.

- [ ] **Merge `claude/sweet-heisenberg-ubrtwx` into `main`.** Vercel deploys `main`. Until then the live site has none of the work under "Waiting on the branch", and its zip still opens localhost
- [ ] **Push your local lesson branches:** `lesson-2-07`, `lesson-1-02`, `lesson-1-03`, `lesson-2-10`, `lesson-3-01` and `minimal-lesson` are only on your PC. If the disk fails they are gone. They also block more lessons: 1-01 and 1-04 need one object outlined, and 2-09 needs copies without edit lines, and those branches may already have both. `git push origin lesson-2-07 lesson-1-02 lesson-1-03 lesson-2-10 lesson-3-01 minimal-lesson`
- [ ] **Install the new extension** (0.2.0) from the Extension page after the deploy. Remove 0.1.0 first
- [ ] **Pass one lesson on the live site:** Check my work in Blender, then Send to site. It closes Phase 1
- [ ] **Try lesson 2-08 (array) in a real Blender window.** The numbers, menus and results are proven in Blender without a window. These were written without seeing them on screen: the blue wrench, the three Offset fields X, Y and Z, the small screen icon and arrow on the panel, and that the manual link opens the right page
- [ ] **Try the project 2-11 (fire brazier) by hand** as well. Every key and number was run in Blender without a window, and nobody has followed it with a mouse
- [ ] **Choose a licence** (R-17). The add-on says GPL-3.0-or-later, but neither the repo nor the zip has a licence text
- [ ] **Try a real phone, Safari, Firefox and a screen reader**, and the hand checks further down
- [ ] Decide: lock a level until the one before is passed (S-5)? Accept a Diffuse BSDF in 3-01? Number the parts from 1 on every step? List Blender Stack Exchange?
- [ ] Optional: replace the Vercel token saved in the cloud environment. Vercel rejects it (403, invalid token). Only needed if a session should read deployments

## Waiting on the branch

Done on `claude/sweet-heisenberg-ubrtwx`, live after the merge:

- [x] Lesson 2-08, Array: stone stairs. Three new rules: `copy_count`, `copies_level`, `copies_apart`
- [x] Project 2-11, a fire brazier, which closes level 2. Two new rules: `faces_outward`, `no_doubled_vertices`
- [x] GitHub runs the tests on every push, with 20 checks in a real browser. The Blender tests still have to be run by hand
- [x] The result page says when the installed extension is older than the one on the site
- [x] Review page: the cards of passed lessons, when they are due
- [x] Save progress to a file and open it on another device
- [x] Tick a lesson off on the phone when Blender runs on the PC
- [x] The phone's screen stays on during a step
- [x] The model turns with the arrow keys, and by a drag that starts on a number
- [x] Extension 0.2.0, built with the live address
- [x] All the bugs of the lesson screen and the select loops check listed in `docs/STATUS.md`

## Phases

### Phase 0: Setup

- [x] Create the repo with `.gitignore`, `README.md`, `CHECKLIST.md`, `ARCHITECTURE.md` and `AI_ACTIVITY.md`
- [ ] Install Blender 5.2 LTS (5.3.1 is installed on the build PC)
- [x] Done when: an empty site is live on Vercel

### Phase 1: One lesson, end to end

- [x] Lesson `2-03-extrude` source file
- [x] Sync script that copies lessons into the site and the extension
- [x] Solution script, model stages and starter file for `2-03-extrude`
- [x] Lesson page
- [x] 3D viewer
- [x] Extension panel
- [x] 5 rules: `object_exists`, `scale_applied`, `no_ngons`, `ground_contacts`, `top_coverage`
- [x] Result link
- [x] Done when: a three-legged bench fails with a useful hint
- [x] Done when: a correct bench passes, and the table from the steps does not
- [ ] Done when: the live site ticks the lesson off

### Lesson screen

- [x] The model looks as it does in Blender, and tapping a part plays how it is made (from `docs/design/blearn-ui-designs.pdf`)
- [x] One screen per step: the model, what to do now, Back and Next. It replaced the tool column, the tabs, the timeline, the sheet, the round menu and the before and after view of those designs
- [ ] Try the minimal lesson screen on a real phone, also in Safari

### Deploying

The site is live at https://web-kappa-ashen-47.vercel.app.

- [x] Create the Vercel project with root directory `web/` and deploy it
- [x] Put `https://web-kappa-ashen-47.vercel.app` in `blearn.config.json`
- [x] Run `npm run build:extension` and see no warning about localhost
- [ ] Merge to `main`, so that Vercel deploys the new zip

## Check by hand in Blender 5.2

Not proven yet:

- R-10, background mode only: on 2026-12-24 Blender 5.2.6 LTS validated the zip built at commit 55e7e2a and installed it into a throwaway profile. Load starter file and Check ran there: Load starter file warned about the default cube, and Check reported 0 of 5 on the untouched slab. Send to site was registered but not pressed. The extension tests (73) and the solution script also pass on 5.2.6, from the source files. The zip is still built with 5.3.1.
- No person has looked at the panel in a real Blender window.
- The site has not been tried on a real phone, or in Safari or Firefox.

In a real Blender 5.2 window:

- [ ] New file, press Load starter file: a warning names the cube. Is the slab hidden by the cube? Click where it should be: is Cube selected?
- [ ] Delete the cube: the slab is visible and floats above the grid
- [ ] Vertex, edge and face buttons sit beside the mode selector
- [ ] Dragging the axis gizmo at the top right shows the underside, with the sidebar open
- [ ] Shift + click highlights the four corner squares
- [ ] E, 0.7, Enter: legs go down to the grid
- [ ] E then right-click, then Ctrl + Z once: the Statistics overlay goes back to 30 faces, squares still selected
- [ ] F2: typing replaces the old name, Enter closes the box
- [ ] The table from the steps, renamed Bench: Check fails only the backrest check
- [ ] The exercise: select the three top faces along one long edge, E, 0.6, Enter: the backrest goes up. Rename to Bench: Check shows all five checks passing
- [ ] Preferences > Get Extensions: the down arrow at the top right contains "Install from Disk..."; after installing, the Blearn tab appears
- [ ] The lesson's Blender Manual link opens in a browser
- [ ] Lessons 2-04 (inset) and 2-05 (loop cut): follow every step with the keys and the mouse, then build the exercise: Check shows all checks passing. Nobody has tried either by hand

## Bugs

Open. The ids match `docs/reports/2026-12-24/`.

- Q-10: Send to site sends the last Check, even if the scene changed since. By plan.
- Q-11, R-9: a leftover bench named Bench passes for a new one. The lesson warns about it, but the checker can't tell them apart.
- Q-15, in part: the bottom nav can cover a focused control on the pages that have it.
- Q-16: the mouse wheel over the viewer zooms instead of scrolling the page. Normal for a 3D viewer.
- Q-18: at 200% zoom little text is visible under the model. It scrolls, and Back and Next stay in view.
- R-13: scale inherited from a scaled parent passes. Harmless here; decide before the export lessons.
- R-17: no licence text. See "Needs you".
- The viewer does not free textures. Needed once models have textures.
- `PLAN.md` still describes the exercise as a table with four rules, and the improvements plan in `docs/superpowers/plans/` still gives the backrest limit as 25%. The lesson uses a bench, five rules and a 20% limit.

Fixed on 2026-12-24: Q-6 and R-2 (zip opened localhost), Q-13 (404), Q-14 (no JavaScript), Q-15 (arrow keys), X-3 (lost graphics), X-5 (the zip's own hash), and the small gaps from the task reviews that are no longer listed.

## Suggestions

From `docs/reports/2026-12-24/suggestions-report.md`. Effort: S is under an hour, M is half a day, L is days.

Done:

- S-1: "Your turn" is a bench, and the table from the steps fails its checks
- S-3, done another way: each hotspot lists the models it is true for, and a web test asserts that every step has a part to tap
- S-4, in part: Back and Next buttons, and the lesson remembers the step
- S-7: a part shows its actions one at a time, then the reason
- S-8: the start of a lesson says what is needed on the PC, and the extension page says to open it there
- S-17: the Table top part says the slab's cuts were made for the learner
- S-18: every step shows the model from its own side, and a button resets the view
- S-6: the parts that are selected turn orange
- S-10: tapping a part plays how it is made, and arriving on a step plays what it changes
- S-2: a pass on the PC can be ticked off on the phone
- S-4: the screen stays on during a step
- S-13: `npm run solutions` runs every script, or only some: `npm run solutions -- 2-08`
- S-14: each review card has an id
- S-9: a rule for doubled vertices, used by the project 2-11

Do these first:

- S-5 (S): make "I learned it" a gate, so the next lesson can't start before the owner has passed this one

The rest, ranked:

- S-11 (M): allow a cropped Blender screenshot on a step
- S-12 (M): let the extension read lessons from a folder, with a Reload button
- S-15 (S): change the order of Phase 2: review page, backup, Level 1 lessons, then the map
- S-16 (S): replace two review cards and limit a lesson to 5

New, from the work of 2026-12-24, most useful first:

- N-1 (S): in the GitHub settings, protect `main` so that it only takes a merge when the Test workflow passes. The workflow alone reports a problem and does not stop a deploy
- N-2 (M): run the Blender tests on GitHub too, with the `bpy` package from PyPI. All of them pass that way in the cloud session
- N-3 (M): lesson 1-01, looking around the viewport. Every later lesson expects it. Idea: three crates, and only one has a hollow in its underside. Find it by turning the view, and rename it. The rule `sunken_panels` can check that already
- N-4 (S): use `faces_outward` and `no_doubled_vertices` in 2-03 to 2-05 as well. It changes the number of checks, so do it together with a new extension version
- N-5 (S): show the outdated notice in the Blender panel too. It works offline now, so that needs a request to the site, and Blender wants the owner to declare that in the manifest
- N-6 (S): show how many lessons are ready next to each level on the home page, so that an empty level 1 does not look broken to a new visitor. Better still, finish level 1 first
