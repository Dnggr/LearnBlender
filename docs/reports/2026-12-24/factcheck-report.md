# Fact-check report: lesson 2-03, install page, README, manifest, panel

## Sources used

| Tag | What it is |
| --- | --- |
| **RUN 5.3.1** | Done in the installed Blender 5.3.1, in background mode with factory settings |
| **SRC 5.2** | Blender's own source, branch `blender-v5.2-release` (its version header says 5.2, patch 6, LTS), downloaded from projects.blender.org. This is the real 5.2 keymap, menus and C++ code, but I read it, I did not run it |
| **MAN 5.2** | Source text of the 5.2 manual, branch `blender-v5.2-release` of `blender-manual`. The rendered site, docs.blender.org, still answers 403 |

No Blender 5.2 program was run. The default keymaps built from the 5.2 source and from 5.3.1 gave identical results for every key the lesson uses.

## Most important finding

**The slab is hidden inside Blender's default cube.** A new Blender file contains a 2 x 2 x 2 m Cube at the centre, spanning z -1 to 1. The slab (2 x 1.2 x 0.1 m at z 0.7 to 0.8) is entirely inside it. "Load starter file" does not remove the cube, and the lesson never mentions it. Rays from the default view to 300 points on the slab hit the Cube 296 times (the other 4 are at the ends, where the two surfaces coincide). From below, all 300 hit the Cube. With the Cube deleted, all 300 hit the slab. A beginner who follows s1 and s2 exactly sees no slab, and "Click the slab" selects the Cube.

## Claims

Paths are in `lessons/2-03-extrude.json` unless a file is named.

