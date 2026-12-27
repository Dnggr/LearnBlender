# Blearn status

What works, what is wrong, what is left, and what only a person can check. What changed and when is in [AI_ACTIVITY.md](../AI_ACTIVITY.md). Updated 2026-12-27.

The site is for PC only (decided by the owner on 2026-12-25). Phone layouts are not tested and phone problems are not listed.

## What works

Lessons: all 86 lessons of levels 1 to 13 in `PLAN.md`. Each has steps with a 3D model, an exercise with checks, three hints, common mistakes and review cards.

- [x] Every step gives one action, or a short list of them, in about 60 words or fewer. "Your turn" is a list too
- [x] A script in `solutions/` does each lesson in Blender 5.2.6, proves that the numbers in the text give the picture, and passes every check
- [x] Each step was looked at in a browser, its picture against its text
- [x] Every lesson was played with real clicks in a Blender 5.2.6 window. All links to Blender's manual open

Site:

- [x] Home, lessons, review, extension and free resources
- [x] One screen for each step. A click on a number plays how that part is made
- [x] The picture shows what Blender shows for that step: the selection and its mode, the 3D view, and where they matter the Outliner, the Properties editor, the Shader Editor, the UV Editor, the Timeline, the Graph Editor, a render, and Unity's Animator and Inspector
- [x] The page Modifiers lists every modifier of Blender with one line, and leads to the lesson or to the manual. A test compares the names with Blender
- [x] Review asks the cards of passed lessons again when they are due, and the home page says how many
- [x] Progress stays in the browser. "Keep your progress" on the page Lessons saves it to a file and loads it again
- [x] "Compare it yourself": the learner's own picture beside the model of the lesson, with yes/no questions, in lessons where a check can't see whether it looks good
- [x] An automatic check of all pages and six lessons for people who use a keyboard or a screen reader finds nothing wrong

Extension:

- [x] It checks the exercise of every lesson offline, and says what to fix. A check only reads the file
- [x] "Show me" beside a failed check selects the place of the problem and brings it into view, where the check knows it
- [x] It loads the starter file, and sends the result to the site in a link

## Known bugs

Lesson screen and viewer:

- [ ] A solution script can hit its time limit of 5 s when the PC is busy. It passes when run alone

Checkers, wrong results that still pass:

- [ ] Look around: a lucky guess of the box (1 in 4)
- [ ] Arena project (9-08): a piece that got another form after the export, with the same place and as many triangles, still passes with the old .fbx
- [ ] Displace and Wireframe: a stone that must turn or slide around a bar to get out of its cage counts as held

Checkers, right results that fail:

- [ ] UV unwrap, texture painting and baking: a model turned, then resized along one axis, with both applied, fails "it is the model from the starter file". Each alone passes, and nothing in those lessons asks for it

Checkers, looked at and left as they are on purpose:

- Move, rotate, scale: a tilt under half a degree and a gap up to 2 cm pass. Nobody sees that tilt, and the exercise may be done by eye with the tools
- Move, rotate, scale: a crate scaled by a negative number hangs below its origin, so typing its place does not help. The hint ends with a fresh starter, and that does
- Level 1 project: a crate whose faces look inwards passes. Add never makes one, applying a negative scale does not either, and level 1 does not teach which way a face looks
- Saving: every file name that starts with "stack" is a second version, such as stack_final.blend. What the two files hold is checked too
- Collections: an object that is also in a collection outside the scene passes, because the Outliner does not show that collection
- UV unwrap: Smart UV Project fails, and the lesson says so
- Remesh: a cactus that is inside out passes. Remesh never makes one, and the lesson does not teach which way a face looks
- Level 6: a body and a rig that were moved, both with the location applied, fail. The origin of a character belongs between its feet

Other:

- [ ] Resources page: three links were never opened by a person (Blender download, Blender demo files, Kenney); Blender Stack Exchange is not listed

## To do

Nothing of the plan is left to build. New lessons are the owner's choice.

Checks nobody has done:

