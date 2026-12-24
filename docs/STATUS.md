# Blearn status

What is done and what is left. Updated 2026-12-25.

## On main

- [x] Site: home, lesson list with all eight levels, lesson page with the 3D model and tappable parts, extension page
- [x] Blender extension that checks an exercise offline, with its download
- [x] Lesson 2-01, Edit Mode
- [x] Lesson 2-03, extrude
- [x] Lesson 2-04, inset
- [x] Lesson 2-05, loop cut
- [x] Lesson 2-06, bevel
- [x] The viewer shows selected vertices, edges and faces and the select mode
- [x] Checked on Blender 5.2 LTS and 5.3: every solution script and 174 extension tests pass

## Built, not on main yet

- [ ] Minimal lesson screen, one screen per step (branch `minimal-lesson`): part 1 is reviewed, part 2 is being built
- [ ] Free resources page (branch `resources`): built, waits for the minimal lesson screen; three links must be opened by hand (Blender download, Blender demo files, Kenney)
- [ ] Lesson 2-02, select loops (branch `lesson-2-02`): reviewed and approved; has 17 steps, so it waits for the minimal lesson screen
- [ ] Lesson 2-07, mirror (branch `lesson-2-07`): reviewed and approved; needs the viewer to draw the mirrored half as a copy

## Written, not reviewed

- [ ] Lesson 1-02, move, rotate and scale (branch `lesson-1-02`)
- [ ] Lesson 1-03, add objects (branch `lesson-1-03`)
- [ ] Lesson 2-10, clean topology (branch `lesson-2-10`)
- [ ] Lesson 3-01, colour and texture with shader nodes (branch `lesson-3-01`): the picture is still grey

## To do

Viewer:

- [ ] Draw the parts a modifier makes as a copy, without edit lines (needed by mirror, array and subdivision)
- [ ] In Object Mode, outline one object and not the whole model (needed by the level 1 lessons)
- [ ] A colour per part and a small node diagram per step (needed by the shader nodes lesson)
- [ ] Red for faces that look inwards (wished for by clean topology)

Lessons:

- [ ] Review the four unreviewed lessons against Blender, fix them, merge them
- [ ] Level 1: 1-01 look around the viewport, 1-04 collections, 1-05 saving
- [ ] Level 2: 2-08 array, 2-09 subdivision, the level project (fire brazier)
- [ ] Level 3: 3-02 material slots, then UV unwrap, image textures, texture painting, baking
- [ ] Levels 4 to 8

Checks nobody has done:

- [ ] A person follows each lesson by hand in a real Blender window (the lesson reports list what to try)
- [ ] A real phone, Safari, Firefox and a screen reader
- [ ] One whole-project review of the redesign and the minimal lesson screen

For the owner to decide:

- [ ] A licence (GPL-3.0-or-later was recommended)
- [ ] Deploy the site, then put its address in `blearn.config.json` and build the extension again
- [ ] Should a level stay locked until the one before is passed? (all are open now)
- [ ] Should a Diffuse BSDF pass the shader nodes exercise? (it does now)
- [ ] Should parts be numbered from 1 on every step? (they keep one number through the lesson now)
- [ ] Add Blender Stack Exchange to the resources after looking at it