| Id | Where | Claim | Verdict | Evidence, and corrected wording |
| --- | --- | --- | --- | --- |
| F-1 | `manual` | URL is a real page about extruding | CONFIRMED | MAN 5.2: `modeling/meshes/editing/mesh/extrude.rst` exists. That the web URL loads was not seen (403). It is the page for the Mesh > Extrude menu (Alt+E); its face section only links onward. Better target: `https://docs.blender.org/manual/en/5.2/modeling/meshes/editing/face/extrude_faces.html` (also in MAN 5.2), which explains E, confirming and cancelling |
| F-2 | `why` | Extrude grows new geometry out of existing faces | CONFIRMED | RUN 5.3.1: 30 faces became 46. MAN 5.2 agrees |
| F-3 | `why` | Most low-poly game props start this way | UNVERIFIED | General opinion, not a Blender fact. Safer: "many low-poly props" |
| F-4 | `goal.caption` | Four legs pulled out of one slab | CONFIRMED | RUN 5.3.1 |
| F-5 | `steps[0]` | N with the mouse over the viewport opens the sidebar; View > Sidebar | CONFIRMED | SRC 5.2 keymap and View menu; label "Sidebar" from RUN 5.3.1. N is a toggle. The sidebar is closed by default |
| F-6 | `steps[0]` | Blearn tab, lesson picker, Load starter file | CONFIRMED | RUN 5.3.1, from the installed zip. How it looks needs a human |
| F-7 | `steps[0]` | "A flat slab called Slab appears" | **MISLEADING** | RUN 5.3.1: it loads, but inside the default Cube, so it cannot be seen. Use: "In a new Blender file, first click the grey cube in the middle and press Delete, because it would hide the slab. Then move the mouse over the 3D viewport and press N to open the sidebar. Open the Blearn tab, pick this lesson and press Load starter file. A flat slab called Slab appears, already selected and floating 0.7 m above the grid." (SRC 5.2: Delete removes at once, X asks first) |
| F-8 | `steps[0]` | Already selected | CONFIRMED | RUN 5.3.1: Slab is the active and only selected object |
| F-9 | `steps[0]` | Floating 0.7 m above the grid | CONFIRMED | RUN 5.3.1: z from 0.7 to 0.8 |
| F-10 | `steps[1]` | "Click the slab to make sure it is the active object" | **MISLEADING** | Same cause as F-7: with the default Cube present, the Cube is what lies under the mouse, and Tab then edits the Cube. The F-7 wording fixes it. If s1 is not changed, use: "The slab is already active, so don't click anything. Move the mouse over the viewport and press Tab" (the slab would still be hidden) |
| F-11 | `steps[1]` | Tab enters Edit Mode | CONFIRMED | SRC 5.2 keymap; toggle run in 5.3.1. Mouse must be over the viewport |
| F-12 | `steps[1]` | Mode selector at the left of the viewport header | CONFIRMED | SRC 5.2 header code. The editor-type button is further left |
| F-13 | `steps[2]` | 3 on the number row is face select | CONFIRMED | SRC 5.2 keymap |
| F-14 | `steps[2]` | Not the numpad | CONFIRMED | SRC 5.2: Numpad 3 is the right view |
| F-15 | `steps[2]` | Three buttons beside the mode selector: vertex, edge, face | CONFIRMED | SRC 5.2: drawn straight after the mode selector; keys 1, 2, 3 use the same order. Icon look needs a human |
| F-16 | `steps[3].key` | Ctrl + Numpad 7 looks from below | CONFIRMED | SRC 5.2 keymap: `view_axis BOTTOM` |
| F-17 | `steps[3].menu` | View > Viewpoint > Bottom | CONFIRMED | SRC 5.2 |
| F-18 | `steps[3]` | No numpad: drag the round axis gizmo at the top right | UNVERIFIED | RUN 5.3.1: the gizmo is on by default. Position and dragging not seen. It moves left when the sidebar is open |
| F-19 | `steps[4]` | Small square faces in the four corners | CONFIRMED | RUN 5.3.1: four 0.15 x 0.15 m faces among nine on the underside |
| F-20 | `steps[4].key` | Shift + click adds a face | CONFIRMED | SRC 5.2: Shift + click toggles the face |
| F-21 | `steps[4]` | Four highlighted, and nothing else | CONFIRMED | RUN 5.3.1: the starter has nothing selected on entering Edit Mode. SRC 5.2: a plain first click replaces the selection |
| F-22 | `steps[5]` | E, 0.7, Enter moves each square 0.7 m straight down | CONFIRMED | RUN 5.3.1 with the equivalent non-interactive operator: feet at z 0.0, x and y unchanged. SRC 5.2: E locks movement to the face normal, so a positive number goes down here. The typing itself needs a human |
| F-23 | `steps[5].menu`, 3 more | Face > Extrude Faces | CONFIRMED | SRC 5.2 and MAN 5.2. The Face menu exists only in Edit Mode |
| F-24 | `steps[5]` | Blender builds the sides behind it | CONFIRMED | RUN 5.3.1: 16 new faces, four a leg |
| F-25 | `steps[5]` | Middle mouse drag orbits | CONFIRMED | SRC 5.2 keymap. Not possible on most laptops: offer the axis gizmo here too |
| F-26 | `steps[6]` | Tab returns to Object Mode | CONFIRMED | RUN 5.3.1, SRC 5.2 |
| F-27 | `steps[6]` | One object, feet rest on the grid | CONFIRMED | RUN 5.3.1: lowest point z 0.0 |
| F-28 | `steps[7]` | F2 opens the rename box; Edit > Rename Active Item | CONFIRMED | SRC 5.2: F2 opens the "Rename Active Item" popup with "Object Name". The menu text ends in "...". Typing over the old name needs a human |
| F-29 | `steps[7]` | Checker needs the exact name, capital T | CONFIRMED | `rules.py` looks the name up exactly |
| F-30 | `hotspots[top]` | 2 m x 1.2 m x 0.1 m | CONFIRMED | RUN 5.3.1 |
| F-31 | `hotspots[top]` | Extruding moves only the selected faces, top stays flat | CONFIRMED | RUN 5.3.1: top still at z 0.8 |
| F-32 | `hotspots[top]` | Lines across it mark the corner squares | CONFIRMED | RUN 5.3.1. In Blender they show in Edit Mode; the wireframe overlay is off by default in Object Mode |
| F-33 | `hotspots[leg]` | Square moves, four side faces are built | CONFIRMED | RUN 5.3.1 |
| F-34 | `hotspots[leg]` | One extrude makes all legs equal | CONFIRMED | RUN 5.3.1 |
| F-35 | `hotspots[foot]` | Foot is the same square, now on the floor; typing is exact | CONFIRMED | RUN 5.3.1: z 0.0 |
| F-36 | `hotspots[corner]` | Leg shares points with the slab, no gap, no hidden face | CONFIRMED | RUN 5.3.1: no non-manifold edges, no zero-area faces |
| F-37 | `mistakes[0].problem` | Right-click or Esc cancels, legs look gone, new faces stay on top of the old edges | CONFIRMED | MAN 5.2 says the new faces stay. RUN 5.3.1, extrude without the move: 16 zero-area side faces and 16 doubled points, all along the outlines of the corner squares |
| F-38 | `mistakes[0].fix` | Ctrl + Z removes them | CONFIRMED | SRC 5.2: a cancelled move still counts as a finished extrude, which registers undo. Not run: undo crashed my background script |
| F-39 | `mistakes[0].fix` | A, then M > By Distance merges the doubled points | CONFIRMED | SRC 5.2 keys and menu label. RUN 5.3.1: back to exactly 32 points and 30 faces. Also cleans up after a second extrude was made on top |
| F-40 | `mistakes[1].problem` | Resizing in Object Mode makes the scale check fail | CONFIRMED | RUN 5.3.1: "Scale is (1.50, 1.50, 1.50)" |
| F-41 | `mistakes[1].fix` | Ctrl + A > Scale, Object > Apply > Scale; size kept, scale 1 | CONFIRMED | SRC 5.2 key and menu. RUN 5.3.1: size stayed 3 x 1.8 x 1.2 m, scale 1, all checks pass |
| F-42 | `mistakes[2]` | Three legs: select the missed square, extrude 0.7 | CONFIRMED | RUN 5.3.1: same mesh as four at once |
| F-43 | `mistakes[3].problem` | Strip gives a wall, middle face gives a solid block | CONFIRMED | RUN 5.3.1: ground check found 3 places (strip) and 1 place (middle) |
| F-44 | `mistakes[3].fix` | Ctrl + Z, then Shift + click deselects the extra face | CONFIRMED | SRC 5.2: Shift + click on a selected face deselects it. That undo brings the old selection back was not run |
| F-45 | `exercise` | Delete, load a fresh slab, extrude, rename, check | CONFIRMED | RUN 5.3.1: the name Table is free again after deleting, all checks pass. In a new file the Cube problem (F-7) returns. Add: "If you start a new file, delete the grey cube first." |
| F-46 | `checks[3].label`, `hint` | Touches the floor in 4 places | CONFIRMED | RUN 5.3.1. "Floor" means the table's own lowest point, so a table above the grid also passes |
| F-47 | `hints[0]`, `hints[1]` | Legs grow from faces already there; Edit Mode, face select | CONFIRMED | RUN 5.3.1 |
| F-48 | `hints[2]` | Tab, 3, Shift-click four, E 0.7 Enter, Tab, F2 | CONFIRMED | Same evidence as F-11 to F-28. Works because nothing is selected at the start |
| F-49 | `cards[0]` | E | CONFIRMED | SRC 5.2 |
| F-50 | `cards[1]` | Tab | CONFIRMED | SRC 5.2 |
| F-51 | `cards[2]` | 3 on the number row | CONFIRMED | SRC 5.2 |
| F-52 | `cards[3]` | Shift + Left Click | CONFIRMED | SRC 5.2 |
| F-53 | `cards[4]` | F2 | CONFIRMED | SRC 5.2 |
| F-54 | `cards[5]` | Ctrl + A, then Scale | CONFIRMED | SRC 5.2, RUN 5.3.1 |
| F-55 | `cards[6]` | After cancelling, new faces sit "on top of the old ones" | **WRONG** | RUN 5.3.1: no face lies on another face. The leftovers are zero-area side faces along the old edges. This also contradicts `mistakes[0]`, which is right. Use: "The new side faces, squashed flat along the old edges. Undo with Ctrl + Z." |
| F-56 | `web/src/app/extension/page.tsx:14` | Don't unpack the zip | CONFIRMED | SRC 5.2 and MAN 5.2: Install from Disk takes a .zip package |
| F-57 | `page.tsx:19` | Edit > Preferences, Get Extensions on the left | CONFIRMED | SRC 5.2, label also in RUN 5.3.1 |
| F-58 | `page.tsx:27` | Down arrow at the top right, Install from Disk, pick the zip | CONFIRMED | SRC 5.2, MAN 5.2 ("drop-down menu in the top right"). The entry reads "Install from Disk...". A first-time notice about online access may appear above; the menu is still drawn |
| F-59 | `page.tsx:35` | After installing, the Blearn tab is there without enabling anything | CONFIRMED | RUN 5.3.1: installing the site's zip with that operator also enabled it. SRC 5.2: same default |
| F-60 | `page.tsx:6,53`, manifest | Needs Blender 5.2 LTS or newer | CONFIRMED | `blender_version_min = "5.2.0"`; meaning per MAN 5.2. Installs in 5.3.1; not tried in 5.2 |
| F-61 | `page.tsx:48` | Loads the starter, checks without internet, says what to fix | CONFIRMED | RUN 5.3.1 with online access off |
| F-62 | `page.tsx:72` | Button names: Load starter file, Check my work, Send to site | CONFIRMED | `ui.py`, RUN 5.3.1 |
| F-63 | `page.tsx:75` | Edit > Preferences > Add-ons, expand Blearn, clear Site address | CONFIRMED | Label "Site address" in RUN 5.3.1; `site_url()` falls back when empty. See the note below on the built-in address |
| F-64 | `README.md:46` | Get Extensions, Install from Disk in the top right menu, then N | CONFIRMED | As F-57 to F-59 |
| F-65 | `README.md:32` | Extension tests run without a window | CONFIRMED | RUN 5.3.1: 43 tests, OK |
| F-66 | `README.md:33` | Builds the zip with Blender | CONFIRMED | RUN 5.3.1: `extension validate` passes on the folder and the zip, and `extension build` works. The npm command itself was not run, as instructed |
| F-67 | `README.md:30` | `starter.blend` changes on every run | UNVERIFIED | The solutions script was off limits. RUN 5.3.1: writing the same object twice in one session gave identical bytes. That neither proves nor disproves the claim, which is about separate runs |
| F-68 | manifest | Fields, licence and exclude patterns are valid | CONFIRMED | Validates in RUN 5.3.1; fields match MAN 5.2 |
| F-69 | manifest | No permissions needed | CONFIRMED | MAN 5.2: permissions are optional. The code only opens a browser link |
| F-70 | `ui.py:95-100` | Blender renames an object whose name is taken | CONFIRMED | RUN 5.3.1: `Added "Slab.001" (the name "Slab" was already taken)` |
| F-71 | `ui.py:45,64` | Check does not change the scene; Load adds the starter object | CONFIRMED | Code read (the rules only read); loading run in 5.3.1 |

