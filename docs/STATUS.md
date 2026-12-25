# Blearn status

What is done and what is left. Updated 2026-12-25.

## On main

- [x] Site: home, lesson list with all eight levels, extension page
- [x] Minimal lesson screen: one screen per step, and a tapped number plays how that part is made
- [x] Free resources page
- [x] Blender extension that checks an exercise offline, with its download
- [x] Lesson 2-01, Edit Mode
- [x] Lesson 2-02, select loops
- [x] Lesson 2-03, extrude
- [x] Lesson 2-04, inset
- [x] Lesson 2-05, loop cut
- [x] Lesson 2-06, bevel
- [x] The viewer shows selected vertices, edges and faces and the select mode
- [x] Checked on Blender 5.2 LTS and 5.3: every solution script and 215 extension tests pass
- [x] Lessons 1-02, 1-03, 2-07, 2-10 and 3-01, pushed on 2026-12-25
- [x] Viewer: what a modifier makes is drawn as a copy; a stage's material; the outline round selected objects

## On branch `blender-look`, not on main yet

Merged and tested together on 2026-12-25: 61 root tests, 699 web tests and 655 extension tests on Blender 5.2.6 pass, every solution script passes, lint and the type check are clean, and the production build passes with all twenty lessons. Not pushed.

Lessons (20 in all now; levels 1 and 2 are complete):

- [x] Lesson 1-01, look around the 3D viewport, 22 steps
- [x] Lesson 1-04, collections and the Outliner, 23 steps
- [x] Lesson 1-05, saving and versions, 22 steps
- [x] Lesson 1-06, the level 1 project: a stack of crates and barrels, 18 checks
- [x] Lesson 2-08, the Array modifier, 19 steps
- [x] Lesson 2-09, the Subdivision Surface modifier, 16 steps
- [x] Lesson 2-11, the level 2 project: a fire brazier, 14 steps, 15 checks
- [x] Lesson 3-02, material slots, 31 steps
- [x] Lesson 3-03, seams and UV unwrap, 31 steps

Viewer:

- [x] A step can look straight at the front, the right side or the top
- [x] A step or a part can bring the camera close to some faces (`closeup`; used in 2-07 and 1-02, where the model was too small)
- [x] The learner's mesh as lines over the smooth surface a modifier makes of it, and smooth shading (`cage`, `smooth`; used by 2-09)
- [x] Seams in red, and a model that folds open into its UV map (`seams`, `between`; used by 3-03)
- [x] The crates of lesson 1-02 are blue, red and yellow

Lesson screen:

- [x] Dragging a part's line to its end no longer gets stuck (it did for 13 parts); a test drags every part of every lesson
- [x] A tapped part without an animation turns lighter, not orange
- [x] The last picture of a part's animation stays until the part is closed
- [x] No "Watch again" on a step where nothing in the picture changes; a test checks every step of every lesson
- [x] A double tap on Next or Back moves one screen, and a held Enter too
- [x] Going Back to a step that only changes the view no longer cuts to the earlier view
- [x] Lessons 2-10 and 3-01 no longer tell the learner to load the starter a second time on "Your turn" (`exerciseContinues`)
- [x] The review screen no longer promises a review deck
- [x] The opened hint gets the keyboard focus; the 404 page has a title

Text and checkers:

- [x] The whole-project review was run on 2026-12-25 and its findings fixed, except the slow pattern shader
- [x] Words are taught before they are used; Ctrl + Z is first taught in 1-02; "color" is spelled as Blender spells it
- [x] One wording for an object that is not a mesh; hints that did not help in 3-01 and 1-03 are rewritten
- [x] `stands_free` no longer fails for an open room corner or a ring round a crate
- [x] `npm run solutions` runs every solution script it finds, so a new lesson needs no change in `package.json`

## Known bugs

Lesson screen and viewer:

