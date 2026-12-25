import { describe, expect, it } from "vitest";
import { spread, type Point } from "./spread";

const room = { width: 360, height: 280 };
const gaps = (points: Point[]) => points.flatMap((a, i) => points.slice(i + 1).map((b) => Math.hypot(a.x - b.x, a.y - b.y)));
const moved = (before: Point[], after: Point[]) => before.map((p, i) => Math.hypot(p.x - after[i].x, p.y - after[i].y));
/** The numbers of the door (2-04, step 6) on a phone, in pixels. */
const door: Point[] = [
  { x: 188, y: 73 }, { x: 157, y: 69 }, { x: 154, y: 136 }, { x: 187, y: 112 }, { x: 187, y: 192 }, { x: 229, y: 136 },
];

describe("spread", () => {
  it("leaves points alone that are far enough apart", () => {
    const points = [{ x: 50, y: 50 }, { x: 94, y: 50 }, { x: 50, y: 200 }];
    expect(spread(points, 44, room)).toEqual(points);
    expect(spread([], 44, room)).toEqual([]);
  });

  it("moves two that are too close apart along the line between them, each the same way", () => {
    expect(spread([{ x: 100, y: 100 }, { x: 130, y: 100 }], 44, room)).toEqual([{ x: 93, y: 100 }, { x: 137, y: 100 }]);
  });

  it("gives every number of the door its own room, and keeps each near its part", () => {
    expect(Math.min(...gaps(door))).toBeLessThan(44);
    const after = spread(door, 44, room);
    expect(Math.min(...gaps(after))).toBeGreaterThanOrEqual(43.9);
    expect(Math.max(...moved(door, after))).toBeLessThan(22);
  });

  it("separates points in the same place, and always in the same way", () => {
    const same = Array.from({ length: 6 }, () => ({ x: 180, y: 140 }));
    const after = spread(same, 44, room);
    expect(Math.min(...gaps(after))).toBeGreaterThanOrEqual(43.9);
    expect(spread(same, 44, room)).toEqual(after);
  });

  it("does not push a point out of the picture", () => {
    const after = spread([{ x: 24, y: 24 }, { x: 40, y: 30 }, { x: 30, y: 50 }], 44, room);
    expect(Math.min(...gaps(after))).toBeGreaterThanOrEqual(43.9);
    for (const { x, y } of after) expect(Math.min(x, y)).toBeGreaterThanOrEqual(22);
  });

  it("does not pull a point into the picture that is outside it", () => {
    expect(spread([{ x: -80, y: 500 }, { x: 100, y: 100 }], 44, room)[0]).toEqual({ x: -80, y: 500 });
  });
});
