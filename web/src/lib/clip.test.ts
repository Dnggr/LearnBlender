import { describe, expect, it } from "vitest";
import { clipProblem, frameAfter, frameNumbers, shapesAt, valueNumbers, valueRange, type Clip } from "./clip";

const clip: Clip = { frames: [[1, "low"], [5, "high"], [9, "low"]], keys: [1, 5, 9] };
const curve = { label: "Z Location", axis: "z" as const, points: [[1, 0], [9, 2]] as [number, number][], keys: [{ at: [1, 0] as [number, number], right: [3, -1] as [number, number] }] };

describe("a clip", () => {
  it("starts again after its last frame", () => {
    expect([0, 1 / 24, 8 / 24, 8.5 / 24, 9 / 24, 90 / 24].map((seconds) => +frameAfter(clip, 1, seconds).toFixed(4))).toEqual([1, 2, 9, 9.5, 1, 1]);
    expect(frameAfter(clip, 4, 7 / 24)).toBeCloseTo(2);
    // With an End one frame earlier the last picture, which is the first one, does not show twice.
    expect(frameAfter({ ...clip, end: 8 }, 1, 7.5 / 24)).toBeCloseTo(8.5);
    expect(frameAfter({ ...clip, end: 8 }, 1, 8 / 24)).toBeCloseTo(1);
  });

  it("lies between two shapes, and stays at the last one", () => {
    expect(shapesAt(clip, 1)).toEqual({ from: "low", to: "high", mix: 0 });
    expect(shapesAt(clip, 6)).toEqual({ from: "high", to: "low", mix: 0.25 });
    expect(shapesAt(clip, 9.7)).toEqual({ from: "low", to: "low", mix: 0 });
    expect(shapesAt(clip, 0)).toEqual({ from: "low", to: "low", mix: 0 });
  });

  it("has numbers that are easy to read", () => {
    const long = (last: number): Clip => ({ frames: [[1, "low"], [last, "high"]], keys: [1] });
    expect(frameNumbers(long(9))).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9]);
    expect(frameNumbers(long(48))).toEqual([5, 10, 15, 20, 25, 30, 35, 40, 45]);
    expect(frameNumbers(long(120))).toEqual([20, 40, 60, 80, 100, 120]);
  });

  it("has room for its handles in the graph", () => {
    const [low, high] = valueRange([curve]);
    expect(low).toBeCloseTo(-1.36);
    expect(high).toBeCloseTo(2.36);
    expect(valueRange([{ ...curve, points: [[1, 3], [9, 3]], keys: [] }])).toEqual([2.88, 3.12]);
  });

  it("has round values beside the graph", () => {
    expect(valueNumbers([-1.36, 2.36])).toEqual([-1, 0, 1, 2]);
    expect(valueNumbers([2.88, 3.12])).toEqual([2.9, 3, 3.1]);
    expect(valueNumbers([-43, 403])).toEqual([0, 200, 400]);
  });

  it("is refused when it can't be played", () => {
    const shapes = { low: [], high: [] };
    expect(clipProblem({ ...clip, curves: [curve] }, shapes)).toBeNull();
    for (const [change, problem] of [
      [{ frames: [[1, "low"]] }, /2 shapes/],
      [{ frames: [[5, "low"], [1, "high"]] }, /in order/],
      [{ frames: [[1, "low"], [5, "toString"]] }, /not a shape/],
      [{ end: 9 }, /end before/],
      [{ keys: [12] }, /keys/],
      [{ curves: [] }, /not a list/],
      [{ curves: [{ ...curve, axis: "w" }] }, /axis/],
      [{ curves: [{ ...curve, points: [[1, 2]] }] }, /without points/],
      [{ curves: [{ ...curve, keys: [{}] }] }, /no place/],
    ] as const) expect(clipProblem({ ...clip, ...change }, shapes)).toMatch(problem);
    expect(clipProblem(null, shapes)).toMatch(/frames/);
  });
});
