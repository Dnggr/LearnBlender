import { describe, expect, it } from "vitest";
import type { Build } from "./build";
import { turnsBetween, withTurns } from "./turns";

type Point = [number, number, number];
const box = (low: Point, high: Point): Point[] => [0, 1, 2, 3, 4, 5, 6, 7].map((i) => [i & 1 ? high[0] : low[0], i & 2 ? high[1] : low[1], i & 4 ? high[2] : low[2]]);
const sides = (first: number) => [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]].map((face) => face.map((vertex) => vertex + first));
/** Turned around an upright line through `at`, in degrees. */
const turned = (points: Point[], degrees: number, at: [number, number] = [0, 0]): Point[] => {
  const [sin, cos] = [Math.sin((degrees * Math.PI) / 180), Math.cos((degrees * Math.PI) / 180)];
  return points.map(([x, y, z]) => [at[0] + (x - at[0]) * cos - (y - at[1]) * sin, at[1] + (x - at[0]) * sin + (y - at[1]) * cos, z]);
};
const moved = (points: Point[], by: Point): Point[] => points.map((point) => point.map((value, axis) => value + by[axis]) as Point);
const plank = box([-1, -0.1, 0], [1, 0.1, 0.2]);
const knob = box([0.9, 0.1, 0.2], [1, 0.2, 0.3]);
const build = (from: Point[], to: Point[]): Build => ({ v: 1, faces: Array.from({ length: from.length / 8 }, (_, i) => sides(i * 8)).flat(), groups: {}, shapes: { from: from.flat(), to: to.flat() } }) as unknown as Build;
/** The points half way, or at another part of the way. */
const at = (from: Point[], to: Point[], mix = 0.5) => {
  const made = build(from, to);
  const [start, end] = [made.shapes.from, made.shapes.to];
  const straight = Float32Array.from(start, (value, i) => value + (end[i] - value) * mix);
  const all = withTurns(straight, turnsBetween(made, "from", "to"), start, mix);
  return Array.from({ length: from.length }, (_, i) => Array.from(all.slice(i * 3, i * 3 + 3)));
};
const near = (found: number[][], wanted: Point[]) => found.forEach((point, i) => point.forEach((value, axis) => expect(value, `point ${i}`).toBeCloseTo(wanted[i][axis], 4)));

describe("turns between two shapes", () => {
  it("turns a part and does not shrink it", () => {
    near(at(plank, turned(plank, 90)), turned(plank, 45));
    near(at(plank, turned(plank, 170), 0.25), turned(plank, 42.5));
  });

  it("turns all parts of an object together, around the line that stays where it is", () => {
    const thing = [...plank, ...knob];
    // As a door on its hinge.
    near(at(thing, turned(thing, 90, [-1, 0])), turned(thing, 45, [-1, 0]));
  });

  it("goes straight to a place that is far away while it turns", () => {
    near(at(plank, moved(turned(plank, 90), [4, 0, 1])), moved(turned(plank, 45), [2, 0, 0.5]));
  });

  it("changes the size on the way", () => {
    const small = turned(plank, 90).map((point) => point.map((value) => value / 2) as Point);
    // Its middle is 0.1 high at the start and 0.05 at the end.
    near(at(plank, small), moved(turned(plank, 45).map(([x, y, z]) => [x * 0.75, y * 0.75, (z - 0.1) * 0.75]), [0, 0, 0.075]));
  });

  it("leaves alone what turns only a little, what changes its form, and what stays", () => {
    const bent = plank.map(([x, y, z]) => [x, y, z + x / 2] as Point);
    for (const end of [plank, moved(plank, [1, 2, 3]), turned(plank, 10), turned(bent, 90)]) {
      expect(turnsBetween(build(plank, end), "from", "to")).toEqual([]);
    }
    const [still, turns] = [moved(plank, [0, 5, 0]), turned(plank, 90)];
    near(at([...still, ...plank], [...still, ...turns]).slice(0, 8), still);
  });

  it("leaves a rig alone: its body bends, and would lose what it holds", () => {
    const rigged = { ...build(plank, turned(plank, 90)), rig: { object: "rig", body: "body", bones: [] } } as unknown as Build;
    expect(turnsBetween(rigged, "from", "to")).toEqual([]);
  });
});
