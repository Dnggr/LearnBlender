import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Clip } from "../../lib/clip";
import { createClipPlayer } from "./useClip";

const clip: Clip = { frames: [[1, "low"], [24, "high"]], keys: [1] };
let waiting: FrameRequestCallback | null = null;
let clock = 0;
const pass = (ms: number) => {
  clock += ms;
  const call = waiting;
  waiting = null;
  call?.(clock);
};

beforeEach(() => {
  clock = 0;
  vi.stubGlobal("requestAnimationFrame", (call: FrameRequestCallback) => ((waiting = call), 1));
  vi.stubGlobal("cancelAnimationFrame", () => (waiting = null));
  vi.stubGlobal("performance", { now: () => clock });
});
afterEach(() => vi.unstubAllGlobals());

describe("the player of a clip", () => {
  it("plays over and over, pauses and goes on", () => {
    const [frames, playing] = [[] as number[], vi.fn()];
    const player = createClipPlayer(clip, playing);
    player.subscribe((frame) => frames.push(+frame.toFixed(2)));
    player.play();
    player.play();
    pass(50);
    player.pause();
    pass(500);
    expect(frames).toEqual([1, 2.2]);
    player.play();
    for (let i = 0; i < 10; i++) pass(100);
    expect(frames.at(-1)).toBeCloseTo(2.2); // one second, which is all 24 frames
    expect(playing.mock.calls).toEqual([[true], [false], [true]]);
  });

  it("stands still at the frame the learner chose, and does not count the time in the background", () => {
    const [frames, playing] = [[] as number[], vi.fn()];
    const player = createClipPlayer(clip, playing);
    const leave = player.subscribe((frame) => frames.push(frame));
    player.seek(12);
    expect(playing).not.toHaveBeenCalled();
    player.play();
    pass(60_000);
    expect(frames.at(-1)).toBeCloseTo(14.4);
    player.seek(5);
    expect(waiting).toBeNull();
    leave();
    player.seek(6);
    expect(frames.at(-1)).toBe(5);
  });
});
