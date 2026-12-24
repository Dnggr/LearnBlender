# Minimal lesson screen implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the lesson screen's many controls with one screen per step: the model, what to do now, Back and Next; tapping a numbered part plays how it is made at once.

**Architecture:** A pure function turns a lesson into a row of screens (start, one per step, mistakes, your turn, review). `LessonView` shows one screen at a time around the existing viewer, which keeps drawing the model exactly as now. The part animation moves from a floating card into the text area. Everything the redesign added around the viewer (tool column, Compare, round menu, timeline, tabs, outliner, sheet, pointing card) is deleted.

**Tech stack:** Next.js, React, Tailwind, Three.js, Vitest. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-25-minimal-lesson-design.md`. Read it whole; it is the authority. The earlier spec `docs/superpowers/specs/2026-12-24-blender-look-design.md` still holds for colours, type and how the model is drawn, and no longer holds for layout and controls.

## Global constraints

- Lesson files, `build.json`, the extension, check rules, the result link and `PLAN.md` are not changed.
- How the model is drawn is not changed: `web/src/components/viewport/model.ts`, `drawing.ts`, `pickedEdges.ts`, `web/src/lib/build.ts`, `selection.ts`, `timeline.ts` keep their behaviour. Lesson 2-03's pictures of the model itself stay identical.
- Colours only from `web/src/lib/ui/colors.ts` and the existing tokens: orange `#ff9a2e` means selected, blue `#4772b3` means the control you are on. No new colours, no blur, gradients or glow.
- Every control is at least 44 px in both directions, reachable by Tab, with a visible focus ring, and named for screen readers.
- Works at 360 px wide and up. Checked at 360x740, 360x640, 768x1024, 1024x768 and 1280x800.
- Reduced motion: nothing glides; a part's animation still starts at once and moves in steps.
- Wording: second person, short plain sentences, sentence case, no dashes used as punctuation.
- No personal names or email addresses anywhere. Never push. Never deploy.
- `npm` needs the local Node folder at the front of `PATH` (the exact line is in each task's brief). `web/node_modules` in a working copy is a link: never run `npm install` or `npm ci`. `npm run build` fails inside a working copy for that reason; use the dev server for browser checks and do not commit a workaround.
- Look at the work in a browser before reporting and open the screenshots.

## Review focus

1. **A saved place from before this change** (a step id in the browser's storage, or a lesson already passed): the lesson opens on that step's screen, not on Start and not on an error.
2. **A lesson without a part of the content** (no mistakes, no cards, no `exerciseModel`, a step without keys): its screen is left out or shows what there is; Next and Back never land on an empty screen.
3. **The viewer cannot draw** (WebGL lost, or lesson and model data that do not match): every screen's text, Back and Next still work, with the existing "could not be shown" message in place of the model.
4. **Long text on a short phone** (360x640, the longest step of each lesson, browser text size 24 px): the text scrolls, Back and Next stay reachable, the model stays visible.
5. **Leaving in the middle of a part's animation** (Next, Back, Close, the list of screens, another number): the animation stops, nothing keeps playing, and the screen shows the step the learner chose.

---

### Task 1: The flow and the step screen

**Files:**
- Create: `web/src/lib/flow.ts`, `web/src/lib/flow.test.ts`
- Create: components for the screens under `web/src/components/lesson/` (names are the builder's; one file per screen kind plus the top line, the bottom bar and the list of screens)
- Modify: `web/src/components/LessonView.tsx` (becomes the flow), `web/src/components/viewport/Viewport.tsx` (only what the new screen needs), `web/src/components/SiteNav.tsx` (gives way inside a lesson), `web/src/app/globals.css`
- Reuse: `web/src/components/LessonParts.tsx`, `StepNav.tsx`, `ui.tsx`, `web/src/lib/progress.ts`, `lessonStep.ts`

**Interfaces:**
- Produces, in `web/src/lib/flow.ts`:
  - `type Screen = { kind: "start" } | { kind: "step"; stepId: string; number: number } | { kind: "mistakes" } | { kind: "exercise" } | { kind: "review" }`
  - `screensOf(lesson: Lesson): Screen[]` — start, one per step in order, then mistakes, exercise and review, each left out when the lesson has nothing for it
  - `screenAt(screens: Screen[], saved: string | null): number` — the index for a saved place (a step id, or a screen kind); 0 when there is none or it is unknown
  - `placeOf(screen: Screen): string` — what is saved for a screen; a step saves its step id, so places saved before this change still work
  - `labelOf(screen: Screen, screens: Screen[]): string` — "Step 5 of 8", "Start", "Common mistakes", "Your turn", "Review"
- Consumes: the lesson type from `web/src/lib/lessons.ts`, the saved place from `web/src/lib/progress.ts`.

- [ ] **Step 1: Write the failing tests** in `flow.test.ts`: for each lesson in `web/src/generated/lessons.json`, `screensOf` gives start, every step once and in order, then mistakes, exercise, review; a lesson object with `mistakes: []` and `cards: []` has neither screen; `screenAt` finds a step id saved by the old screen, gives 0 for `null` and for an unknown id; `placeOf` then `screenAt` returns the same index for every screen; `labelOf` gives "Step 5 of 8" for the fifth step of eight.
- [ ] **Step 2: Run them and see them fail** (`npx vitest run src/lib/flow.test.ts`).
- [ ] **Step 3: Write `flow.ts`** until they pass.
- [ ] **Step 4: Write the failing coverage test**: a test that walks one lesson's data and fails if a part of it has no place in the flow (why, goal caption, each step's text and keys, each mistake and its fix, exercise text, starter link, manual link, each check's label, each hint, each card). Render each screen and look for the text.
- [ ] **Step 5: Build the screens and the flow in `LessonView.tsx`**, as the spec's "The flow" and "A step screen" describe: the top line with the link to the lessons, the label that opens the list of screens, the thin progress line; the model; the text area; Back and Next at the bottom. From 1024 px the model is on the left and the text with Back and Next on the right. Arriving on a step plays the change from the step before, as now; "Watch again" plays it once more. The mode label stays on the picture. The dashed outline of what comes next is always on. The reset-view button appears only after the learner turned the model. Take the tool column, the timeline, the tabs, the side panel, the outliner, the sheet, the hint line, the key caps strip, Compare and the round menu off the screen in this task (their files are deleted in Task 2). Parts: for this task a tapped number may show the existing part card in the text area; Task 2 finishes it.
- [ ] **Step 6: Review focus 1 to 4** each get a test or a browser check that is written down in the report: the saved place, the lesson without mistakes and cards, the viewer that cannot draw, the long text at 360x640 and at 24 px text size.
- [ ] **Step 7: Run** `npm test` and `npm run lint` in `web/`, `npm test` and `npm run sync:check` at the root. Walk every screen of all three lessons in the browser at 360x740 and 1280x800 by touch and by keyboard; open the screenshots.
- [ ] **Step 8: Commit.**

### Task 2: A tapped number plays at once, and the old controls go

**Files:**
- Modify: `web/src/components/LessonView.tsx`, `web/src/components/PartCard.tsx` (or its replacement in `components/lesson/`), `web/src/components/viewport/{Viewport.tsx,usePlayer.ts,ScrubBar.tsx,stage.ts}`
- Delete, with their tests, once nothing uses them: `web/src/components/viewport/{ToolColumn,CompareHandle,PieMenu,PointingCard,HintLine,KeyCaps}.tsx` and `useHold.ts` (keep what the text area still uses, for example the key caps as a plain component), `web/src/components/lesson/{Outliner,Sheet,SidePanel,StepTimeline}.tsx`, `web/src/lib/{cardPlace,pie,sheet}.ts`, `frameBefore` in `web/src/lib/frames.ts`, `setCompare` and the two-halves drawing in `stage.ts`, and the styles in `globals.css` that only they used
- Modify: `ARCHITECTURE.md`, `CHECKLIST.md`, `AI_ACTIVITY.md`

**Interfaces:**
- Consumes: Task 1's flow and screens; `usePlayer` and `timeline.ts` as they are.
- Produces: no new shared interface.

- [ ] **Step 1: Write the failing tests** for the player: opening a part starts playback with no second call, with motion and with reduced motion; with reduced motion the bar moves from action to action in steps and stops at the end; closing, or choosing another screen or another part, stops it (Review focus 5).
- [ ] **Step 2: Make them pass.**
- [ ] **Step 3: The part in the text area**, as the spec's "Tapping a numbered part" describes: the part's number and name, the action being shown with its keys, play or pause (also by tapping the picture), the thin line that shows progress and can be dragged, Close; at the end "Watch again", "Why it works", and "Go to step N" when the part belongs to another step. Nothing lies over the model. Close, Back and Next return to the step the learner was on. The action line is announced once per action, not per frame; focus is never lost when the area changes.
- [ ] **Step 4: Delete the old controls** listed above and everything only they used. `npm test`, `npm run lint` and the type check must stay clean; no unused export is left behind (search for each deleted name).
- [ ] **Step 5: Lesson 2-03's model pictures are unchanged:** compare pictures of the canvas alone before and after this plan for every step and every part's actions at rest; say how many differ (must be 0), and what the comparison could not cover.
- [ ] **Step 6: Browser checks** at 360x740, 360x640, 768x1024, 1024x768 and 1280x800, all three lessons: tap every number (plays at once, model never covered, ends with "Watch again"), with reduced motion too; drag the line; leave in the middle by each of the five ways; keyboard only from the top of the page to the end of the lesson; no control under 44 px (measure); no console errors. Open the screenshots.
- [ ] **Step 7: Documents:** `ARCHITECTURE.md` describes the flow, the screens and the viewer as they now are, and no longer describes what was deleted; `CHECKLIST.md` loses the lines for deleted features and gains "try the minimal lesson screen on a real phone"; `AI_ACTIVITY.md` gets an entry in its existing format saying what was built, what was removed and why (the owner found the controls too complicated).
- [ ] **Step 8: Run** every test and lint command again, then commit.