**Totals: 65 CONFIRMED, 1 WRONG, 2 MISLEADING, 3 UNVERIFIED.**

## Teaching notes (true, but likely to trip a beginner)

1. **s4 to s6: nothing seems to happen after E.** From straight below, the legs come directly towards you, so the picture hardly changes. Suggested: "From straight below you won't see much change, so orbit the view to see all four legs."
2. **s6 needs a middle mouse button.** Add "or drag the round axis gizmo".
3. **Keys depend on the mouse position.** s1 and s8 say to keep the mouse over the viewport. s3, s6 and s7 need it too.
4. **F2 on many laptops** needs Fn held down.

## Outside the brief, but worth knowing

- **The downloadable zip opens localhost.** Its `config.json` has `siteUrl` = `http://localhost:3000`, so "Send to site" fails for anyone but the developer. The page's advice to clear Site address goes back to that same address. Set the real address and rebuild before publishing.
- **The zip's copy of the lesson is older than the repo's.** It lacks the newer `view` and `also` fields. These are the only differences and only the website uses them, but any text fix needs a rebuilt zip.

## What actually happened when I did the lesson in Blender

Blender 5.3.1, run with `node scripts/run-blender.mjs <script>`, with the user folder and temp folder redirected to the scratch folder. Scripts: `lesson.py` and `more.py` in `C:/Users/MY PC/AppData/Local/Temp/claude/s/034906089425/scratchpad/factcheck/scripts/`.