- [ ] A person who is new to Blender follows the lessons. All 86 were played with real clicks in a real Blender window (in levels 11 to 13 some last words changed after that), but by an AI on Linux, in a window of 1600 x 900. Most screens of the lessons were also looked at as on a small laptop (1366 x 768) and with Resolution Scale 1.5, but not played in that size. A learner may stumble elsewhere
- [ ] The simulations of level 12 on a weak PC. They take seconds to a minute on 4 cores without a graphics card
- [ ] Level 8 in Unity, and the last steps of 11-06. No lesson was tried in Unity: the names of its windows and buttons were compared with Unity's manual for 2022.3 and 6.2 (Make Transition and Install Editor in the Hub only with search results, and some versions of Unity 6 may group menus differently), and FighterMove.cs was only run with stand-ins for Unity's classes
- [ ] Safari on a real Mac, and a person who uses a screen reader. The site was read with Orca 46 in Firefox on 2026-12-27, without sound: each step, picture and key is said. NVDA, JAWS and VoiceOver were not tried. On 2026-12-27 every screen of all 71 lessons was opened in Firefox 162 and in WebKitGTK 2.52, which has the engine of Safari: no error, nothing too wide. In both, the pictures, turning a model, playing a part, the result link and the saved progress work

For the owner to decide:

- [x] The site is deployed from `main`, and the extension sends results to its address. Release the site and the extension together, because each knows the checks of the other
- [ ] Should a level stay locked until the one before is passed? (all are open now)
- [ ] Should a Diffuse BSDF pass the shader nodes and material slots exercises? (it does now)
- [ ] Should parts be numbered from 1 on every step? (they keep one number through the lesson now)
- [ ] Add Blender Stack Exchange to the resources after looking at it

## Check by hand in a Blender 5.2 window

Background mode cannot show these. Each takes a few minutes.

Done on 2026-12-26 with real mouse and keys in Blender 5.2.6 on Linux: installing the extension, the panel, the button Show me, and the lessons of levels 1 to 9, up to the export to Unity. Level 10 followed on 2026-12-27. Most lessons that had been corrected were then played a second time with the final texts. All their exercises pass. What did not match was corrected.

Left there:

- [ ] A touchpad, and a mouse without a wheel button (Emulate 3 Button Mouse)
- [ ] Windows and macOS: the window with folders in 1-01 and 1-05, and keys that macOS keeps for itself
- [ ] Auto Save after a real crash (1-05)
- [ ] A PC with a graphics card: choosing it in the Preferences, and GPU Compute (4-03)
- [ ] The checks of 5-02 to 5-07 are kind on purpose: a cactus with long spikes and a small difference between left and right pass. The exercises do not forbid them. Look whether that is too kind

Everything in Unity: level 8, steps 19 to 22 of lesson 9-07, the end of 9-08, steps 18 to 21 of 10-05, steps 12 to 20 of 10-07, and step 14 of 10-08. No Unity was available here, so these screens come from its manual:

Lesson 10-05, painted materials:

- [ ] Create > Material: Unity 6 may keep it under Rendering. If so, step 23 must say both, or the learner finds no material at all
- [ ] The names Normal map, sRGB (Color Texture) and Source with Metallic Alpha
- [ ] Emission stays black until you make its color white
- [ ] With Smoothness at 1 the iron shines and the rust is dull, and the bumps stand out and do not go in

Lesson 10-07, the attack hits:

- [ ] A new fighter.fbx over the old one keeps the clip settings, the Animator and the fighter in the scene
- [ ] After a new fighter.fbx with a longer Attack, Rig|Attack still has the old End. The right number is the last frame in Blender minus 1 (the lesson says so in its mistakes, 8-03 too)
- [ ] Hit Point is in the Hierarchy window, with its arrows on the blade, and the red ball of Fighter Hit is around the blade
- [ ] The green lines of the Capsule Collider fit the body
- [ ] The enemy is hit when the sword comes forward, once for each blow, also when a second blow follows at once
- [ ] After the third blow the enemy falls on its back and lies on the floor
- [ ] Hit Frame 24 looks clearly too late
- [ ] In the exercise, Rig|Heavy may be missing from the clips of an old import until you add it with the plus. The lesson says so in its mistakes

