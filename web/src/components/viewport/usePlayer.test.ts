import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getLesson, LESSONS } from "../../lib/allLessons";
import { buildTimeline, isAtEnd } from "../../lib/timeline";
import { createPlayer, startPlayer } from "./usePlayer";

const lesson = getLesson("2-03-extrude")!;
const leg = buildTimeline(lesson, lesson.hotspots.find((h) => h.id === "leg")!)!;

/** requestAnimationFrame by hand, 20 ms a frame. */
let frames: Map<number, FrameRequestCallback>;
let now: number;
const run = (seconds: number) => {
  for (let i = 0; i < Math.round(seconds * 50) && frames.size > 0; i++) {
    now += 20;
    const due = [...frames.values()];
    frames.clear();
    due.forEach((callback) => callback(now));
  }
};

beforeEach(() => {
  frames = new Map();
  now = 0;
  let id = 0;
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
    frames.set(++id, callback);
    return id;
  });
  vi.stubGlobal("cancelAnimationFrame", (handle: number) => frames.delete(handle));
  vi.stubGlobal("performance", { now: () => now });
});
afterEach(() => vi.unstubAllGlobals());

/** A player with everything it said. */
function watch(repeats = true, inSteps = false) {
  const player = createPlayer(leg, { repeats, inSteps });
  const states: string[] = [];
  const seen: [number, boolean][] = [];
  player.onChange(({ status, index }) => states.push(`${status} ${index}`));
  player.subscribe((seconds, repeating) => seen.push([seconds, repeating]));
  return { player, states, seen };
}

describe("createPlayer", () => {
  it("waits at the first frame, and tells a new listener where it is at once", () => {
    const { player, seen } = watch();
    expect(player.state()).toMatchObject({ status: "idle", index: 0 });
    expect(seen).toEqual([[0, false]]);
    expect(frames.size).toBe(0);
  });

  it("plays every action, repeats the main one, then is done and asks for no more frames", () => {
    const { player, states, seen } = watch();
    player.play();
    run(60);
    // one report per change, not per frame
    expect(states).toEqual(["playing 0", "playing 1", "playing 2", "playing 3", "playing 4", "repeating 4", "done 4"]);
    expect(seen.some(([, repeating]) => repeating)).toBe(true);
    expect(seen.at(-1)).toEqual([leg.duration, false]);
    expect(frames.size).toBe(0);
  });

  it("skips the repeats when asked to", () => {
    const { player, states } = watch(false);
    player.play();
    run(60);
    expect(states.at(-1)).toBe("done 4");
    expect(states.join()).not.toContain("repeating");
  });

  it("pauses and goes on from the same place, also in a repeat", () => {
    const { player, seen } = watch();
    player.play();
    run(2);
    player.pause();
    const [paused] = seen.at(-1)!;
    expect(player.state()).toMatchObject({ status: "paused", index: 1 });
    expect(frames.size).toBe(0);
    now += 60_000;
    player.play();
    run(0.1);
    expect(seen.at(-1)![0]).toBeLessThan(paused + 0.2);
    run(9);
    expect(player.state().status).toBe("repeating");
    player.pause();
    expect(player.state().status).toBe("paused");
    expect(seen.at(-1)![1]).toBe(true);
    player.play();
    expect(player.state().status).toBe("repeating");
  });

  it("seek pauses, is clamped, and works from every state", () => {
    const { player, seen } = watch();
    player.play();
    run(1);
    player.seek(5);
    expect(player.state()).toMatchObject({ status: "paused", index: 3 });
    expect(frames.size).toBe(0);
    player.seek(-3);
    expect(seen.at(-1)).toEqual([0, false]);
    player.seek(99, true);
    expect(seen.at(-1)).toEqual([leg.duration, false]);
    expect(player.state()).toMatchObject({ status: "paused", index: 4 });
    // from the end, play starts again
    player.play();
    expect(player.state()).toMatchObject({ status: "playing", index: 0 });
    run(60);
    expect(player.state().status).toBe("done");
    player.seek(2);
    expect(player.state()).toMatchObject({ status: "paused", index: 1 });
  });

  it("is done when it is taken to the end, without the repeats", () => {
    const { player, states, seen } = watch();
    player.play();
    run(1);
    player.seek(leg.duration);
    expect(player.state()).toMatchObject({ status: "done", index: 4 });
    expect(seen.at(-1)).toEqual([leg.duration, false]);
    expect(frames.size).toBe(0);
    expect(states.join()).not.toContain("repeating");
    // a little before the end is not the end
    player.seek(leg.duration - 0.01);
    expect(player.state()).toMatchObject({ status: "paused", index: 4 });
  });

  it("waits at the end while the bar is held there, and is done when it is let go", () => {
    const { player } = watch();
    player.play();
    player.seek(leg.duration, true);
    expect(player.state()).toMatchObject({ status: "paused", index: 4 });
    // dragged back, and to the end again
    player.seek(2, true);
    expect(player.state()).toMatchObject({ status: "paused", index: 1 });
    player.seek(99, true);
    expect(player.state().status).toBe("paused");
    player.seek(99);
    expect(player.state()).toMatchObject({ status: "done", index: 4 });
    // let go anywhere else, it waits there
    player.seek(2);
    expect(player.state()).toMatchObject({ status: "paused", index: 1 });
  });

  /** The times of some parts add up to 7.200000000000001. At its end the browser's slider then says 7.2. */
  const saidBySlider = (seconds: number) => Number(seconds.toPrecision(12));

  it.each(LESSONS.map((each) => [each.id, each] as const))("is done when the bar of any part is dragged to its end: %s", (_, each) => {
    for (const hotspot of each.hotspots) {
      const timeline = buildTimeline(each, hotspot);
      if (!timeline) continue;
      for (const options of [{ repeats: true, inSteps: false }, { repeats: false, inSteps: true }]) {
        const player = createPlayer(timeline, options);
        const listener = vi.fn();
        player.subscribe(listener);
        const end = saidBySlider(timeline.duration);
        player.seek(end, true);
        expect(player.state(), hotspot.id).toMatchObject({ status: "paused", index: timeline.actions.length - 1 });
        expect(isAtEnd(timeline, end), hotspot.id).toBe(true);
        player.seek(end);
        expect(player.state(), hotspot.id).toMatchObject({ status: "done", index: timeline.actions.length - 1 });
        expect(listener, hotspot.id).toHaveBeenLastCalledWith(timeline.duration, false);
        // Play starts again from there, also when the learner only waited at the end.
        player.seek(end, true);
        player.play();
        expect(player.state(), hotspot.id).toMatchObject({ status: "playing", index: 0 });
        player.stop();
      }
    }
  });

  it("replay starts again from any state", () => {
    const { player } = watch();
    player.play();
    run(60);
    player.replay();
    expect(player.state()).toMatchObject({ status: "playing", index: 0 });
    run(3);
    player.replay();
    expect(player.state()).toMatchObject({ status: "playing", index: 0 });
    expect(frames.size).toBe(1);
  });

  it("goes on where it was after the tab was in the background", () => {
    const { player, seen } = watch();
    player.play();
    run(1);
    now += 60_000;
    run(0.02);
    expect(seen.at(-1)![0]).toBeLessThan(1.2);
  });

  it("stop asks for no more frames, and a listener that left hears nothing", () => {
    const player = createPlayer(leg, { repeats: true, inSteps: false });
    const listener = vi.fn();
    const leave = player.subscribe(listener);
    leave();
    player.play();
    run(1);
    expect(listener).toHaveBeenCalledTimes(1);
    player.stop();
    expect(frames.size).toBe(0);
  });
});

