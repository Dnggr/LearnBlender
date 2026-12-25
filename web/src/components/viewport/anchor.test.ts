import { describe, expect, it } from "vitest";
import type { Build } from "../../lib/build";
import { anchorOf, placeOfAnchor } from "./anchor";

// Two squares, one on the floor and one 2 m above it. The upper one moves, turns by 90 degrees and gets twice as long.
const floor = [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0];
const build: Build = {
  v: 1,
  faces: [[0, 1, 2, 3], [4, 5, 6, 7]],
  groups: { all: [0, 1] },
  shapes: { rest: [...floor, 0, 0, 2, 1, 0, 2, 1, 1, 2, 0, 1, 2], moved: [...floor, 5, 0, 2, 5, 2, 2, 4, 2, 2, 4, 0, 2] },
};

describe("a place on the model", () => {
  it("goes with its face", () => {
    const anchor = anchorOf(build, "rest", [0.5, 0.25, 2.01])!;
    const at = (mix: number) => placeOfAnchor(anchor, build.shapes.rest, build.shapes.moved, mix).map((value) => +value.toFixed(3));
    expect(at(0)).toEqual([0.5, 0.25, 2.01]);
    expect(at(1)).toEqual([4.75, 1, 2.01]);
    expect(at(0.5)[0]).toBeCloseTo(2.625);
  });

  it("stays where the model does not move, and needs a face", () => {
    const anchor = anchorOf(build, "rest", [0.2, 0.2, 0])!;
    expect(placeOfAnchor(anchor, build.shapes.rest, build.shapes.moved, 1).map((value) => +value.toFixed(3))).toEqual([0.2, 0.2, 0]);
    expect(anchorOf({ ...build, shapes: { rest: Array(24).fill(0) } }, "rest", [0, 0, 0])).toBeNull();
  });
});