Lesson 10-08, the finished fighter:

- [ ] The painted picture in Base Map lies right on the body, face and all
- [ ] The fighter is as tall as in Blender and stands on the floor
- [ ] Idle and Walk repeat, and no clip more than the four (and Heavy) is in the file
- [ ] The red ball follows a weapon that is not the sword

Lesson 9-07, far models:

- [ ] rock.fbx in the Hierarchy window gets the component LOD Group by itself, with three levels, although Rock_Collider without a level is in the same file
- [ ] The small camera on the bar of the LOD Group shows the lighter copies in the Scene window
- [ ] Mesh Collider with Convex on Rock_Collider shows a thin green shape, and the hidden collider stays hidden

Lesson 9-08, the arena:

- [ ] With a Mesh Collider on all parts at once and a Character Controller (Center 0, 0.98, 0, Radius 0.3, Height 1.8), the fighter stops at the walls, does not fall through the ground, walks over the slabs and stones, and its feet are not more than 1 cm above the floor
- [ ] arena.fbx stands in the scene with scale 1, its ruins and stones at their places, and one material Palette

Lesson 9-04, hills:

- [ ] The fighter with the Character Controller of 9-08 walks up the slopes of the arena (the lesson says up to 45 degrees)

Lesson 8-01, FBX export:

- [ ] Unity Hub: sign in, the tab Installs with Install Editor, a Unity 6 with LTS behind its number, and the free plan Personal
- [ ] Unity Hub: the tab Projects, New project, the template Universal 3D (some versions may call it 3D (URP)), Download template if it is not there yet, a name, Create project
- [ ] A new project opens with a scene that has only a camera, a light and settings: Hierarchy on the left, Scene in the middle, Inspector on the right, Project at the bottom
- [ ] brazier.fbx, dragged from Assets into the Hierarchy window, has Position 0, 0, 0, and F over the Scene window shows it
- [ ] The brazier stands on the grid in Unity
- [ ] Unity shows about -90 and 100 in Transform

Lesson 8-02, Scale and axes:

- [ ] In Unity the chest has Rotation 0, 0, 0 and Scale 1, 1, 1
- [ ] The blue arrow comes out of the lock
- [ ] F and W work with the mouse over the Scene window after a click in the Hierarchy window

Lesson 8-03, Animation clips:

- [ ] Unity shows the four clips with names such as Rig|Idle
- [ ] No arm or leg is twisted in Unity
- [ ] In the Hierarchy window, Rig and Fighter are two lines below fighter, and fighter itself has Rotation 0, 0, 0 and Scale 1, 1, 1. If not, FighterMove.cs lays the fighter on its face
- [ ] The tabs Rig and Animation in the Inspector have the rows that steps 10 to 12 show, in that order
- [ ] Loop Time makes Idle and Walk go on

Lesson 8-04, project: the fighter in Unity:

- [ ] FighterMove.cs and FighterHit.cs have no error in Unity 6
- [ ] A new project from the template Universal 3D has Input System installed (Window > Package Management > Package Manager), and Active Input Handling is Input System Package or Both
- [ ] W, A, S, D, Space and H do what the lesson says
- [ ] Create > Animator Controller is where step 2 says
- [ ] The four clips become states, and their names can be changed
- [ ] The Animator window looks as the page draws it: Entry, Any State and Exit in a new one, the first clip orange with an arrow from Entry, the tab Layers open at first, a box behind a Bool and a round button behind a Trigger, two arrows between Idle and Walk
- [ ] In the Inspector: Has Exit Time, Settings > Transition Duration and Conditions, also for an arrow from Any State, in the order that steps 8 to 12 show
- [ ] Has Exit Time is off for a new arrow from Any State, and on for one from a state
- [ ] The component Animator and the script in the Inspector have the rows of steps 13 and 19
- [ ] With Main Camera at 0, 2, -4 and Rotation 15, 0, 0 the Game window shows the whole fighter from behind, standing on the plane
- [ ] The feet do not slide at Speed 1.2
