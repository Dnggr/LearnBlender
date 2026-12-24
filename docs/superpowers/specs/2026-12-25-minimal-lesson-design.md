# A minimal lesson screen

## Why

The owner tried the lesson screen that came out of the "Blender look" redesign and said: "the controls is just too much complicated", "use other design in the ui teaching", then "when clicked the number its gonna play the animation automatically.. make it minimalist".

The redesign built twenty designs at once. One lesson screen now has eight tool buttons, a step timeline with nine markers, a scrub bar, key caps, three tabs, an outliner, a hold-for-more round menu, a split Compare view and three hints along the bottom. It looks like Blender, and Blender is what the learner finds confusing. A beginner follows the lesson on a phone while Blender is open on the PC: the screen must tell them one thing to do, show it, and get out of the way.

## Goals

- One thing at a time. The learner sees the model, what to do now, and how to go on.
- Tapping a numbered part plays how that part is made, at once, with no second press.
- Nothing of a lesson's content is lost: why, goal, every step with its keys, every part's animation, the common mistakes, the exercise, the check, the hints and the review cards all stay reachable.
- Works at 360 px wide and up, with keyboard alone, and with reduced motion.

## Not goals

- No change to lesson files, `build.json`, the extension, the check rules or the result link.
- No change to how the model is drawn: selected is orange, select modes, selected edges and vertices, the dashed outline of what comes next.
- No new teaching features.

## What would make it a failure

- A control on the lesson screen that a beginner has to learn before they can follow the lesson.
- A step the learner cannot get back to, or content that exists in the lesson file and cannot be found on the screen.
- The animation covered by a card, or starting only after a second press.

## Approaches

1. **One step at a time (chosen).** The screen is the model, the current step, Back and Next. Everything else from the redesign leaves the screen. The owner picked this: it removes the controls instead of rearranging them.
2. **Trim the current layout.** Keep tabs, timeline and tool column but drop Wire, Compare and the round menu. Fewer buttons, but still three places to look and still a copy of Blender's panels.
3. **A scrolling article** with a small picture per step. The simplest to read, but it gives up the one model the learner can turn and tap, which the owner named as the headline feature.

## The design

### The flow

A lesson is a row of screens. Next and Back walk through them in this order:

1. **Start:** the lesson's title, why it matters, the finished model turning slowly, the goal's caption. One button: Start.
2. **One screen per step.**
3. **Common mistakes:** each mistake and its fix, as plain text.
4. **Your turn:** the exercise text, the exercise's model, the starter file and the manual link, what will be checked, the hints (revealed one at a time, as now), how to check with the extension.
5. **Review:** the review cards, and the link back to the lessons.

The place in the lesson is kept as now (the learner comes back to where they were). A lesson that was passed still opens where the learner left it.

### A step screen

```
┌──────────────────────────────┐
│ ← Lessons      Step 5 of 8   │
│ ▓▓▓▓▓▓▓▓▓▓░░░░░░░            │
│                              │
│        [ 3D model ]          │
│  Edit Mode           ⟲       │
│                              │
│ Click one small square in a  │
│ corner, then hold Shift and  │
│ click the other three.       │
│  [Shift] + [Click]           │
│  Watch again                 │
│                              │
│ [ Back ]        [ Next → ]   │
└──────────────────────────────┘
```

- **Top:** a link back to the lessons, "Step 5 of 8", and a thin progress line over the whole flow. When the text is large for the window, the link is only its arrow, so the name of the screen can be read in full. Pressing "Step 5 of 8" opens a plain list of every screen of the lesson to jump to; that is the only way to jump.
- **Model:** drag to turn, pinch or wheel to zoom, as now. The camera goes to the step's own view by itself. The dashed outline of what the step makes is always on. The mode ("Object Mode", "Edit Mode") is a small plain label on the picture, because the learner must match it in Blender. A reset-view button appears only after the learner has turned the model.
- **Arriving on a step** plays the change from the step before, as now. "Watch again" under the text plays it once more. There is no other playback control for a step.
- **Text:** the step's text and its keys or menu path, large enough to read at arm's length. One step is on screen at a time.
- **Under the picture:** "Tap a number to see how that part is made." It is text, not a control. It goes away for good once the learner has tapped a number on this device.
- **Bottom:** Back and Next, always in the same place, at least 44 px high. On the last screen Next is replaced by the link back to the lessons.
- **From 1024 px wide:** the model takes the left, the text and Back and Next the right. Same parts, nothing more.

### Tapping a numbered part

- The numbers on the model are the parts. A part keeps one number through the lesson, so a step can show 1 and 5. Numbers that would overlap are moved apart, so each has its own tap area of at least 44 px.
- Tapping one plays how it is made **at once**. With reduced motion it also starts at once, moving in steps (each action shown as it is when it is done, one after another) instead of gliding.
- While a part is open, the text area shows the part's name and the action being shown, with its keys, in place of the step. The model is never covered.
- Controls while a part is open, and no others: play or pause (also by tapping the picture), a thin line that shows how far the animation is and can be dragged, and Close. When it ends: "Watch again", and for a part that belongs to a later or earlier step, "Go to step N".
- While a part is open, the bottom bar has one button, "Back to step N", in place of Back and Next ("Back to the lesson" on a screen that is not a step). A Next that does not go on would surprise a beginner. Close does the same.
- A part's "Why it works" text shows under the action when the animation has ended.

### What leaves the screen

Removed from the lesson screen and from the code, with their tests: the tool column (Wire, Ghost, Compare, Top, Front, Below, Reset as a column), the split Compare view and its handle, the round menu and holding a part, the step timeline with markers, the three tabs and the side panel, the outliner, the bottom sheet and its snap points, the floating pointing card and its placement, the three hints along the bottom, the key caps strip on the picture (the keys of a step or an action are shown with its text).

Ghost becomes always on. The views become automatic. Wireframe has no replacement.

The site's own navigation (Home, Lessons, Extension) stays on the other pages. Inside a lesson it gives way to the lesson's top line, so the lesson has one bar at the top and one at the bottom.

### Look

The dark theme, the type and the colour rule stay: orange means selected, blue means the control you are on. No new colours.

## Decided by the builder

- Component and file names, and how much of the existing player, scrub line and part card is reused.
- The exact wording of labels, in the lessons' own voice (second person, short plain sentences, sentence case).
- Whether the list of screens opens as a panel or a page-wide sheet.

## Checks that must hold

- At 360x740, 768x1024 and 1280x800: every screen of each lesson can be reached with Next and Back, by touch and by keyboard; no control is under 44 px; nothing is cut off; the model is never covered while something plays.
- Tapping a number starts its animation with no second press, also with reduced motion.
- Every key in a lesson file is shown somewhere: a test walks the lesson data and fails if a part of it has no place in the flow.
- Lesson 2-03's pictures of the model itself are unchanged.
