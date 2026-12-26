# Blearn status

What works, what is wrong, what is left, and what only a person can check. What changed and when is in [AI_ACTIVITY.md](../AI_ACTIVITY.md). Updated 2026-12-26.

The site is for PC only (decided by the owner on 2026-12-25). Phone layouts are not tested and phone problems are not listed.

## What works

Lessons: all 55 lessons of the 8 levels in `PLAN.md`. Each has steps with a 3D model, an exercise with checks, three hints, common mistakes and review cards.

- [x] Every step gives one action, or a short list of them, in about 60 words or fewer. "Your turn" is a list too
- [x] A script in `solutions/` does each lesson in Blender 5.2.6, proves that the numbers in the text give the picture, and passes every check
- [x] Each step was looked at in a browser, its picture against its text

Site:

- [x] Home, lessons, review, extension and free resources
- [x] One screen for each step. A click on a number plays how that part is made
- [x] The picture shows what Blender shows for that step: the selection and its mode, the 3D view, and where they matter the Outliner, the Properties editor, the Shader Editor, the UV Editor, the Timeline, the Graph Editor, a render, and Unity's Animator and Inspector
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
- [ ] Characters project of level 5: a Mirror without Merge passes, although the two halves are not joined. The lesson has no check for double points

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
- [ ] No manual link was ever opened: `docs.blender.org` refuses automated fetches

## To do

Nothing of the plan is left to build. New lessons are the owner's choice.

Checks nobody has done:

- [ ] A person follows each lesson by hand in a real Blender window; see "Check by hand" below
- [ ] Level 8 in Unity. No lesson was tried in Unity: the names of its windows and buttons were compared with Unity's manual for 2022.3 and 6.2 (Make Transition and Install Editor in the Hub only with search results, and some versions of Unity 6 may group menus differently), and FighterMove.cs was only run with stand-ins for Unity's classes
- [ ] Safari, Firefox and a screen reader

For the owner to decide:

- [ ] A license for the repository. The extension already says GPL-3.0-or-later, and the same is recommended here
- [ ] Deploy the site, then put its address in `blearn.config.json` and build the extension again (the zip opens `http://localhost:3000` until then). Release the site and the extension together, because each knows the checks of the other
- [ ] Should a level stay locked until the one before is passed? (all are open now)
- [ ] Should a Diffuse BSDF pass the shader nodes and material slots exercises? (it does now)
- [ ] Should parts be numbered from 1 on every step? (they keep one number through the lesson now)
- [ ] Add Blender Stack Exchange to the resources after looking at it

## Check by hand in a Blender 5.2 window

Background mode cannot show these. Each takes a few minutes.

The button Show me, in any lesson with a mistake in it:

- [ ] In a wide sidebar it stands at the right end of the row of its check, and the label can still be read
- [ ] In a narrow sidebar it stands in a row of its own under the label, at the right, and is not cut off
- [ ] Its tooltip says "Select the problem in your scene and bring it into view"
- [ ] A press moves the view to the place, also for one small face, for a bone in Pose Mode and for a light
- [ ] The selected faces, edges or points can be seen well, also when they are at the back of the model
- [ ] The report in the bar at the bottom can be read. A hidden object gives a yellow one
- [ ] From the camera view it leaves the camera view, and with Lock Camera to View on the camera stays where it is
- [ ] One Ctrl + Z leaves Edit Mode again
- [ ] After a press in Sculpt Mode, the learner finds the way back from Edit Mode

Lesson 1-02, move, rotate and scale:

- [ ] Clicking beside the welcome picture closes it; the cube can then be clicked and deleted
- [ ] Load starter file: three crates, all outlined, the blue one lighter
- [ ] Ctrl + Z in step 10 brings the lifted crate back, and it is still selected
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

- [ ] Step 2: both models appear, both selected, the bowl to the right of the stand
- [ ] Step 4: Numpad . frames the stand without turning the view
- [ ] Step 11: M opens "Merge" with By Distance last; the status bar says "Removed 6 vertices"
- [ ] Steps 13 and 14: the arrow right of the two circles opens "Viewport Overlays"; with Face Orientation on, two faces are red and the good faces are not blue
- [ ] Step 15: moving the mouse off "Viewport Overlays" closes it
- [ ] Step 17: no red left on the stand after A, Shift + N
- [ ] Steps 20 to 22: the "Select Faces by Sides" panel; Greater Than leaves only the top
- [ ] Steps 24 to 26: the leftmost and rightmost corners are easy to pick, and J cuts the top
- [ ] What the M menu in Object Mode is called (the text says "a menu about collections")
- [ ] The exercise by the last hint gives 8 of 8, and the long hints are readable in the panel