- [ ] On a small phone the number marks cover part of a small model. Worst in 1-01 (six marks), 2-08, 1-06, 2-01 and 2-10. Needs a decision: numbers beside the model, or a larger model on phones
- [ ] At 360x640 with very large text (24 px) the longest action text does not fit under the picture
- [ ] A part whose animation ends in a shape of its own shows no numbers at the end (for example "Crate pulled closer" in 1-02)
- [ ] A tapped red crate looks pink while its part is open
- [ ] Lesson 3-01 is very slow without a graphics card (about 20 s to arrive on step 12, over 40 s for the "Metallic" part in software rendering). Never measured on a real phone; needs WebGL2
- [ ] Lesson 3-01, not confirmed: the wood pattern is probably sampled from the wrong place, because the paint's box is in world coordinates and the shape in local ones
- [ ] In a model of several objects, Edit Mode draws points and lines on every object; Blender draws them only on the edited one
- [ ] An object can be only one group of faces, so the crate of 3-02 (four groups) has no outline in Object Mode, and 2-08 leaves the drum out of its pictures
- [ ] The viewer cannot zoom, pan or show an orthographic view, so 1-01 teaches those in text only; it has no picture of the Outliner (1-04) or of the test image on a UV map (3-03)
- [ ] 2-08: ticking Merge and applying the modifier show no change in the picture; 2-11 step 11: the rim hides the bowl floor (a top view would fix it, and the viewer has one now)
- [ ] 3-03: while the crate folds, a side facing away shows only its outline, and at step 25 the small island slides over the large one
- [ ] Time limits in tests and solution scripts (5 s) fail when the PC is busy; they pass when run alone

Checkers, wrong results that still pass:

- [ ] Select loops: a narrowed ring moved sideways; the lines above and below widened instead; a ring twisted 60 or 90 degrees; a ring with its faces deleted; a thin oval
- [ ] Shader nodes: Alpha 0; strong emission; Wave Scale 0.01; two colors that are not wood colors
- [ ] Clean topology: a smaller copy of the bowl left inside the mesh
- [ ] Move, rotate, scale: a tilt under half a degree; a gap up to 2 cm; the yellow crate hidden
- [ ] Level 1 project: an Array modifier on a crate (it adds crates); faces turned inward; a parented crate; nothing checks that the file was saved
- [ ] Saving: a cylinder saved into `stack.blend` before it was named; any file name that starts with "stack"
- [ ] Collections: an object also linked into a collection outside the scene; an object with "Disable in Viewports" on
- [ ] Material slots: orange "wood", Alpha 0, emission, a hidden hammer (read from the rules, not tested)
- [ ] Look around: a lucky guess of the box (1 in 4)

Checkers, right results that fail:

- [ ] Clean topology, material slots and the brazier check: a model rotated in Object Mode and then given Apply > Rotation fails
- [ ] Move, rotate, scale: for a crate scaled by a negative number, only the last sentence of the hint helps
- [ ] Add objects: with the two names swapped, one extra message says "Barrel.001 does not belong here"
- [ ] UV unwrap: Smart UV Project fails on purpose, and the lesson says so

Code:

- [ ] Lesson 1-04 and the level 1 project each have their own rules for the same three jobs (`objects_exist` and `objects_named`, `collection_holds` and `sorted_into`, `collections_shown` and `all_shown`); `_listed` is defined twice in `rules.py`
- [ ] `useDeck.ts`, and `isDue` and `formatGap` in `srs.ts`, are used by no page
- [ ] The site's extension page says "small down arrow at the top right"; Get Extensions has two, and the right one is after "Repositories"

Other:

- [ ] Resources page: three links were never opened by a person (Blender download, Blender demo files, Kenney); Blender Stack Exchange is not listed
- [ ] No manual link was ever opened: `docs.blender.org` refuses automated fetches

## To do

Viewer:

- [ ] A small node diagram per step (needed by the shader nodes lesson; the owner decides on a "Model | Nodes" switch first)
- [ ] An object made of several groups of faces
- [ ] Red for faces that look inwards (wished for by clean topology)
- [ ] Real rotation between two stages: a turn of 90 degrees or more shrinks the object on the way

