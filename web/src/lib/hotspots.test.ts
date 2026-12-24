import { describe, expect, it } from "vitest";
import { blenderToThree, hotspotsForStep, nearestHotspot, type Vec3 } from "./hotspots";
import { getLesson, type Hotspot } from "./lessons";

const spot = (id: string, at: Vec3, step?: string): Hotspot => ({ id, label: id, at, how: "", step });

describe("hotspots", () => {
  it("blenderToThree maps [1, 2, 3] to [1, 3, -2]", () => {
    expect(blenderToThree([1, 2, 3])).toEqual([1, 3, -2]);
  });

  it("nearestHotspot picks the closest hotspot in three.js space", () => {
    // Blender [0, -0.8, 0] is three [0, 0, 0.8]: it only looks closest if the axes are not converted.
    const spots = [spot("front", [0, -0.8, 0]), spot("top", [0, 0, 0.8]), spot("side", [0.4, 0, 0.8])];
    expect(nearestHotspot([0, 0.79, 0], spots, 0.5)?.id).toBe("top");
    expect(nearestHotspot([0.3, 0.8, 0], spots, 0.5)?.id).toBe("side");
    expect(nearestHotspot([0, 0, 0.7], spots, 0.5)?.id).toBe("front");
  });

  it("nearestHotspot returns null beyond maxDistance and for an empty list", () => {
    const spots = [spot("top", [0, 0, 0.8])];
    expect(nearestHotspot([0, 0.2, 0], spots, 0.5)).toBeNull();
    expect(nearestHotspot([0, 0.4, 0], spots, 0.5)?.id).toBe("top");
    expect(nearestHotspot([0, 0, 0], [], 0.5)).toBeNull();
  });

  it("nearestHotspot also measures to a hotspot's extra pick points", () => {
    const leg = { ...spot("leg", [-1, 0, 0]), also: [[1, 0.5, 0] as Vec3] };
    const spots = [spot("top", [0.6, 0.5, 0]), leg];
    expect(nearestHotspot([0.9, 0, -0.5], spots, 0.5)?.id).toBe("leg");
    expect(nearestHotspot([0.7, 0, -0.5], spots, 0.5)?.id).toBe("top");
    expect(nearestHotspot([1, 0.6, -0.5], [leg], 0.5)).toBeNull();
  });

  it("hotspotsForStep(null) returns all, and a step id returns only that step's hotspots", () => {
    const spots = [spot("a", [0, 0, 0], "s1"), spot("b", [0, 0, 0], "s2"), spot("c", [0, 0, 0])];
    expect(hotspotsForStep(spots, null)).toEqual(spots);
    expect(hotspotsForStep(spots, "s2").map((h) => h.id)).toEqual(["b"]);
    expect(hotspotsForStep(spots, "s9")).toEqual([]);
  });

  it("the real 2-03 lesson: every hotspot lies inside the goal model's bounding box (±0.05)", () => {
    const { hotspots } = getLesson("2-03-extrude")!;
    expect(hotspots.length).toBeGreaterThan(0);
    const box = [
      [-1, 1],
      [-0.6, 0.6],
      [0, 0.8],
    ];
    for (const h of hotspots) {
      h.at.forEach((v, axis) => {
        expect(v, `${h.id} axis ${axis}`).toBeGreaterThanOrEqual(box[axis][0] - 0.05);
        expect(v, `${h.id} axis ${axis}`).toBeLessThanOrEqual(box[axis][1] + 0.05);
      });
    }
  });

  describe("clicking the real 2-03 table", () => {
    const { hotspots } = getLesson("2-03-extrude")!;
    /** what a click on this point (in Blender coordinates) selects, with the viewer's distance */
    const pick = (at: Vec3, spots = hotspots) => nearestHotspot(blenderToThree(at), spots, 0.5)?.id ?? null;
    const range = (from: number, to: number, count: number) => Array.from({ length: count }, (_, i) => from + ((to - from) * i) / (count - 1));
    const expectAll = (points: Vec3[], id: string) => {
      expect(points.length).toBeGreaterThan(0);
      expect(points.filter((p) => pick(p) !== id).map((p) => [...p, pick(p)])).toEqual([]);
    };
    const legs = [-1, 1].flatMap((sx) => [-1, 1].map((sy) => [sx, sy]));

    it("the whole top face selects the table top", () => {
      expectAll(range(-1, 1, 41).flatMap((x) => range(-0.6, 0.6, 25).map((y): Vec3 => [x, y, 0.8])), "top");
    });

    it("the outer faces of all four legs select the leg", () => {
      const across = range(0, 0.15, 4);
      const points = legs.flatMap(([sx, sy]) =>
        range(0.12, 0.58, 12).flatMap((z) => across.flatMap((d): Vec3[] => [[sx * (1 - d), sy * 0.6, z], [sx, sy * (0.6 - d), z]])),
      );
      expectAll(points, "leg");
    });

    it("all four feet select the foot", () => {
      const across = range(0, 0.15, 4);
      expectAll(legs.flatMap(([sx, sy]) => across.flatMap((dx) => across.map((dy): Vec3 => [sx * (1 - dx), sy * (0.6 - dy), 0]))), "foot");
    });

    it("all four places where a leg meets the slab select that corner", () => {
      expectAll(legs.flatMap(([sx, sy]): Vec3[] => [[sx * 0.85, sy * 0.6, 0.7], [sx, sy * 0.6, 0.7], [sx, sy * 0.45, 0.7]]), "corner");
    });

    it("the sides and underside of the slab always select something", () => {
      const around = range(-1, 1, 21).flatMap((x) => range(-0.6, 0.6, 13).map((y): Vec3 => [x, y, 0.7]));
      expect(around.filter((p) => pick(p) === null)).toEqual([]);
    });

    it("all four orange squares of step 5 select that step's part", () => {
      const spots = hotspotsForStep(hotspots, "s5");
      for (const [sx, sy] of legs) expect(pick([sx * 0.925, sy * 0.525, 0.7], spots), `${sx} ${sy}`).toBe("corner");
    });
  });
});