Lesson 3-01, shader nodes:

- [ ] The color picker has a Hex field as the steps describe
- [ ] The Color Ramp shows the stop number, "Pos", the color field below it, and a + button
- [ ] The small dot beside Base Color in the Material tab opens a node list
- [ ] A node dropped on a wire lights it up and lands with Factor in and Color out
- [ ] Double-clicking the name in the material slot list renames it
- [ ] How Material Preview really looks at each step

Lesson 1-01, look around:

- [ ] The splash closes on a click beside it; the Blearn tab is visible and 1-01 is preselected
- [ ] Dragging the gizmo orbits; clicking the red X ball gives the Right view; "Front Orthographic" shows at the top left
- [ ] A drag orbit returns from orthographic to perspective; wheel directions; touchpad gestures
- [ ] The Install from Disk window (steps 5 to 7): folders in the list on the left, a click only marks the file, the button is at the bottom right; the white cross is visible in Solid shading; Quad View makes the check say so

Lesson 1-04, collections:

- [ ] The M menu: title "Move to Collection", New Collection, the Name field and the "Create" button
- [ ] Dragging a name onto a collection moves it; onto an object parents it
- [ ] The eye and the tick box, and their order at the right end of the line
- [ ] Step 6: a click on the arrow of Collection folds the names away and leaves everything selected
- [ ] Step 12: Enter in the Name field keeps the box open, and Create closes it
- [ ] Right-click on a collection > Select Objects; whether the red barrel stays selected after the drag (step 17 assumes it does)

Lesson 1-05, saving. The first point decides whether the exercise can pass at all:

- [ ] After Ctrl + S, pressing N, the Blearn tab and Check my work gives "Every change is saved"
- [ ] The title bar: "(Unsaved)", then the file name, then the star on a change
- [ ] Blender File View: the name field shows `untitled.blend`; whether Enter alone saves; the field turns red for an existing name
- [ ] The funnel's tick box shows `.blend1` files; Quit shows Save / Don't Save / Cancel
- [ ] Recover > Last Session brings the third crate back after Don't Save
- [ ] The exercise by the third hint gives 8 of 8

Lesson 1-06, the level 1 project:

- [ ] S 0.75 on the gray cube; Shift + D then Enter; typing in the Item tab; the M > New Collection box
- [ ] How the longer hints fit in the narrow panel; the pile built from the third hint gives 20 of 20

Lessons 2-01 to 2-11, going close:

- [ ] Four notches of the wheel away from you in 2-01 leave the finished crystal in the view; six toward you in 2-11 leave the whole brazier in it. A script proves both for a viewport of 1574 x 954 pixels; a touchpad and a smaller window are not tried

Lesson 2-05, loop cut:

- [ ] Steps 7 to 9: while the eight cuts slide, only the lines are orange. After the right click the dots are back, and the faces between the lines are orange too. A script does this with the 1 key, because without a window Blender leaves out the way back to vertex select

Lesson 2-08, array:

- [ ] Add Modifier > Generate > Array adds the modifier in one click, with the panel as described (5.2 has a new Array and "Array (Legacy)")
- [ ] The Offset Method buttons and the Shape field; the Merge tick box on the closed panel title
- [ ] Ctrl + A applies with the mouse over the panel; the period key on the numpad frames the fence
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
- [ ] The Material tab looks like the panel under the steps: the signs beside the list, the row with the name, and the dots before the settings
- [ ] The number beside the material name and the ball icon; Alt + Click on the short upright line of a band
- [ ] The hammer done by the last hint

Lesson 3-03, UV unwrap:

- [ ] Clicking UV Editing switches to Edit Mode; the stretch overlay is where the text says and all faces turn blue
- [ ] The dot beside Base Color leads to Image Texture, then New, and the button reads "New Image"
- [ ] The squares of the Color Grid look right in Material Preview
- [ ] The UV Editor on the page looks like the one in Blender: dots, lines, orange, and the blue of UV Stretch
- [ ] The UV Editor opens the Color Grid by itself after New Image (step 28), and keeps it in Object Mode (step 30)