Lessons:

- [ ] Level 3: image textures, texture painting, baking, the level project
- [ ] Levels 4 to 8 (the viewer cannot show lights, sculpting, rigs or animation yet; 2-09 and 3-03 show it can be extended one lesson at a time)
- [ ] After 2-08 and 2-09: the brazier project could offer bars made with an Array, and point its face limit to the Subdivision lesson

Checks nobody has done:

- [ ] A person follows each lesson by hand in a real Blender window; see "Check by hand" below
- [ ] A real phone, Safari, Firefox and a screen reader
- [ ] A second review, of the nine new lessons and of how the merged viewer features work together in a browser. Each lesson was walked in a browser on its own branch only

For the owner to decide:

- [ ] Push `blender-look` to main
- [ ] A licence (GPL-3.0-or-later was recommended)
- [ ] Deploy the site, then put its address in `blearn.config.json` and build the extension again (the zip opens `http://localhost:3000` until then)
- [ ] Should a level stay locked until the one before is passed? (all are open now)
- [ ] Should a Diffuse BSDF pass the shader nodes and material slots exercises? (it does now)
- [ ] Should parts be numbered from 1 on every step? (they keep one number through the lesson now)
- [ ] Numbers beside the model on phones, or a larger model?
- [ ] A "Model | Nodes" switch on the picture for the shader nodes lesson?
- [ ] Add Blender Stack Exchange to the resources after looking at it

## Check by hand in a Blender 5.2 window

Background mode cannot show these. Each takes a few minutes.

Lesson 1-02, move, rotate and scale:

- [ ] Clicking beside the welcome picture closes it; the cube can then be clicked and deleted
- [ ] Load starter file: three crates, all outlined, the blue one lighter
- [ ] R, Z, 30, Enter shows Rotation Z as 30° and the crate stays flat
- [ ] Typing -2 and 0.5 during G and S works as written
- [ ] One click in the middle of Location Y lets you type; -1.5 and Enter moves the red crate
- [ ] Move tool: three arrows on the red crate; the green one slides along Y only
- [ ] Select Box is the top toolbar button in a new file
- [ ] File > New > General shows "Don't Save" and closes the sidebar
- [ ] The orange origin dot is visible under the small crate
- [ ] The exercise done by the third hint gives 12 of 12

Lesson 1-03, add objects:

- [ ] Step 3: what the cylinder inside the cube looks like, and whether its outline shows through the cube
- [ ] Step 4: the Add Cylinder panel is open, and the field reads "Location X"
- [ ] Steps 5 to 7: a double click on a number selects it all, so typing replaces it
- [ ] Step 8: F2 with the mouse over the panel in the corner
- [ ] Step 9: Shift + D with the mouse over that panel does nothing
- [ ] Step 10: the copy is partly behind the cube in the default view
- [ ] Step 11: after the rename in the Outliner the copy is still selected
- [ ] Step 13: the box says "Delete selected objects?" with a Delete button
- [ ] Mistakes: F9 opens the settings; Esc closes the delete box; one Ctrl + Z removes a copy
- [ ] Your turn: File > New asks "Save changes before closing?" with Don't Save

Lesson 2-10, clean topology:

- [ ] Step 1: both models appear, both selected, the bowl to the right of the stand
- [ ] Step 3: Numpad . frames the stand without turning the view
- [ ] Step 10: M opens "Merge" with By Distance last; the status bar says "Removed 6 vertices"
- [ ] Steps 12 and 13: the arrow right of the two circles opens "Viewport Overlays"; with Face Orientation on, two faces are red and the good faces are not blue
- [ ] Step 15: no red left after A, Shift + N
- [ ] Steps 18 and 19: the "Select Faces by Sides" panel; Greater Than leaves only the top
- [ ] Steps 21 to 23: the leftmost and rightmost corners are easy to pick, and J cuts the top
- [ ] What the M menu in Object Mode is called (the text says "a menu about collections")
- [ ] The exercise by the last hint gives 8 of 8, and the long hints are readable in the panel

