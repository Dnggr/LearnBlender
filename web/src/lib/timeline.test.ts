import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { modifierFaces, parseBuild, selectionAt, shapePositions, surface, type Build } from "./build";
import { buildUrl, frameForStep, type Frame } from "./frames";
import { objectOutlines } from "./objects";
import { facePaints } from "./paint";
import { withBalls } from "./rig";
import { jointsOf, selectedParts } from "./selection";
import { getLesson, LESSONS } from "./allLessons";
import type { Hotspot } from "./lessons";
import { ACTION_SECONDS, buildTimeline, MAIN_SECONDS, neighbourTime, playAt, REPEATS, restFrame, sampleTimeline, stepChange } from "./timeline";

const lesson = getLesson("2-03-extrude")!;
const part = (id: string) => lesson.hotspots.find((h) => h.id === id)!;
const leg = buildTimeline(lesson, part("leg"))!;
const square = buildTimeline(lesson, part("square"))!;

describe("buildTimeline", () => {
  it("lays the actions of the leg one after the other", () => {
    expect(leg.actions).toHaveLength(5);
    expect(leg.main).toBe(4);
    expect(leg.actions.map((action) => action.main)).toEqual([false, false, false, false, true]);
    expect(leg.duration).toBeCloseTo(4 * ACTION_SECONDS + MAIN_SECONDS, 9);
    expect(leg.actions[0].start).toBe(0);
    for (let i = 1; i < 5; i++) expect(leg.actions[i].start).toBe(leg.actions[i - 1].end);
    expect(leg.actions[4].end).toBe(leg.duration);
  });

  it("starts from the starter shape in Object Mode, and carries over what an action leaves out", () => {
    expect(leg.actions[0].from).toEqual({ model: "slab", mode: "object", select: [], view: "above" });
    expect(leg.actions[0].to).toEqual({ model: "slab", mode: "edit", selectMode: "vertex", select: [], view: "above" });
    expect(leg.actions[2].to.view).toBe("below");
    expect(leg.actions[3].to.select).toEqual(["feet"]);
    expect(leg.actions[4].from.model).toBe("slab");
    expect(leg.actions[4].to).toEqual({ model: "table", mode: "edit", selectMode: "face", select: ["feet"], view: "below" });
    for (let i = 1; i < 5; i++) expect(leg.actions[i].from).toEqual(leg.actions[i - 1].to);
  });

  it("keeps the edited object while its faces are selected", () => {
    const text = "x";
    const make: Hotspot["make"] = [
      { text, select: ["feet"], active: "feet" },
      { text, mode: "edit", select: ["top"], main: true },
      { text, select: ["under"] },
      { text, mode: "object", select: ["top"] },
    ];
    expect(buildTimeline(lesson, { ...part("leg"), make })!.actions.map((action) => action.to.active)).toEqual(["feet", "feet", "feet", undefined]);
  });

  it("starts from the step that the part names, with its selection", () => {
    const steps = lesson.steps.map((step, i) => (i === 1 ? { ...step, model: "table", select: ["feet"], active: "feet", mode: "object" as const } : step));
    const make: Hotspot["make"] = [{ text: "x" }, { text: "x", model: "slab", main: true }];
    const { actions } = buildTimeline({ ...lesson, steps }, { ...part("leg"), from: steps[1].id, make })!;
    expect(actions[0].from).toMatchObject({ model: "table", mode: "object", select: ["feet"], active: "feet" });
    expect(actions[0].to.model).toBe("table");
    expect(actions[1].to).toMatchObject({ model: "slab", select: ["feet"], active: "feet" });
  });

  it("carries the active object over until something else is selected", () => {
    const text = "x";
    const make: Hotspot["make"] = [
      { text, select: ["top", "feet"], active: "feet" },
      { text, model: "table", main: true },
      { text, select: ["top"] },
      { text, select: ["feet"], active: "feet" },
    ];
    const { actions } = buildTimeline(lesson, { ...part("leg"), make })!;
    expect(actions[0].from.active).toBeUndefined();
    expect(actions.map((action) => action.to.active)).toEqual(["feet", "feet", undefined, "feet"]);
    expect(actions.map((action) => action.to.select)).toEqual([["top", "feet"], ["top", "feet"], ["top"], ["feet"]]);
  });

  it("carries the select mode over, and starts without one", () => {
    const [tab, press3, ...rest] = part("leg").make!;
    const make: Hotspot["make"] = [tab, { ...press3, selectMode: "edge" }, rest[0], { ...rest[1], selectMode: "face" }, rest[2]];
    // The first step's own select mode does not count: the animation starts in Object Mode.
    const steps = lesson.steps.map((step, i) => (i === 0 ? { ...step, mode: "edit" as const, selectMode: "vertex" as const } : step));
    const { actions } = buildTimeline({ ...lesson, steps }, { ...part("leg"), make })!;
    expect(actions[0].from.selectMode).toBeUndefined();
    expect(actions.map((action) => action.to.selectMode)).toEqual(["vertex", "edge", "edge", "face", "face"]);
    expect(actions[3].from.selectMode).toBe("edge");
    const without = make.map((action) => ({ ...action, selectMode: undefined }));
    for (const action of buildTimeline(lesson, { ...part("leg"), make: without })!.actions) expect(action.to.selectMode).toBeUndefined();
  });

  it("remembers the select modes a selection has been through, until something else is clicked", () => {
    const text = "Do it.";
    const make: Hotspot["make"] = [
      { text, mode: "edit", selectMode: "edge", select: ["feet"], together: true },
      { text, selectMode: "face" },
      { text, selectMode: "face" },
      { text, selectMode: "vertex" },
      { text, select: [], main: true },
    ];
    const { actions } = buildTimeline(lesson, { ...part("leg"), make })!;
    expect(actions.map((action) => action.to.passed)).toEqual([undefined, ["edge"], ["edge"], ["edge", "face"], undefined]);
    expect(actions[4].to.select).toEqual([]);
    // Only the action that says so selects at once.
    expect(actions.map((action) => action.to.together)).toEqual([true, undefined, undefined, undefined, undefined]);
  });

  it("gives every action its text and keys", () => {
    expect(leg.actions.map((action) => action.text)).toEqual(part("leg").make!.map((action) => action.text));
    expect(leg.actions[4].keys).toEqual(["E", "0.7", "Enter"]);
    expect(square.actions[4].keys).toEqual([]);
    expect(square.main).toBe(3);
  });

  it("is null for a part without make", () => {
    expect(buildTimeline(lesson, part("top"))).toBeNull();
  });

  it("gives an action the seconds it asks for", () => {
    const [first, ...rest] = part("leg").make!;
    const slow: Hotspot = { ...part("leg"), make: [{ ...first, seconds: 3 }, ...rest] };
    const { actions, duration } = buildTimeline(lesson, slow)!;
    expect(actions[0].end).toBe(3);
    expect(duration).toBeCloseTo(3 + 3 * ACTION_SECONDS + MAIN_SECONDS, 9);
  });
});