| Step | Operator used | Result |
| --- | --- | --- |
| Install | `extensions.package_install_files` on the site's zip | Installed and enabled |
| s1 | `blearn.load_starter` | Slab active and selected, z 0.7 to 0.8, hidden inside the Cube |
| (extra) | Cube removed | Slab fully visible to the ray test |
| s2, s3 | `object.mode_set`, `mesh.select_mode` | Edit Mode, face select, nothing selected |
| s4 | none | Not run in the background; keymap and menu read instead |
| s5 | Faces selected by script, not by clicking | 4 selected |
| s6 | `mesh.extrude_region_move`, 0.7 along the normal (what E calls, without the mouse) | 32 points and 30 faces became 48 and 46; feet at z 0.0 |
| s7, s8 | `object.mode_set`, name set by script | Size 2 x 1.2 x 0.8 m |
| Check | `run_checks` | **4 of 4 pass** |

I removed the Cube before editing. The lesson does not tell the user to do that.

Two of my script runs crashed Blender: one after changing the view, one while using undo without a window. I dropped those calls. They say nothing about normal use.

## Two-minute check in a real Blender 5.2 window

- [ ] New file, press Load starter file: is the slab hidden by the cube? Click where it should be: is Cube selected?
- [ ] Delete the cube: the slab is visible and floats above the grid
- [ ] Vertex, edge and face buttons sit beside the mode selector
- [ ] Dragging the axis gizmo at the top right shows the underside, with the sidebar open
- [ ] Shift + click highlights the four corner squares
- [ ] E, 0.7, Enter: legs go down to the grid
- [ ] E then right-click, then Ctrl + Z once: Statistics overlay goes back to 30 faces, squares still selected
- [ ] F2: typing replaces the old name, Enter closes the box
- [ ] Preferences > Get Extensions: down arrow at the top right contains "Install from Disk..."; after installing, the Blearn tab appears
- [ ] The `manual` link opens in a browser