Lesson 3-01, shader nodes:

- [ ] The colour picker has a Hex field as the steps describe
- [ ] The Color Ramp shows the stop number, "Pos", the colour field below it, and a + button
- [ ] The small dot beside Base Color in the Material tab opens a node list
- [ ] A node dropped on a wire lights it up and lands with Factor in and Color out
- [ ] Double-clicking the name in the material slot list renames it
- [ ] How Material Preview really looks at each step

Lesson 1-01, look around:

- [ ] The splash closes on a click beside it; the Blearn tab is visible and 1-01 is preselected
- [ ] Dragging the gizmo orbits; clicking the red X ball gives the Right view; "Front Orthographic" shows at the top left
- [ ] A drag orbit returns from orthographic to perspective; wheel directions; touchpad gestures
- [ ] The Install from Disk dialog; the white cross is visible in Solid shading; Quad View makes the check say so

Lesson 1-04, collections:

- [ ] The M menu: title "Move to Collection", New Collection, the Name field and the "Create" button
- [ ] Dragging a name onto a collection moves it; onto an object parents it
- [ ] The eye and the tick box, and their order at the right end of the line
- [ ] Right-click on a collection > Select Objects; whether the red barrel stays selected after the drag (step 15 assumes it does)

Lesson 1-05, saving. The first point decides whether the exercise can pass at all:

- [ ] After Ctrl + S, pressing N, the Blearn tab and Check my work gives "Every change is saved"
- [ ] The title bar: "(Unsaved)", then the file name, then the star on a change
- [ ] Blender File View: the name field shows `untitled.blend`; whether Enter alone saves; the field turns red for an existing name
- [ ] The funnel's tick box shows `.blend1` files; Quit shows Save / Don't Save / Cancel
- [ ] Recover > Last Session brings the third crate back after Don't Save
- [ ] The exercise by the third hint gives 8 of 8

Lesson 1-06, the level 1 project:

- [ ] S 0.75 on the grey cube; Shift + D then Enter; typing in the Item tab; the M > New Collection box
- [ ] How the longer hints fit in the narrow panel; the pile built from the third hint gives 18 of 18

Lesson 2-08, array:

- [ ] Add Modifier > Generate > Array adds the modifier in one click, with the panel as described (5.2 has a new Array and "Array (Legacy)")
- [ ] The Offset Method buttons and the Shape field; the Merge tick box on the closed panel title
- [ ] Ctrl + A applies with the mouse over the panel; Home frames the fence
- [ ] The Check button on a column built by hand

Lesson 2-09, subdivision:

- [ ] The Modifiers tab is a wrench; the panel shows "Levels Viewport" with "Render" under it
- [ ] Ctrl + 1 and Ctrl + 2 work only with the mouse over the viewport
- [ ] The loop cut preview is yellow and follows the mouse; a right click leaves the cut in the middle
- [ ] X over a modifier panel removes it; the cage shows as lines round the smooth shape in Edit Mode

Lesson 2-11, the level 2 project:

- [ ] The Add Cylinder panel fields; Alt + Click and Shift + Alt + Click on the loops; picking corners for J inside the bowl
- [ ] The whole plan done by hand gives 15 of 15

Lesson 3-02, material slots:

- [ ] Whether clicking a face changes the chosen row in the slot list (step 18 says so; unproved)
- [ ] The number beside the material name and the ball icon; Alt + Click on the short upright line of a band
- [ ] The hammer done by the last hint

Lesson 3-03, UV unwrap:

- [ ] Clicking UV Editing switches to Edit Mode; the stretch overlay is where the text says and all faces turn blue
- [ ] The dot beside Base Color leads to Image Texture, then New, and the button reads "New Image"
- [ ] The squares of the Color Grid look right in Material Preview

Lesson 2-07, mirror, and lessons 2-01 to 2-06: see the lists in `CHECKLIST.md`.