Lesson 3-04, image textures:

- [ ] The browser saves both pictures; Open and the file window look as described; the wall turns pink when the picture is gone
- [ ] Cube Projection shows its panel at the bottom left, with Cube Size
- [ ] After Image Texture is chosen behind the dot, New and Open show below Base Color without another click

Lesson 3-05, texture painting. No real brush stroke was ever made: a script has no mouse, so it colored the points that a brush would reach:

- [ ] The + in Texture Slots opens a window with Name, Color, Width and Height; the color picker there has a Hex field
- [ ] With the paint mask on and nothing selected, a stroke does nothing; L selects a part; Fill colors only that part
- [ ] The two color fields in the bar; F for the size; Alt + E > Line draws one straight line
- [ ] Where Texture Slots was, the bar shows the name of the picture; Save All Images is in that panel

Lesson 3-06, baking:

- [ ] The Shading workspace shows the picture at the bottom left after the bake
- [ ] New Image on the Image Texture node; the white outline; the progress bar; how long the bake takes on a PC
- [ ] Image > Save As in the UV Editing workspace

Lesson 3-07, normal maps. The bakes, the messages and the selections are Blender's own, the clicks are not:

- [ ] Click and Ctrl + Click in the Outliner make Door low the active one; the Shader Editor then shows its material
- [ ] The Outliner on the page looks like the one in Blender, also after the tick of a collection is gone (1-04, step 22)
- [ ] The nodes under the picture look like those in Blender, and the title of an Image Texture node is the name of its picture (3-06, 3-07)
- [ ] The panels of the Properties editor on the page look like those in Blender: Mirror (2-07), Array with the box of Merge in a folded panel (2-08), Subdivision (2-09), Deform in the Bone tab (6-04), Limit Rotation with Min and Max beside the box (6-04), IK (6-05)
- [ ] The arrow with Apply is beside the X in the top row of a modifier (2-07, 2-08, 5-04)
- [ ] Color Space is on the Image Texture node after New; Extrusion is inside Selected to Active
- [ ] The rivets show in Material Preview after the last wire, and Solid view has none

Lesson 3-08, the level 3 project:

- [ ] The whole plan done by hand gives 18 of 18; the same with the brazier of lesson 2-11
- [ ] From the front, a click between the ends of the right one of the two lines on the stem takes that line and not a ring
- [ ] The paint in Texture Paint looks the same before and after Metallic is 1, and Material Preview in Layout shows the metal
- [ ] UV Editing opens Crate baked in the left half after the bake, and the picture icon there has Brazier paint

Lesson 4-01, three-point lighting. The numbers and the light are proved by renders, the clicks are not:

- [ ] After Load starter file, Numpad 0 looks through the camera; the lamps show their line and their square
- [ ] Shift + T over the brazier turns the selected lamp to the place of the click, and the click ends it
- [ ] The Data tab is a green lamp for a light; Temperature has a tick box, and Color is called Tint after that
- [ ] The World tab and the Data tab look like the pictures in the steps, and the field Power has no W behind the number
- [ ] The camera icon in the Outliner's funnel, as the last mistake says

Lesson 4-02, the camera:

- [ ] The Data tab and the Output tab look like the pictures in steps 8 to 13, with px behind the resolution
- [ ] A new camera looks the way the viewport looks, and Numpad 0 goes into it without Ctrl + Numpad 0
- [ ] Camera to View under Lock in the View tab; orbiting then moves the camera
- [ ] Composition Guides are inside Viewport Display; Thirds shows its lines in the camera view
- [ ] The Focus on Object field lets you pick Brazier; F-Stop is under Aperture

Lesson 4-03, EEVEE and Cycles:

- [ ] The top of the render window shows the samples; how long 128 samples take on a PC with and without a graphics card
- [ ] The Render tab looks like the pictures in the steps: Render and Denoise are under Sampling, and Transparent is a part of Film with Cycles
- [ ] Cycles Render Devices in the Preferences, and Device after that. The machine used here has no graphics card
- [ ] Shift + Alt + S over the render opens the file window with .png and RGBA chosen; Send to site gets 10 of 10