describe("with less motion", () => {
  const calm = () => watch(false, true);
  /** the times on the bar, each once */
  const stops = (seen: [number, boolean][]) => [...new Set(seen.map(([seconds]) => Math.round(seconds * 1000) / 1000))];
  const ends = leg.actions.map(({ end }) => Math.round(end * 1000) / 1000);

  it("goes from the end of one action to the end of the next, and stops at the end", () => {
    const { player, states, seen } = calm();
    player.play();
    run(60);
    expect(stops(seen)).toEqual(ends);
    expect(states).toEqual(["playing 0", "playing 1", "playing 2", "playing 3", "playing 4", "done 4"]);
    expect(frames.size).toBe(0);
  });

  it("gives each action as long as it takes with motion", () => {
    const { player } = calm();
    player.play();
    run(leg.actions[0].end - 0.1);
    expect(player.state().index).toBe(0);
    run(0.2);
    expect(player.state().index).toBe(1);
  });

  it("is done at the end, but not in the last action before that", () => {
    const { player } = calm();
    player.seek(leg.actions[4].start);
    expect(player.state()).toMatchObject({ status: "paused", index: 4 });
    player.seek(leg.duration);
    expect(player.state()).toMatchObject({ status: "done", index: 4 });
  });

  it("shows the end of the action that the bar is dragged to", () => {
    const { player, seen } = calm();
    player.seek(leg.actions[2].start);
    expect(player.state()).toMatchObject({ status: "paused", index: 2 });
    expect(seen.at(-1)![0]).toBeCloseTo(leg.actions[2].end, 3);
  });
});

describe("startPlayer", () => {
  const part = (id: string) => buildTimeline(lesson, lesson.hotspots.find((h) => h.id === id)!)!;

  it.each([
    ["motion", { repeats: true, inSteps: false }],
    ["less motion", { repeats: false, inSteps: true }],
  ])("plays a part that was opened by itself, with %s", (_, options) => {
    const player = createPlayer(part("leg"), options);
    const listener = vi.fn();
    startPlayer(player, true, listener);
    expect(listener).toHaveBeenLastCalledWith({ status: "playing", index: 0 });
    run(2);
    expect(listener).toHaveBeenLastCalledWith({ status: "playing", index: 1 });
  });

  it("waits while there is no picture", () => {
    const player = createPlayer(part("leg"), { repeats: true, inSteps: false });
    startPlayer(player, false, vi.fn());
    expect(player.state().status).toBe("idle");
    expect(frames.size).toBe(0);
  });

  it("stops when the part is closed or the screen changes, and says nothing after that", () => {
    const player = createPlayer(part("leg"), { repeats: true, inSteps: false });
    const listener = vi.fn();
    const leave = startPlayer(player, true, listener);
    run(1);
    leave();
    const calls = listener.mock.calls.length;
    expect(frames.size).toBe(0);
    run(5);
    expect(listener).toHaveBeenCalledTimes(calls);
  });

  it("only the new part plays after another number is tapped", () => {
    const [leg, foot] = ["leg", "foot"].map((id) => createPlayer(part(id), { repeats: true, inSteps: false }));
    const leave = startPlayer(leg, true, vi.fn());
    run(2);
    leave();
    startPlayer(foot, true, vi.fn());
    expect(frames.size).toBe(1);
    run(2);
    expect(foot.state()).toMatchObject({ status: "playing", index: 1 });
    expect(frames.size).toBe(1);
  });
});
