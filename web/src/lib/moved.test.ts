import { describe, expect, it } from "vitest";
import { expandMoved } from "./moved";

const box = { v: 1, faces: [[0, 1, 2], [3, 4, 5]], groups: { one: [0], two: [1] }, objects: ["one", "two"], shapes: { rest: [-1, 0, 0, 1, 0, 0, 0, 0, 0, 5, 0, 0, 6, 0, 0, 7, 0, 0] } };
const HALF = Math.SQRT1_2;

describe("expandMoved", () => {
  it("leaves a build without such shapes alone", () => expect(expandMoved(box)).toBe(box));

  it("turns an object round its middle and puts it in its place", () => {
    const built = expandMoved({ ...box, moved: { up: { from: "rest", to: { two: [0, 0, 2, HALF, 0, HALF, 0] } } } }) as { shapes: Record<string, number[]>; moved?: unknown };
    expect(built.moved).toBeUndefined();
    const points = built.shapes.up;
    expect(points.slice(0, 9)).toEqual(box.shapes.rest.slice(0, 9));
    // a quarter turn round Y brings X to -Z
    [0, 0, 3, 0, 0, 2, 0, 0, 1].forEach((value, at) => expect(points[9 + at]).toBeCloseTo(value, 6));
  });

  it("bends an object, or folds it to a point", () => {
    const built = expandMoved({ ...box, faces: [[0, 1, 2], [5, 4, 3]], moved: { bent: { from: "rest", to: { two: [1000, 0, 0, -1000, 2500, 0, 0, -2500, -3], one: [0, 0, 0.1] } } } }) as { shapes: Record<string, number[]> };
    expect(built.shapes.bent).toEqual([0, 0, 0.1, 0, 0, 0.1, 0, 0, 0.1, 1, 0, 0, 0, 2.5, 0, 0, 0, -0.003]);
  });

  it("moves one group of an object that has more than one", () => {
    const built = expandMoved({ ...box, objects: ["both"], objectGroups: { both: ["one", "two"] }, moved: { half: { from: "rest", to: { two: [1, 2, 3] } } } }) as { shapes: Record<string, number[]> };
    expect(built.shapes.half).toEqual([...box.shapes.rest.slice(0, 9), 1, 2, 3, 1, 2, 3, 1, 2, 3]);
  });

  it("says what is wrong", () => {
    for (const moved of [3, { rest: { from: "rest", to: {} } }, { up: { from: "gone", to: {} } }, { up: { from: "rest", to: { three: [0, 0, 0, 1, 0, 0, 0] } } }, { up: { from: "rest", to: { two: [0, 0, 0, 1] } } }, { up: { from: "rest", to: { two: [0, 0, 0, 0, 0, 0, 0] } } }]) {
      expect(typeof expandMoved({ ...box, moved })).toBe("string");
    }
  });
});
