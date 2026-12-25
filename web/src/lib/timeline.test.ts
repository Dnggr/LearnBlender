import { describe, expect, it } from "vitest";
import { frameForStep } from "./frames";
import { getLesson, LESSONS, type Hotspot } from "./lessons";
import { ACTION_SECONDS, buildTimeline, MAIN_SECONDS, neighbourTime, playAt, REPEATS, sampleTimeline, stepChange } from "./timeline";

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
    expect(leg.actions[0].to).toEqual({ model: "slab", mode: "edit", select: [], view: "above" });
    expect(leg.actions[2].to.view).toBe("below");
    expect(leg.actions[3].to.select).toEqual(["feet"]);
    expect(leg.actions[4].from.model).toBe("slab");
    expect(leg.actions[4].to).toEqual({ model: "table", mode: "edit", select: ["feet"], view: "below" });
    for (let i = 1; i < 5; i++) expect(leg.actions[i].from).toEqual(leg.actions[i - 1].to);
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
    expect(actions.map((action) => action.to.selectMode)).toEqual([undefined, "edge", "edge", "face", "face"]);
    expect(actions[3].from.selectMode).toBe("edge");
    for (const action of leg.actions) expect(action.to.selectMode).toBeUndefined();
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

describe("the closeup of an action", () => {
  it("stays for the actions after it, until an empty one goes back to the whole lesson", () => {
    const text = "Look.";
    const steps = lesson.steps.map((step, i) => (i === 0 ? { ...step, closeup: ["top"] } : step));
    const make = [{ text }, { text, closeup: ["feet"] }, { text }, { text, closeup: [], main: true as const }];
    const { actions } = buildTimeline({ ...lesson, steps }, { ...part("leg"), make })!;
    // A part starts with the whole lesson, also when the first step is close to something.
    expect(actions.map(({ from }) => from.closeup)).toEqual([undefined, undefined, ["feet"], ["feet"]]);
    expect(actions.map(({ to }) => to.closeup)).toEqual([undefined, ["feet"], ["feet"], []]);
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
    const legs = change("s6")!;
    expect(legs.actions).toHaveLength(1);
    expect(legs.actions[0]).toMatchObject({ start: 0, end: legs.duration, main: true });
    expect([legs.actions[0].from, legs.actions[0].to]).toEqual([frameForStep(lesson, "s5"), frameForStep(lesson, "s6")]);
  });

  it("is there when only the mode, the selection or the view changes", () => {
    for (const id of ["s2", "s4", "s5", "s7"]) expect(change(id), id).not.toBeNull();
  });

  it("is null for the first step, for a step that looks like the one before, and for no step", () => {
    for (const id of ["s1", "s3", "s8", "start"]) expect(change(id), id).toBeNull();
  });

  it("is new every time, because a new timeline is what makes the player start again", () => {
    expect(change("s6")).not.toBe(change("s6"));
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