it("the red of an action stays until an action takes it away", () => {
  const lesson = getLesson("2-03-extrude")!;
  const text = "Do it";
  const make = [{ text }, { text, inwards: ["feet"] }, { text }, { text, inwards: [], main: true as const }];
  const { actions } = buildTimeline(lesson, { ...lesson.hotspots[0], make })!;
  expect(actions.map(({ to }) => to.inwards)).toEqual([undefined, ["feet"], ["feet"], []]);
});

describe("the closeup of an action", () => {
  it("stays for the actions after it, until an empty one goes back to the whole lesson", () => {
    const text = "Look.";
    const steps = lesson.steps.map((step, i) => (i === 0 ? { ...step, closeup: ["top"] } : step));
    const make = [{ text }, { text, closeup: ["feet"] }, { text }, { text, closeup: [], main: true as const }];
    const { actions } = buildTimeline({ ...lesson, steps }, { ...part("leg"), make })!;
    // A part starts with the whole lesson, also when the first step is close to something,
    expect(actions.map(({ from }) => from.closeup)).toEqual([undefined, undefined, ["feet"], ["feet"]]);
    expect(actions.map(({ to }) => to.closeup)).toEqual([undefined, ["feet"], ["feet"], []]);
    // unless its first action has a closeup. Then it does not start far away only to come close.
    const near = buildTimeline(lesson, { ...part("leg"), make: [{ text, closeup: ["feet"] }, { text, main: true }] })!;
    expect(near.actions[0].from.closeup).toEqual(["feet"]);
  });
});

describe("sampleTimeline", () => {
  it("is clamped at both ends", () => {
    expect(sampleTimeline(leg, 0)).toEqual({ index: 0, progress: 0 });
    expect(sampleTimeline(leg, -1)).toEqual({ index: 0, progress: 0 });
    expect(sampleTimeline(leg, leg.duration)).toEqual({ index: 4, progress: 1 });
    expect(sampleTimeline(leg, 99)).toEqual({ index: 4, progress: 1 });
  });

  it("finds the action a time falls in", () => {
    expect(sampleTimeline(leg, 1.59).index).toBe(0);
    expect(sampleTimeline(leg, 1.61).index).toBe(1);
    for (const [index, { start }] of leg.actions.entries()) expect(sampleTimeline(leg, start)).toEqual({ index, progress: 0 });
  });

  it("never goes back inside an action", () => {
    let last = { index: 0, progress: 0 };
    for (let seconds = 0; seconds <= leg.duration; seconds += 0.01) {
      const now = sampleTimeline(leg, seconds);
      if (now.index === last.index) expect(now.progress).toBeGreaterThanOrEqual(last.progress);
      else expect(now.index).toBe(last.index + 1);
      last = now;
    }
  });
});

