# Checklist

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

The site is live at https://web-kappa-ashen-47.vercel.app. On 2026-12-24 it served the home page, the resources page and the same zip as `main`. The zip there still opens localhost, so Send to site only works on the build PC until the rest is done. It needs Blender, so do it on the build PC, in one commit.

- [x] Create the Vercel project with root directory `web/` and deploy it
- [ ] Put `https://web-kappa-ashen-47.vercel.app` in `blearn.config.json`
- [ ] Run `npm run build:extension` and see no warning about localhost
- [ ] Commit the new zip and its file list, then deploy again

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

Reported on 2026-12-24 and not fixed. The ids match `docs/reports/2026-12-24/`.

- Q-6, R-2: the zip still opens `http://localhost:3000`. The site is deployed, but the zip has not been built with its address; see Deploying. The build now warns.
- Q-10: Send to site sends the last Check, even if the scene changed since. By plan.
- Q-11, R-9: a leftover bench named Bench passes for a new one. The lesson now warns about it, but the checker can't tell them apart.
- Q-13: the first request for an unknown lesson returns HTTP 200 instead of 404. Next.js behaviour. The page itself is fixed.
- Q-14: without JavaScript the lesson page stays on "Loading the lesson…". Needs a change to how the page is rendered.
- Q-15: the model can't be turned from the keyboard, and the bottom nav can cover a focused control on the pages that have it. The rest is fixed.
- Q-16: the mouse wheel over the viewer zooms instead of scrolling the page. Normal for a 3D viewer.
- Q-18: at 200% zoom little text is visible under the model. It scrolls, and Back and Next stay in view.
- X-3: after four lost WebGL contexts the viewer stops until the page is reloaded, even if each recovery worked. On a graphics card shared with Blender over a long session, "This device can't show the 3D model" can be wrong. Count only losses that come close together, or offer Try again.
- X-5: `sync:check` compares the files inside the zip with a saved list, but not the zip's own bytes. Committing the new list without the new zip passes. Store the zip's SHA-256 in the list as well.
- R-13: scale inherited from a scaled parent passes. Harmless here; decide before the export lessons.
- R-17: the add-on declares GPL-3.0-or-later, but the repo and the zip hold no licence text. The owner should choose the licence for the whole repo before sharing it.

Small gaps left from the task reviews:

- The result-link vector test in Node does not re-encode the payload. The Python test does.
- The sync does not fail when a lesson names a missing `.blend`. Add it before Phase 2.
- The test that checks leave the scene alone does not compare edges or edge and face selection, and there is no test with a Curve.
- The solution script deletes the old files before it builds.
- The panel has no message for an empty lesson list, and a damaged `starter.blend` gives a raw error.
- The verdict on `/r` is not announced to screen readers.
- The viewer can leak if it fails halfway through starting, and does not free textures. Needed once models have textures.
- A drag that starts on a dot does not turn the model.
- A flat table whose faces point the wrong way passes the backrest check. It belongs in a separate rule for flipped faces.
- No automated test covers the lesson screen in a browser. The browser scripts used for those checks are not in the repo.
- The extension is still version 0.1.0 although its checks changed from four to five. Raise the version before the first public release.
- `PLAN.md` still describes the exercise as a table with four rules, and the improvements plan in `docs/superpowers/plans/` still gives the backrest limit as 25%. The lesson uses a bench, five rules and a 20% limit.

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

Do these first:

- S-2 (S): let a pass on the PC be ticked off on the phone
- S-4 (S): the rest of hands-busy mode, a phone screen that stays on during a step
- S-5 (S): make "I learned it" a gate, so the next lesson can't start before the owner has passed this one

The rest, ranked:

- S-9 (M): add a rule for doubled vertices
- S-11 (M): allow a cropped Blender screenshot on a step
- S-12 (M): let the extension read lessons from a folder, with a Reload button
- S-13 (M): make `npm run solutions` run every script, or one by id
- S-14 (S): give each review card an id instead of using its position
- S-15 (S): change the order of Phase 2: review page, backup, Level 1 lessons, then the map
- S-16 (S): replace two review cards and limit a lesson to 5