Lesson 4-04, the level 4 project:

- [ ] The whole plan done by hand gives 22 of 22
- [ ] The same with the brazier of lesson 3-08 in place of the starter's

Lesson 5-01, sculpt brushes. No stroke could be tried, because Blender needs a window for that:

- [ ] Each brush does what its step says on the ball of the starter, with the size and strength it has at first
- [ ] The X beside the butterfly is at the top right of the viewport in Sculpt Mode, and Symmetrize is behind the small arrow next to it
- [ ] The ball has enough faces for the mouth. If not, `CUTS` in the solution script must go up
- [ ] A goblin sculpted by hand passes 9 of 9. If a check is too strict, change its `by` in the lesson

Lesson 5-02, Remesh:

- [ ] Remesh is at the top right of the viewport in Sculpt Mode, and its panel has Voxel Size and the Remesh button
- [ ] Ctrl + R in Sculpt Mode remeshes at once, and Ctrl + Z takes it back
- [ ] Tab in Sculpt Mode opens Edit Mode, and Tab again goes back to Sculpt Mode and not to Object Mode
- [ ] A cactus made by hand from UV Spheres passes 6 of 6

Lesson 5-03, blockout:

- [ ] The row Bisect in the Mirror panel has X, Y and Z
- [ ] R, then Y, then -40 turns the lower end of the arm away from the body
- [ ] A dwarf made by hand passes 9 of 9

Lesson 5-04, retopology:

- [ ] The On Cage button is in the top row of the Shrinkwrap panel while you are in Edit Mode, and the points then sit on the sculpt
- [ ] E, then Z, then a number pulls the ring straight down
- [ ] A leg made by hand passes 6 of 6

Lesson 5-05, a hand from one cube:

- [ ] Ctrl + R over the long upper edge gives upright lines, and the wheel changes how many
- [ ] I, I, then a number insets each face by itself
- [ ] The period key on the main keyboard opens the pivot menu with Individual Origins and Median Point
- [ ] R, then Y, then -45 turns the end of the thumb up to the right
- [ ] After the turn with R, E moves the thumb along the way its end looks
- [ ] A glove made by hand passes 10 of 10

Lesson 5-06, a face that can move:

- [ ] Shift + Alt + S, then 0.7, rounds the block (To Sphere)
- [ ] With X-ray on, a box over the lower side takes its points at the back and at the corners too, and stops under the next row
- [ ] Alt + E has Extrude Faces Along Normals, and both ears grow outward
- [ ] An ogre made by hand passes 11 of 11

Lesson 5-07, project fire fighter:

- [ ] With Clipping on, E makes no wall in the middle, and the scaled neck and head stay closed there
- [ ] Boundary is in the Inset Faces panel, and without it there is no border along the middle
- [ ] Ctrl + Numpad 7 looks from below, and with X-ray off a click there takes only the four lower faces
- [ ] R, then Y, then 40 turns the end of the shoulder down to the right
- [ ] A double-click on the name in the list of slots renames the material of the first cube
- [ ] Statistics in the Overlays menu shows 696 triangles for the fighter of the steps
- [ ] A fighter made by hand passes 16 of 16

Lesson 6-01, armatures:

- [ ] F2 renames the active bone in Edit Mode, and not the armature
- [ ] A click on the ball between two bones selects the ball, and F2 then names the bone that was made or clicked last
- [ ] Ctrl + Tab goes from Object Mode to Pose Mode at once
- [ ] A skeleton made by hand passes 7 of 7

Lesson 6-02, parenting:

- [ ] Clicking the body and then a bone with Shift makes the armature the active object
- [ ] Ctrl + P in Pose Mode shows Bone in its menu, with the sword still selected
- [ ] A stance made by hand passes 4 of 4

Lesson 6-03, weight painting:

- [ ] Alt + Left Click selects a bone in Weight Paint, and the body shows its colors
- [ ] Weight Paint opens with the group of points that was the active one, so the left boot is blue until Foot.L is clicked
- [ ] R and Alt + R turn the selected bone in Weight Paint
- [ ] Painting with Auto Normalize and the X beside the butterfly makes both boots red, and takes weight from the lower legs
- [ ] Limit Total and Normalize All use All Groups for their Subset at once
- [ ] A face painted by hand passes 5 of 5