describe("playAt", () => {
  const { start, end } = square.actions[square.main];
  const pass = (end - start) * 2; // at half speed

  it("plays through once, then repeats the main action at half speed, then is done", () => {
    expect(playAt(square, 1, true)).toEqual({ phase: "playing", seconds: 1 });
    expect(playAt(square, square.duration, true)).toEqual({ phase: "playing", seconds: square.duration });
    for (let i = 0; i < REPEATS; i++) {
      const half = playAt(square, square.duration + (i + 0.5) * pass, true);
      expect(half.phase).toBe("repeating");
      expect(half.seconds).toBeCloseTo((start + end) / 2, 6);
    }
    expect(playAt(square, square.duration + REPEATS * pass, true)).toEqual({ phase: "done", seconds: square.duration });
  });

  it("stays inside the main action while it repeats, also when another action follows it", () => {
    for (let clock = square.duration + 0.001; clock < square.duration + REPEATS * pass; clock += 0.05) {
      expect(sampleTimeline(square, playAt(square, clock, true).seconds).index).toBe(square.main);
    }
  });

  it("is done after one pass without the repeats", () => {
    expect(playAt(leg, leg.duration - 0.1, false).phase).toBe("playing");
    expect(playAt(leg, leg.duration, false)).toEqual({ phase: "done", seconds: leg.duration });
  });
});

describe("neighbourTime", () => {
  it("moves one action forwards or back, and stops at the ends", () => {
    const starts = leg.actions.map((action) => action.start);
    expect(neighbourTime(leg, 0, 1)).toBe(starts[1]);
    expect(neighbourTime(leg, 2, 1)).toBe(starts[2]);
    expect(neighbourTime(leg, 2, -1)).toBe(starts[1]);
    expect(neighbourTime(leg, starts[1], -1)).toBe(0);
    expect(neighbourTime(leg, 0, -1)).toBe(0);
    expect(neighbourTime(leg, starts[4], 1)).toBe(leg.duration);
    expect(neighbourTime(leg, leg.duration, 1)).toBe(leg.duration);
    expect(neighbourTime(leg, leg.duration, -1)).toBe(starts[4]);
  });

  it("does not stay where it is when a slider rounds the time a little", () => {
    const starts = leg.actions.map((action) => action.start);
    expect(neighbourTime(leg, starts[3] - 1e-9, 1)).toBe(starts[4]);
    expect(neighbourTime(leg, starts[3] + 1e-9, -1)).toBe(starts[2]);
  });
});

describe("stepChange", () => {
  const change = (id: string) => stepChange(lesson, id);

  it("goes in one action from the step before to this one", () => {
    const legs = change("s8")!;
    expect(legs.actions).toHaveLength(1);
    expect(legs.actions[0]).toMatchObject({ start: 0, end: legs.duration, main: true });
    expect([legs.actions[0].from, legs.actions[0].to]).toEqual([frameForStep(lesson, "s7"), frameForStep(lesson, "s8")]);
  });

  it("is there when only the mode, the select mode, the selection or the view changes", () => {
    for (const id of ["s4", "s5", "s6", "s7", "s9", "s10"]) expect(change(id), id).not.toBeNull();
  });

  it("is null for the first step, for a step that looks like the one before, and for no step", () => {
    for (const id of ["s1", "s2", "s3", "s11", "start"]) expect(change(id), id).toBeNull();
  });

  it("is null for a step that only changes the view when the camera is there already, as after Back from the next step", () => {
    // Step 6 looks at the slab from below, and so does step 7. Playing it would cut to the view from above first.
    expect(stepChange(lesson, "s6", frameForStep(lesson, "s7"))).toBeNull();
    expect(stepChange(lesson, "s6", frameForStep(lesson, "s5"))).not.toBeNull();
    expect(stepChange(lesson, "s6")).not.toBeNull();
    // A step that changes more than the view plays from wherever the camera is.
    expect(stepChange(lesson, "s7", frameForStep(lesson, "s8"))).not.toBeNull();
    expect(stepChange(lesson, "s8", frameForStep(lesson, "s9"))).not.toBeNull();
  });

  it("is null for a step that only changes the view when the camera is in a third one, which it would leave with a cut", () => {
    const yard = getLesson("1-01-look-around")!;
    // Back to a step from another view than the one before it. Step 20 is in the view of step 18, so 19 plays from there.
    for (const [to, from] of [["s17", "s18"], ["s18", "s19"], ["s20", "s21"]]) {
      expect(stepChange(yard, to, frameForStep(yard, from)), `${from} to ${to}`).toBeNull();
      const before = yard.steps[yard.steps.findIndex(({ id }) => id === to) - 1].id;
      expect(stepChange(yard, to, frameForStep(yard, before)), `Next to ${to}`).not.toBeNull();
    }
  });

  it("starts from where the camera is when the learner arrives, and from the view of the step before with Watch again", () => {
    expect(stepChange(lesson, "s8", frameForStep(lesson, "s9"))!.actions[0].fromHere).toBe(true);
    expect(stepChange(lesson, "s8")!.actions[0].fromHere).toBeUndefined();
  });

  it("is new every time, because a new timeline is what makes the player start again", () => {
    expect(change("s8")).not.toBe(change("s8"));
  });

  it("ends on the frame of its step in every lesson", () => {
    for (const each of LESSONS) {
      for (const { id } of each.steps) {
        const found = stepChange(each, id);
        if (found) expect(found.actions[0].to).toEqual(frameForStep(each, id));
      }
    }
  });
});

