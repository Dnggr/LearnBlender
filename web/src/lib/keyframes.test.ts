import { describe, expect, it } from "vitest";
import type { Clip } from "./clip";
import { GRAPH_LINE, layoutOf, LINE, MARKERS, NUMBERS, pictureOf, spanOf, timelineInWords } from "./keyframes";
import { LESSONS } from "./allLessons";
import type { Lesson, Step } from "./lessons";

const clip: Clip = { frames: [[1, "low"], [33, "low"]], end: 32, keys: [1, 9, 33] };
const lesson = (...steps: Partial<Step>[]) => ({ steps }) as Lesson;

describe("the picture of the Timeline", () => {
  it("has the same frames and the same height in every step of a lesson", () => {
    const layout = layoutOf(lesson({}, { timeline: { start: 1, end: 250, keys: [] } }, { timeline: { start: 1, end: 48, keys: [1, 49] } }))!;
    expect(layout).toEqual({ first: 1, last: 49, height: LINE + 8 });
    expect(spanOf(layout, { start: 1, end: 48, keys: [] }, clip)).toEqual([1, 49]);
    // The scene of a new file is far longer than what the lesson makes.
    expect(spanOf(layout, { start: 1, end: 250, keys: [] }, null)).toEqual([1, 250]);
    expect(layoutOf(lesson({}))).toBeNull();
    // The line of the markers has its room from the first step on.
    expect(layoutOf(lesson({ timeline: { keys: [1, 9] } }, { timeline: { keys: [1, 9], markers: [{ frame: 5, name: "Attack" }] } }))!.height).toBe(LINE + 8 + MARKERS);
  });

  it("takes the frames of a clip that no step stands for", () => {
    expect(spanOf(null, undefined, clip)).toEqual([1, 33]);
    expect(pictureOf(clip)).toEqual({ start: 1, end: 32, keys: [1, 9, 33] });
  });

  it("has room for every line and every frame of the lessons", () => {
    const drawn = LESSONS.filter(({ steps }) => steps.some((step) => step.timeline));
    expect(drawn.length).toBeGreaterThan(0);
    for (const { id, steps } of drawn) {
      const layout = layoutOf(LESSONS.find((one) => one.id === id)!)!;
      for (const { id: step, timeline, graph } of steps) {
        if (!timeline) continue;
        const [first, last] = spanOf(layout, timeline, null);
        for (const frame of [timeline.frame, timeline.start, timeline.end, ...timeline.keys]) if (frame !== undefined) expect(frame >= first && frame <= last, `${id} ${step}: ${frame}`).toBe(true);
        const lines = timeline.rows?.length ?? 1;
        expect(layout.height + (graph ? NUMBERS : 0), `${id} ${step}`).toBeGreaterThanOrEqual(lines * (graph ? GRAPH_LINE : LINE));
      }
    }
  });

  it("says in words what it shows", () => {
    expect(timelineInWords({ frame: 19, start: 1, end: 96, keys: [1, 19, 61], selected: [61], holds: [[19, 61]] }, false)).toBe(
      "Timeline from 1 to 96. The playhead is at 19. Keyframes at the frames 1, 19, 61. Selected: frame 61. Nothing moves from 19 to 61.",
    );
    expect(timelineInWords({ keys: [], markers: [{ frame: 12, name: "Attack" }] }, false)).toContain("Marker Attack at 12.");
    expect(timelineInWords({ keys: [], rows: [{ name: "Coin", depth: 0, open: true }, { name: "X Location", depth: 1, axis: "x", hidden: true }] }, true)).toBe("Graph Editor. No keyframes. Coin: open. X Location: hidden.");
    expect(timelineInWords({ keys: [], rows: [{ name: "Coin", depth: 0, open: false, point: "arrow" }], point: ["view", 12] }, true)).toBe("Graph Editor. No keyframes. Coin: closed, its arrow is used in this step. The menu View is used in this step. The keyframe at 12 is used in this step.");
  });
});