Lesson 6-04, constraints:

- [ ] Shift + Ctrl + C in Pose Mode uses the first bone as the target and gives the rule to the last one
- [ ] R on the left knee stops at 0 with Affect Transform on, also when you type -100
- [ ] Ctrl + Tab in Edit Mode of an armature opens a ring with Pose Mode in it (6-04 and 6-05)
- [ ] After E, a click on the middle of the new bone selects all of it, and F2 names it (6-04 and 6-05)
- [ ] In Edit Mode, a selected bone that is connected colors the ball it shares with its parent. In Pose Mode that ball stays gray (6-01 to 6-07)
- [ ] A rig made by hand passes 7 of 7

Lesson 6-05, Inverse Kinematics:

- [ ] Shift + D and then Enter leaves the copy of the foot bone in its place
- [ ] From the front, a click on the ball at the left knee selects it, and then E grows a bone out of it
- [ ] The Length field is under Transform in the Bone tab, in Edit Mode
- [ ] Symmetrize with the five left bones selected gives the right leg its own rules
- [ ] A stance made by hand passes 6 of 6

Lesson 6-06, Rigify:

- [ ] Rigify is in the list under Edit > Preferences > Add-ons
- [ ] In Edit Mode, the Item tab has the fields Head and Tail of the active bone, and a number typed there moves the other side too when X is on
- [ ] A file with a Rigify rig opens with a question that has Allow Execution, and after that Rig Layers is back
- [ ] Rig Layers is in the Item tab, with the buttons (FK) and (Tweak)
- [ ] With the X beside the butterfly on, the right bones of the meta-rig follow the left ones
- [ ] The rig looks like the picture of step 24 with (FK) and (Tweak) off
- [ ] A pose made by hand passes 7 of 7

Lesson 6-07, a rigged fire fighter:

- [ ] Shift + N in Edit Mode of an armature opens a menu with Global +Y Axis
- [ ] Tab from Pose Mode goes to Edit Mode, and Ctrl + Tab there opens a ring that has Object Mode in it
- [ ] A number typed under Head moves the first ball of a new leg, and the next E starts at the ball that was clicked
- [ ] The starter file in a file that has a Fighter adds Fighter.001
- [ ] A fighter of your own from lesson 5-07 passes 23 of 23

Lesson 7-01, keyframes:

- [ ] The current frame, Start and End are in the Timeline under the viewport
- [ ] The Timeline looks as in the pictures: one line, orange for selected diamonds, a dark part before Start and after End
- [ ] I over the viewport makes a diamond for the selected object, without a menu
- [ ] The fields in the Item tab are yellow, green and orange as step 12 says
- [ ] A platform made by hand passes 4 of 4

Lesson 7-02, timing:

- [ ] A click on a diamond in the Timeline selects only that one
- [ ] G and a number over the Timeline move a diamond by that many frames, and Shift + D copies it
- [ ] A bar joins the two diamonds of a hold
- [ ] S over the Timeline changes the time around the playhead
- [ ] A trap made by hand passes 6 of 6

Lesson 7-03, Graph Editor:

- [ ] Ctrl + Tab over the Timeline shows the Graph Editor with the list at the left
- [ ] The arrow in front of Object Transforms opens the list, and Shift + H hides the other curves
- [ ] V > Vector at frame 1 and 49 gives the sharp corners of the picture
- [ ] In the Item tab at frame 49, Rotation Z is 360. With 720 and I the coin makes two turns
- [ ] A saw made by hand passes 7 of 7

Lesson 7-04, squash and stretch:

- [ ] Alt + S, then S, Z and S, Shift + Z give the poses of the pictures
- [ ] Shift + D and 14 over the Timeline copies the pose at frame 10 to frame 24
- [ ] Vector at frame 10 and 24 makes the jump fast at the floor
- [ ] A pumpkin made by hand passes 8 of 8

Lesson 7-05, idle:

- [ ] The Object tab in Pose Mode has the panel Animation. It is closed, and has the name of the clip and the shield
- [ ] The panel Animation looks as on the page: a button with a list, the name, the shield, a sign for a copy and X, and under it the same row for the slot Rig without a shield
- [ ] The Timeline shows only the diamonds of the selected bones
- [ ] View > Channels in the Timeline opens the list at the left, and after the arrow at Summary it has the lines Rig, Idle, Hips, Flame and Hand.R, as in the picture
- [ ] Only Flame gets keyframes at 13 and 37 when only Flame is selected
- [ ] The fighter from lesson 6-07 passes 7 of 7 with an idle made by hand

