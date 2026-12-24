import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getLesson } from "../../lib/lessons";
import { buildTimeline } from "../../lib/timeline";
import { createPlayer } from "./usePlayer";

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
function watch(repeats = true) {
  const player = createPlayer(leg, repeats);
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

  it("says whether the time is between the ends, and always while it runs", () => {
    const { player } = watch();
    const partWay = () => player.state().partWay;
    expect(partWay()).toBe(false);
    player.seek(5);
    expect(partWay()).toBe(true);
    player.seek(leg.duration);
    expect(partWay()).toBe(false);
    player.seek(leg.duration - 0.1);
    expect(partWay()).toBe(true);
    player.seek(0);
    expect(partWay()).toBe(false);
    player.play();
    expect(partWay()).toBe(true);
    run(1);
    player.pause();
    expect(partWay()).toBe(true);
    player.play();
    run(60);
    expect(partWay()).toBe(false);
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
    player.seek(99);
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
    const player = createPlayer(leg, true);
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
