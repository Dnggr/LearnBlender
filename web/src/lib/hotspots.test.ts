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
});