Lesson 7-06, walk:

- [ ] The X beside the name Idle ends that clip, and Idle stays in the list
- [ ] Shift + Ctrl + V over the viewport flips the pose, with all bones selected
- [ ] The bones named in the steps can be clicked in the side view
- [ ] A walk made by hand on the own fighter passes 10 of 10

Lesson 7-07, attack:

- [ ] After Load starter file, the list of actions has Idle and Walk
- [ ] The X beside the name Idle leaves the fighter in its guard
- [ ] The panel Animation has the name RigAction after the first I with no clip
- [ ] The sword goes no strange way between frame 9 and 12
- [ ] A blow made by hand passes 10 of 10

Lesson 7-08, project:

- [ ] The icon beside the name Idle opens a list with four clips, each with an F in front of its name
- [ ] Purge Unused Data opens a small window, and removes RigAction after its shield is off
- [ ] A file with four own clips passes 12 of 12

Lesson 8-01, FBX export:

- [ ] The export window shows Selected Objects on its right side, and the panels Include and Transform are open there
- [ ] Unity Hub: sign in, the tab Installs with Install Editor, a Unity 6 with LTS behind its number, and the free plan Personal
- [ ] Unity Hub: the tab Projects, New project, the template Universal 3D (some versions may call it 3D (URP)), a name, Create project
- [ ] A new project opens with a scene that has only a camera, a light and settings: Hierarchy on the left, Scene in the middle, Inspector on the right, Project at the bottom
- [ ] brazier.fbx, dragged from Assets into the Hierarchy window, has Position 0, 0, 0, and F over the Scene window shows it
- [ ] The brazier stands on the grid in Unity
- [ ] Unity shows about -90 and 100 in Transform
- [ ] Your own brazier passes 6 of 6

Lesson 8-02, Scale and axes:

- [ ] Operator Presets is at the top of the export settings as a menu with a plus and a minus. The plus asks for a name, with the button OK, and the menu keeps its title after that
- [ ] After a preset is chosen, the name and the folder are those of the old file
- [ ] In Unity the chest has Rotation 0, 0, 0 and Scale 1, 1, 1
- [ ] The blue arrow comes out of the lock
- [ ] The signpost passes 9 of 9

Lesson 8-03, Animation clips:

- [ ] Object Types, Only Deform Bones, Add Leaf Bones and All Actions are where the pictures of the steps show them. Object Types has six buttons under each other
- [ ] Unity shows the four clips with names such as Rig|Idle
- [ ] The tabs Rig and Animation in the Inspector have the rows that steps 10 to 12 show, in that order
- [ ] Loop Time makes Idle and Walk go on
- [ ] No arm or leg is twisted in Unity
- [ ] Your own fighter passes 6 of 6

Lesson 8-04, project: the fighter in Unity:

- [ ] Create > Animator Controller is where step 2 says
- [ ] The four clips become states, and their names can be changed
- [ ] The Animator window looks as the page draws it: Entry, Any State and Exit in a new one, the first clip orange with an arrow from Entry, the tab Layers open at first, a box behind a Bool and a round button behind a Trigger, two arrows between Idle and Walk
- [ ] In the Inspector: Has Exit Time, Settings > Transition Duration and Conditions, also for an arrow from Any State, in the order that steps 8 to 12 show
- [ ] Has Exit Time is off for a new arrow from Any State, and on for one from a state
- [ ] The component Animator and the script in the Inspector have the rows of steps 13 and 19
- [ ] With Main Camera at 0, 2, -4 and Rotation 15, 0, 0 the Game window shows the whole fighter from behind, standing on the plane
- [ ] Window > Package Management > Package Manager shows Input System as installed in a project from the template Universal 3D
- [ ] FighterMove.cs has no error in Unity 6
- [ ] W, A, S, D, Space and H do what the lesson says
- [ ] The feet do not slide at Speed 1.2

Lesson 2-07, mirror, and lessons 2-01 to 2-06: see the lists in `CHECKLIST.md`.
