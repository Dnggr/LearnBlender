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

## On branch `blender-look`, not on main yet

Merged and tested together on 2026-12-25: 54 root tests, 469 web tests and 371 extension tests on Blender 5.2.6 pass, and every solution script passes. Not pushed.

- [x] Lesson 1-02, move, rotate and scale: reviewed against Blender and fixed, 20 steps
- [x] Lesson 1-03, add, copy, delete and name objects: reviewed against Blender and fixed, 15 steps
- [x] Lesson 2-07, mirror
- [x] Lesson 2-10, clean topology: reviewed against Blender and fixed, 25 steps
- [x] Lesson 3-01, colour and texture with shader nodes: reviewed against Blender and fixed, 33 steps
- [x] Viewer: what a modifier makes is drawn as a copy, without edit lines (used by mirror; ready for array and subdivision)
- [x] Viewer: the picture shows a stage's material: its colour, a Noise or Wave Texture, a Color Ramp with two stops, and metal against dull (used by 3-01)
- [x] Viewer: in Object Mode the outline is round the selected objects, lighter round the active one (used by 1-02 and 1-03)
- [x] Lesson screen: dragging a part's line to its end, or pressing End, shows "Watch again", "Why it works" and "Go to step N"
- [x] Lesson screen: a double tap on Next on "Your turn" stays in the lesson
- [x] Lesson screen: numbers are hidden from the keyboard while an animation plays
- [x] Lesson screen: the line "Tap a number…" appears with the numbers, and the text no longer jumps
- [x] Lesson screen: the camera moves on from the learner's angle when a step changes the view
- [x] Select loops lesson: a ring scaled by a negative number, or squeezed flat, fails; the messages say to press Ctrl + Z until the line is as wide as before

## Known bugs

Lesson screen:

- [ ] On a small phone the number marks still cover part of a small model. The marks are smaller now (28 px), but three on a small block hide about a third of it. Worst in lessons 2-01 (steps 3 and 4), 2-07 (steps 4 to 10), 1-02 (steps 12 to 20) and 2-10 (the red faces). Needs a decision: numbers beside the model, or a larger model on phones
- [ ] At 360x640 with very large text (24 px) the longest action text does not fit under the picture. Needs a decision: a smaller picture on phones while a part plays
- [ ] A double tap on any other Next skips a screen, and holding Enter runs through all screens
- [ ] Going Back to a step whose change is only the view cuts to the earlier view first
- [ ] With reduced motion the camera still jumps between steps
- [ ] A part without an animation fills its object orange while the outline is on another object (1-02, 1-03)
- [ ] When a part's animation ends, the outline goes back to the step's selection, which can be another object than the part's (1-02)
- [ ] Lessons 3-01 and 2-07: some steps offer "Watch again" although nothing in the picture changes
- [ ] Shader nodes lesson: the change from step 11 to 12 (Roughness 0.2) is hard to see in the picture; the colours are not those of Blender's Material Preview, because the viewer has no surroundings to mirror
- [ ] The pattern shader was only tried in headless Chrome: no real phone, no frame-rate measurement, and it needs WebGL2
- [ ] In a model of several objects, Edit Mode draws points and lines on every object; Blender draws them only on the edited one

Checkers, wrong results that still pass:

- [ ] Select loops: a narrowed ring moved sideways; the lines above and below widened instead; a ring twisted 60 or 90 degrees; a ring with its faces deleted; a ring flattened to a thin oval
- [ ] Shader nodes: Alpha 0; strong emission; Wave Scale 0.01; two colours that are not wood colours; a hidden crate
- [ ] Clean topology: a smaller copy of the bowl left inside the mesh
- [ ] Move, rotate, scale: a tilt under half a degree; a gap up to 2 cm; the yellow crate hidden

Checkers, right results that fail or hints that do not help:

- [ ] Clean topology: a bowl rotated in Object Mode and then given Apply > Rotation fails with "start again"
- [ ] Move, rotate, scale: for a crate scaled by a negative number, only the last sentence of the hint ("start again in a new file") helps
- [ ] Add objects: with the two names swapped, one extra message says "Barrel.001 does not belong here"

Other:

- [ ] Resources page: three links were never opened by a person (Blender download, Blender demo files, Kenney); Blender Stack Exchange is not listed
- [ ] The whole-project review was not run

## To do

Viewer:

- [ ] A small node diagram per step (needed by the shader nodes lesson; the design needs a "Model | Nodes" switch, so the owner decides first)
- [ ] Colours for the crates of lesson 1-02 (blue, red, yellow), so its text need not say the picture is grey
- [ ] Red for faces that look inwards (wished for by clean topology; needs a `flipped` list per shape and a Face Orientation flag per step)
- [ ] Real rotation between two stages: a turn of 90 degrees or more shrinks the object on the way

Lessons:

- [ ] Level 1: 1-01 look around the viewport, 1-04 collections, 1-05 saving
- [ ] Level 2: 2-08 array, 2-09 subdivision, the level project (fire brazier)
- [ ] Level 3: 3-02 material slots, then UV unwrap, image textures, texture painting, baking
- [ ] Levels 4 to 8

Checks nobody has done:

- [ ] A person follows each lesson by hand in a real Blender window. The new lessons each have a short list of what only a person can see; see "Check by hand" below
- [ ] A real phone, Safari, Firefox and a screen reader
- [ ] A production build of `blender-look`
- [ ] One whole-project review of the redesign, the minimal lesson screen and the new lessons

For the owner to decide:

- [ ] Push `blender-look` to main
- [ ] A licence (GPL-3.0-or-later was recommended)
- [ ] Deploy the site, then put its address in `blearn.config.json` and build the extension again
- [ ] Should a level stay locked until the one before is passed? (all are open now)
- [ ] Should a Diffuse BSDF pass the shader nodes exercise? (it does now. Passing is kind to a learner who explored, but then "not a metal" and "dull" pass without Metallic or Roughness ever being set. Failing needs one sentence in the lesson on why Principled BSDF)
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

Lesson 2-07, mirror, and lessons 2-01 to 2-06: see the lists in `CHECKLIST.md`.
