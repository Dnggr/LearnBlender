# Blearn: Blender learning site and checker plan

Dec 24, 2026 · @joshua

Blearn is a free site that teaches Blender from first cube to an animated character in Unity. A Blender extension checks each exercise and tells you what to fix. It reuses the rulve stack, needs no backend and costs nothing to run.

## Decisions

| Topic | Decision | Why |
| --- | --- | --- |
| Blender version | 5.2 LTS only | [Supported until July 2028](https://www.blender.org/releases/5-2/). 5.3 is newer, but lessons would go stale faster |
| Website | Next.js, React, Tailwind, Three.js on Vercel | Same stack as [rulve](https://github.com/Dnggr/rulve), so parts copy straight over |
| Accounts and database | None | Progress lives in the browser, with a backup file to move devices |
| Extension | Python add-on, installed from a .zip | Runs offline and needs no account |
| Blender to website | A result link opens the site and ticks the lesson | A live connection to localhost triggers a [browser permission prompt](https://developer.chrome.com/blog/local-network-access) and needs a server inside Blender |
| Projects | Props and a character for Elemental Bound | Most levels end with something your game can use |

**Not in version 1:** AI grading, video hosting, logins, leaderboards and video editing. Geometry nodes (lesson 9-05) and simulations (level 12) were left out too, and came later.

“Blearn” is a working name. Rename it before you buy a domain or publish the extension.

## How it fits together

*Diagram: One lesson file feeds both the website and the Blender extension (Blearn architecture · 4 parts)*

+ Solution script (Python) · Builds the correct model · Proves the checks can be passed
+ Lesson file (JSON) (highlighted) · Steps, exercise, hints, cards · Checks for the exercise
+ Website on Vercel · Shows the lesson and 3D example · Unlocks levels, schedules review · Saves progress in your browser
+ Blender extension · Loads the starter file · Checks your scene, offline · Says what to fix and where
+ Solution script (Python) → Website on Vercel: 3D example
+ Lesson file (JSON) → Website on Vercel: text and steps
+ Lesson file (JSON) → Blender extension: checks and hints
+ Blender extension → Website on Vercel: result link

The lesson text and its checks can’t drift apart, because both come from the same file.

## Curriculum

There are 13 levels and 86 lessons (the first plan had 8 levels and 53 lessons). Each level ends in a project, and passing the project unlocks the next level.

| Level | Lessons | You learn | Project | What the extension checks |
| --- | --- | --- | --- | --- |
| 1. First steps | 5 | Viewport, move/rotate/scale, adding objects, collections, saving | Crate and barrel stack | Object count, names, positions, applied scale |
| 2. Modeling | 10 | Edit Mode, extrude, inset, loop cut, bevel, mirror, array, subdivision, clean topology | Fire brazier for the arena | Face count, ngons, loose or doubled vertices, normals, modifiers |
| 3. Materials and textures | 8 | Principled BSDF, seams, UV unwrap, image textures, texture painting, baking | Textured brazier and crate | Material slots, UV map present, UV overlap, image linked to Base Color |
| 4. Light and render | 4 | Three-point lighting, camera, EEVEE and Cycles | Portfolio render of the brazier | Active camera, light count and type, resolution, engine |
| 5. Sculpt and character | 7 | Sculpt brushes, remesh, blockout, retopology, hands and face basics | Low-poly fire fighter | Triangle budget, symmetry, one clean mesh, height near 1.8 m |
| 6. Rigging | 7 | Armatures, parenting, weight painting, constraints, IK, Rigify | Rigged fire fighter | Bone names and hierarchy, unweighted vertices, IK target set |
| 7. Animation | 8 | Keyframes, Graph Editor, timing, bouncing ball, idle, walk, attack | Idle, walk and attack clips | Keyframe range, first and last pose match, clip names |
| 8. Into Unity | 4 | FBX export, scale and axes, clips, Animator setup | Fighter moving in Elemental Bound | Applied transforms, export settings, clip list |

**Added on 2026-12-26: level 9, "Build a world".** The first eight levels make props and a fighter, but not the place they stand in. Level 9 makes that place, an arena of ruins, with tools that no lesson used so far. It came after the plan, so the numbers of the other lessons and the progress of learners stay as they are. Geometry nodes, which the plan left out of version 1, are now one lesson.

| Lesson | Skill | You build | What the extension checks |
| --- | --- | --- | --- |
| 9-01 | Snapping and a grid | A kit of wall and floor pieces that fit | Sizes on the grid, origins in the corner, pieces that meet without a gap |
| 9-02 | Boolean modifier | A gate in a wall | The opening goes through, the cutter is hidden from the render, clean faces |
| 9-03 | Curves | A rope or a chain, and a bent iron bracket | A real curve with thickness, few enough points |
| 9-04 | Proportional editing | A hill for the arena | Smooth slopes, a flat middle, no holes |
| 9-05 | Geometry Nodes | Stones scattered over the ground | A node group with points and instances, different turns and sizes |
| 9-06 | One color picture | A palette for the whole kit | One material, each face on one color |
| 9-07 | Models for far away | A rock with three levels of detail and a simple collision model | Names for Unity, fewer triangles each time, the same outline |
| 9-08 | Project | An arena of ruins for your fighter | All of the above, in one scene |

**Added on 2026-12-26: level 10, "Your fighter, finished".** A reader went through the 63 lessons in order and listed what a learner still can't do at the end. This level closes those gaps with the parts that the learner already has.

| Lesson | Skill | You build | What the extension checks |
| --- | --- | --- | --- |
| 10-01 | Reference pictures | A helmet from two drawings | Pictures at right angles and of one size, and a model that fits their outline |
| 10-02 | Joining parts | A head and a hand on the body | One closed mesh, no doubled points, sensible proportions |
| 10-03 | Unwrapping a character | The UV map of the fighter | No overlap that is not wanted, one density, little stretch |
| 10-04 | Painting a character | Cloth, leather, skin and a face in one picture | One picture, saved and linked, no part without paint |
| 10-05 | Painted materials in Unity | The rusty brazier with metal and glow | Metallic and smoothness in one picture, color spaces, names |
| 10-06 | A video | A turntable for the portfolio | A full turn without a jump, frame rate, a video file |
| 10-07 | The attack hits | A sword that finds the enemy | The hit point at the hit frame, clips, the .fbx |
| 10-08 | Project | The learner's own finished fighter | All of the above that fits |

**Added on 2026-12-27: levels 11, 12 and 13.** The owner asked for the tools that the first ten levels leave out: more modifiers, physics (rigid body, cloth, liquid, smoke) and Grease Pencil. They stand after the fighter, because a game character needs none of them.

| Lesson | Skill | You build | What the extension checks |
| --- | --- | --- | --- |
| 11-01 | Solidify | Armor for the fighter from a thin sheet | Real thickness, even and on the right side, no doubled walls |
| 11-02 | Lattice | A straight tower that becomes a crooked one | A lattice around the model, bound to it, and a changed shape without broken faces |
| 11-03 | Simple Deform | A twisted iron post and a bent arch | Enough loops to bend, angle, axis and origin |
| 11-04 | Screw and Skin | A big bolt, and a dead tree from a few lines | A profile that turns to a closed shape, a skin with sensible thickness |
| 11-05 | Displace and Wireframe | A rough rock and an iron cage | A texture that moves the points, a cage with clean bars, few enough triangles |
| 11-06 | Project | A lantern on a crooked post | The order of a stack of modifiers, and all of the above that fits |
| 12-01 | Rigid Body | A wall that a ball knocks down, saved as keyframes | Active and passive bodies, shapes, mass, a wall that stands first and falls later |
| 12-02 | Cloth | A flag in the wind and a cape on the fighter | Pinned points, enough faces, collision, no cloth inside the body |
| 12-03 | Liquid | Water that runs into a stone basin | Domain, flow and effector, a mesh, water that stays inside |
| 12-04 | Smoke and fire | A burning brazier | Domain, flow, a material that shows it, a picture that is not empty |
| 12-05 | Project | The siege: a wall breaks, a flag waves, a fire burns | All of the above that fits, in one shot |
| 13-01 | Drawing with Grease Pencil | A drawn emblem in ink and color | Strokes on layers, line and fill materials |
| 13-02 | A drawing that moves | A slash effect, frame by frame | Several drawings on the timeline, timing, thickness that fades |
| 13-03 | Line Art | Comic outlines around the fighter | The modifier, its source, layer and material, lines that show from the camera |
| 13-04 | Project | A comic panel with the fighter | All of the above that fits, and a picture |

Level 8 finishes inside Unity. The extension checks the Blender side, and you tick a short checklist for the Unity side.

## Lesson format

Every lesson teaches one skill and uses the same seven parts:

1. **Goal:** the finished model in a 3D viewer you can spin.
2. **Why it matters:** two sentences and where it shows up in a game.
3. **Follow along:** numbered steps, each with the hotkey, the menu path and the model at that stage.
4. **Common mistakes:** what goes wrong and the fix.
5. **Your turn:** a similar model without steps. This is what gets checked.
6. **Hints:** three, revealed one at a time. The last one is nearly the answer.
7. **Review cards:** hotkeys and terms, sent to spaced repetition.

Each lesson is one JSON file. The site shows the text, and the extension reads the same file for its checks:

```json
{
  "id": "2-03-extrude",
  "title": "Extrude: build a table",
  "manual": "<Blender Manual link>",
  "steps": [
    { "text": "Select the bottom corner faces", "key": "3", "menu": "Edit Mode > Face Select", "model": "step-1.glb" }
  ],
  "exercise": "Make a four-legged table from one cube. Name it Table.",
  "checks": [
    { "rule": "object_exists", "name": "Table" },
    { "rule": "scale_applied", "name": "Table" },
    { "rule": "no_ngons", "name": "Table" },
    { "rule": "ground_contacts", "name": "Table", "count": 4,
      "hint": "Is a leg missing, or is one longer or shorter than the others?" }
  ],
  "cards": [ { "q": "Extrude hotkey", "a": "E" } ]
}
```

## Website

Six pages cover everything:

| Page | What it does |
| --- | --- |
| `/` | Continue button, level progress, cards due today |
| `/learn` | Map of all levels, with locked and passed lessons |
| `/learn/[lesson]` | The lesson, 3D viewer and hints |
| `/review` | Hotkey and term cards |
| `/r` | Opens from Blender, reads the result and ticks the lesson |
| `/extension` | Download, install steps, version |

**Copy from rulve:**

| File | Change needed |
| --- | --- |
| `src/lib/srs.ts`, `src/components/useDeck.ts` | New storage key |
| `src/lib/backup.ts`, `BackupPanel.tsx` | New prefix and app name |
| `src/components/CubeView.tsx` | Keep the Three.js scene and orbit setup, load .glb files instead of a cube |
| `ui.tsx`, `SiteNav.tsx`, `globals.css` | New logo, links and accent colour |
| `manifest.ts`, Vitest and ESLint setup | New name |

Lessons must read well on your phone, so you can follow along with Blender full screen on the PC.

## Blender extension

The extension adds a Blearn tab to the 3D viewport sidebar (press N). You pick a lesson, press **Check my work**, and get a result like this:

```
Lesson 2-03  Extrude: build a table      3 / 4

[ok]   Object named "Table" found
[ok]   Scale is applied
[ok]   No ngons
[fix]  Rests on 3 places, needs 4
       Is a leg missing, or is one longer or shorter than the others?
       [ Show me ]   (selects the problem area)

[ Load starter file ]  [ Check my work ]  [ Send to site ]
```

**How it works**

- `blender_manifest.toml` sets `blender_version_min = "5.2.0"` and the GPL-3.0-or-later license.
- `rules.py` holds small functions such as `no_ngons` and `scale_applied`. Around 25 should cover all 8 levels.
- Lessons only list rule names and values, so a new lesson usually needs no new Python.
- Checks read your scene and never change it. Only **Show me** changes your selection, and **Load starter file** adds objects.
- **Send to site** opens `/r#<result>` in your browser. The part after `#` stays in the browser and never reaches a server.
- Build the .zip with `blender --command extension build`, then use Install from Disk.

**What it can’t judge**

It measures facts: counts, names, weights, keyframes. It can’t tell whether a sculpt looks good or a walk feels heavy. Those lessons add a self-check: your render next to the reference, with 4 or 5 yes/no questions.

You could also edit a result link by hand and fake a pass. That’s fine, because you’re the only one it would fool.

## Build phases

Build one level, learn it, then build the next. Don’t start a level’s lessons until you’ve passed the level before it.

- [ ] **Phase 0: Setup**

  Create the repo with .gitignore, README, CHECKLIST, ARCHITECTURE and AI\_ACTIVITY. Install Blender 5.2 LTS.

  Done when: an empty site is live on Vercel.
- [ ] **Phase 1: One lesson, end to end**

  Build only lesson 2-03 (the table): lesson page, 3D viewer, extension panel, 4 rules, result link.

  Done when: a three-legged table fails with a useful hint, a correct one passes, and the live site ticks it off.
- [ ] **Phase 2: Site and Level 1**

  Add the level map, progress, backup, review cards and 5 lessons.

  Done when: you pass Level 1 using only the site.
- [ ] **Phase 3: Level 2, modeling**

  Add 9 more lessons, the mesh rules and the Show me button.

  Done when: your brazier passes and sits in the Elemental Bound arena.
- [ ] **Phase 4: Levels 3 and 4**

  Add UV, material, light and camera rules, plus side-by-side self-checks.

  Done when: the textured brazier has a portfolio render.
- [ ] **Phase 5: Levels 5 and 6**

  Add character, bone and weight rules.

  Done when: your fighter bends at the elbows and knees without breaking.
- [ ] **Phase 6: Levels 7 and 8**

  Add keyframe and export rules.

  Done when: your fighter idles, walks and attacks in Unity.
- [ ] **Phase 7: Share it (optional)**

  Submit the extension to Blender’s extension site and let friends test Level 1.

  Done when: someone else passes Level 1 without your help.

## Risks

| Risk | Fix |
| --- | --- |
| AI writes wrong steps, and you can’t tell because you’re the beginner | Every exercise needs a Python solution script that passes its own checks in Blender 5.2. Every lesson links its manual page. You do each lesson before it’s marked done |
| You spend months building and never learn Blender | Follow the build-then-learn rule above, and use the free courses below from day one |
| AI uses old Blender code | Blender 5.0 [removed `Action.fcurves`](https://docs.blender.org/api/5.0/change_log.html), so many older animation scripts fail. Point the AI at the 5.2 API docs and test every rule in 5.2 |
| Checks fail good work | Test each rule against a correct scene and a broken one. Allow tolerances, never exact vertex counts |
| Your PC is weak for 3D | Vega 8 is newer than the [minimum AMD generation](https://www.blender.org/download/requirements/), but Blender wants 2 GB of video memory. Give the iGPU 2 GB in BIOS if yours allows it. Use EEVEE by default and plan on slow CPU renders in Cycles |
| Copying other people’s tutorials | Write original steps and models. Link to outside material, don’t paste it |

**Free courses to use now**

- [CG Boost: Blender for Beginners](https://cgboost.com/courses/free-blender-beginners-course): 15 tutorials, about 5 hours
- [CG Cookie: Blender Basics 4.5 LTS](https://cgcookie.com/courses/blender-basics-an-introduction-to-blender-3d-4-5-lts)
- [Blender Guru: beginner series](https://BlenderGuru.com/tutorials/2022/1/27/how-to-use-blender)

Some were recorded in older versions, so a few buttons will have moved.

## Starter prompt

Paste this into Claude Code in an empty folder, with this plan saved beside it as `PLAN.md`:

```text
ponytail full

Read PLAN.md fully before anything else. We are building Blearn: a free site that teaches Blender 5.2 LTS, plus a Blender extension that checks my exercises.

goal: Phase 0 and Phase 1 only. Do not start Phase 2.

Before code:
1. Create .gitignore, README.md, CHECKLIST.md (phases, bugs, suggestions), ARCHITECTURE.md and AI_ACTIVITY.md.
2. Clone https://github.com/Dnggr/rulve into a separate folder as reference. Reuse its srs.ts, backup.ts, ui.tsx, SiteNav.tsx and the Three.js setup from CubeView.tsx. Do not rewrite what already works.
3. Show me the folder structure and wait for my OK.

Folder layout:
  web/         Next.js site (set as the Vercel root directory)
  extension/   Blender extension
  lessons/     one JSON file per lesson, the only source for text and checks
  solutions/   one Python script per lesson that builds the correct model

Rules:
- Next.js: read node_modules/next/dist/docs before writing code.
- Blender: use the 5.2 Python API only. Action.fcurves no longer exists.
- A build script copies lessons/ into web/ and extension/. Never edit the copies.
- Each solution script also exports the .glb files for the 3D viewer.
- Checks must work in Object Mode and Edit Mode, and never change my scene.
- Test every rule with Blender in background mode against one correct and one broken scene.
- No backend, login, database or AI calls.
- Link the Blender Manual page in every lesson. If you are unsure of a hotkey or menu, mark it VERIFY instead of guessing.

Phase 1 is done when:
- a three-legged table fails lesson 2-03 with a useful hint
- a correct table passes
- "Send to site" opens the deployed site and ticks the lesson

Finish by updating CHECKLIST.md and AI_ACTIVITY.md, then give me a zip of the project and the extension .zip.
```

## Sources

- [rulve source code](https://github.com/Dnggr/rulve)
- [Blender 5.2 LTS release page](https://www.blender.org/releases/5-2/)
- [Blender hardware requirements](https://www.blender.org/download/requirements/)
- [How to create Blender extensions](https://docs.blender.org/manual/en/5.1/advanced/extensions/getting_started.html)
- [Blender Python API change log, 4.5 to 5.0](https://docs.blender.org/api/5.0/change_log.html)
- [Chrome Local Network Access](https://developer.chrome.com/blog/local-network-access)
