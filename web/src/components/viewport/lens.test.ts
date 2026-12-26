import { describe, expect, it } from "vitest";
import { FLAT, LENS, lensAt } from "./lens";

/** How large a thing of 1 m is on a picture of height 1, that far behind the point the camera looks at. */
const sizeOf = (flat: number, behind: number) => {
  const { fov, away } = lensAt(flat);
  return 1 / (2 * Math.tan((fov * Math.PI) / 360) * (8 * away + behind));
};

describe("lensAt", () => {
  it("is the ordinary lens at 0", () => {
    expect(lensAt(0).fov).toBeCloseTo(LENS, 9);
    expect(lensAt(0).away).toBe(1);
  });

  it("keeps the size of what the camera looks at all the way", () => {
    for (const flat of [0.1, 0.5, 0.9, 1]) expect(sizeOf(flat, 0)).toBeCloseTo(sizeOf(0, 0), 9);
  });

  it("draws far things as large as near ones at 1, and less so on the way there", () => {
    const loss = (flat: number) => 1 - sizeOf(flat, 3) / sizeOf(flat, 0);
    expect(loss(0)).toBeGreaterThan(0.25);
    expect(loss(1)).toBeLessThan(0.005); // less than a pixel on a model of 200
    const losses = [0, 0.25, 0.5, 0.75, 1].map(loss);
    expect([...losses].sort((a, b) => b - a)).toEqual(losses);
  });

  it("is for the views straight at a side, as Blender has it", () => {
    expect(FLAT).toEqual({ above: 0, below: 0, front: 1, right: 1, top: 1, bottom: 1 });
  });
});