describe("restFrame", () => {
  it("is the step's frame while no part with an animation is open", () => {
    const frame = frameForStep(lesson, "s6");
    expect(restFrame(null, frame)).toBe(frame);
  });

  it("is what the part's animation ends with, so the picture does not go back to the step under the part's text", () => {
    const crates = getLesson("1-02-move-rotate-scale")!;
    const small = buildTimeline(crates, crates.hotspots.find((h) => h.id === "small")!)!;
    // Step 19 has the red crate selected, and the part is about the yellow one.
    const step = frameForStep(crates, "s19");
    expect(step).toMatchObject({ model: "dragged", select: ["red"], active: "red" });
    expect(restFrame(small, step)).toMatchObject({ model: "small", mode: "object", select: ["yellow"], active: "yellow" });
    expect(restFrame(leg, frameForStep(lesson, "s10"))).toBe(leg.actions[4].to);
  });
});

/**
 * Everything the viewer draws of a frame, worked out from the build and not from names: where the vertices are, the
 * paint of each face, the lines and points of Edit Mode, what is orange, the lines round objects, and the camera.
 * Two frames with the same text look the same. Only the width of an orange edge is left out: it is wider in edge mode
 * than in face mode, which nobody sees on a small face.
 */
function picture(build: Build, frame: Frame): string {
  const positions = shapePositions(build, frame.model);
  const drawn: unknown[] = [Array.from(positions), build.paints ? facePaints(build, frame.model) : null, frame.mode, frame.view, frame.turn ?? 0, frame.pan ?? null];
  // Smooth shading shows in every mode, and seams are red lines in Edit Mode.
  drawn.push(build.smooth?.includes(frame.model) ?? false, frame.mode === "edit" ? (build.seams?.[frame.model] ?? null) : null);
  // The objects that show only as lines, such as a domain.
  drawn.push(build.wire?.[frame.model] ?? []);
  // The red of Face Orientation.
  drawn.push(frame.inwards ?? []);
  // The colors of Weight Paint, and the outlines of the body and of the bones.
  if (frame.mode === "weight") drawn.push(build.weights?.[frame.model] ?? null);
  if (build.rig && frame.mode === "object") drawn.push([...frame.select].sort(), frame.select.length > 1 ? frame.active : null);
  else if (frame.mode === "object") drawn.push(build.objects ? objectOutlines(build, frame, frame, 0) : "one line around the model");
  else {
    const plain = modifierFaces(build, frame.model);
    const mesh = surface(build, positions, plain);
    drawn.push([...plain]);
    const select = build.rig ? withBalls(build.rig, frame) : frame.select;
    if (frame.selectMode) drawn.push(selectedParts(build, mesh, jointsOf(build, positions, mesh), frame, frame, 0));
    else drawn.push([...selectionAt(build, select, select, 0)].filter(([face, amount]) => amount > 0 && mesh.faces.includes(face)).sort());
  }
  return JSON.stringify(drawn);
}

describe("every step of every lesson", () => {
  const publicDir = fileURLToPath(new URL("../../public", import.meta.url));

  it.each(LESSONS.map((each) => [each.id, each] as const))("plays, and offers Watch again, exactly when its picture differs from the step before: %s", (_, each) => {
    const build = parseBuild(JSON.parse(readFileSync(publicDir + buildUrl(each), "utf8")));
    const pictures = each.steps.map(({ id }) => picture(build, frameForStep(each, id)));
    each.steps.forEach(({ id }, i) => {
      const [before, now] = [each.steps[i - 1]?.uv, each.steps[i].uv];
      const newMap = before !== undefined && now !== undefined && JSON.stringify(before) !== JSON.stringify(now);
      const differs = i > 0 && (pictures[i] !== pictures[i - 1] || newMap);
      expect(stepChange(each, id) !== null, `step ${i + 1} (${id}) ${differs ? "changes the picture and does not play" : "plays and nothing changes"}`).toBe(differs);
    });
  });
});
