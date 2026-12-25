# Blearn status

What is done and what is left. Updated 2026-12-24. What the owner has to do is at the top of [CHECKLIST.md](../CHECKLIST.md).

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

## On branch `claude/sweet-heisenberg-ubrtwx`, ready to merge

- [x] Lesson 2-08, array
- [x] Project 2-11, a fire brazier
- [x] Tests on GitHub on every push, with 20 browser checks
- [x] Review page, progress backup, ticking a lesson off on the phone
- [x] The bugs of the lesson screen that were listed here, and the pinched pillar that passed the select loops check
- [x] Extension 0.2.0, built with the live address
- [x] Checked on Blender 5.2.6 and 5.3.1: 235 extension tests pass. Every solution script passes on 5.2.6

## Known bugs

- [ ] Resources page: three links were never opened by a person (Blender download, Blender demo files, Kenney); Blender Stack Exchange is not listed
- [ ] The second review of the lesson screen's last part did not finish, and the whole-project review was not run
- [ ] The smaller ones are in [CHECKLIST.md](../CHECKLIST.md)

## Built, not on main yet (branch on the owner's PC only)

- [ ] Lesson 2-07, mirror (branch `lesson-2-07`): reviewed and approved; needs the viewer to draw the mirrored half as a copy

## Written, not reviewed (branches on the owner's PC only)

- [ ] Lesson 1-02, move, rotate and scale (branch `lesson-1-02`)
- [ ] Lesson 1-03, add objects (branch `lesson-1-03`)
- [ ] Lesson 2-10, clean topology (branch `lesson-2-10`)
- [ ] Lesson 3-01, colour and texture with shader nodes (branch `lesson-3-01`): the picture is still grey

## To do

Viewer:

- [ ] Draw the parts a modifier makes as a copy, without edit lines (needed by mirror and subdivision; array manages without)
- [ ] In Object Mode, outline one object and not the whole model (needed by the level 1 lessons)
- [ ] A colour per part and a small node diagram per step (needed by the shader nodes lesson)
- [ ] Red for faces that look inwards (wished for by clean topology)

Lessons:

- [ ] Review the four unreviewed lessons against Blender, fix them, merge them
- [ ] Level 1: 1-01 look around the viewport, 1-04 collections, 1-05 saving
- [ ] Level 2: 2-09 subdivision
- [ ] Level 3: 3-02 material slots, then UV unwrap, image textures, texture painting, baking
- [ ] Levels 4 to 8

Checks nobody has done:

- [ ] A person follows each lesson by hand in a real Blender window (the lesson reports list what to try)
- [ ] A real phone, Safari, Firefox and a screen reader
- [ ] One whole-project review of the redesign and the minimal lesson screen

For the owner to decide:

- [ ] A licence (GPL-3.0-or-later was recommended)
- [ ] Should a level stay locked until the one before is passed? (all are open now)
- [ ] Should a Diffuse BSDF pass the shader nodes exercise? (it does now)
- [ ] Should parts be numbered from 1 on every step? (they keep one number through the lesson now)
- [ ] Add Blender Stack Exchange to the resources after looking at it
