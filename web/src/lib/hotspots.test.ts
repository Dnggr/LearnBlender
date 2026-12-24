import { describe, expect, it } from "vitest";
import { blenderToThree, hotspotsForModel, modelForStep, nearestHotspot, stepShowing, type Vec3 } from "./hotspots";
import { getLesson, LESSONS, type Hotspot, type Lesson } from "./lessons";

const spot = (id: string, at: Vec3): Hotspot => ({ id, label: id, at, how: "" });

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

  describe("which parts a step shows", () => {
    const [slabOnly, both, goalOnly, ownStep] = [
      { ...spot("slabOnly", [0, 0, 0]), models: ["slab.glb"] },
      { ...spot("both", [0, 0, 0]), models: ["slab.glb", "goal.glb"] },
      spot("goalOnly", [0, 0, 0]),
      { ...spot("ownStep", [0, 0, 0]), models: ["slab.glb", "select.glb"], step: "s2" },
    ];
    const lesson = {
      goal: { model: "goal.glb", caption: "" },
      steps: [
        { id: "s1", text: "", model: "slab.glb" },
        { id: "s2", text: "", model: "select.glb" },
        { id: "s3", text: "", model: "goal.glb" },
      ],
      hotspots: [slabOnly, both, goalOnly, ownStep],
    } as unknown as Lesson;

    it("modelForStep gives the step's model, and the goal for a null step", () => {
      expect(["s1", "s3", null].map((id) => modelForStep(lesson, id))).toEqual(["slab.glb", "goal.glb", "goal.glb"]);
    });

    it("hotspotsForModel follows `models`, and without it means only the goal model", () => {
      expect(hotspotsForModel(lesson, "slab.glb")).toEqual([slabOnly, both, ownStep]);
      expect(hotspotsForModel(lesson, "goal.glb")).toEqual([both, goalOnly]);
    });

    it("stepShowing stays on the current step, then tries the finished model, the part's own step and any other", () => {
      expect(stepShowing(lesson, both, "s1")).toBe("s1");
      expect(stepShowing(lesson, goalOnly, "s1")).toBeNull();
      expect(stepShowing(lesson, ownStep, null)).toBe("s2");
      expect(stepShowing(lesson, slabOnly, null)).toBe("s1");
    });

    it("stepShowing keeps the model on screen during a look at another one, then tries the learner's own step", () => {
      // on step 1, with the finished model on screen because of an open card
      expect(stepShowing(lesson, both, "s1", null)).toBeNull();
      expect(stepShowing(lesson, goalOnly, "s1", null)).toBeNull();
      expect(stepShowing(lesson, slabOnly, "s1", null)).toBe("s1");
    });
  });

  it("every step of every lesson has at least one part to tap", () => {
    for (const lesson of LESSONS) {
      for (const id of [null, ...lesson.steps.map((s) => s.id)]) {
        expect(hotspotsForModel(lesson, modelForStep(lesson, id)), `${lesson.id} ${id}`).not.toEqual([]);
      }
    }
  });

  describe("clicking the real 2-03 models", () => {
    const lesson = getLesson("2-03-extrude")!;
    /** what a click on this point (in Blender coordinates) selects on a model, with the viewer's distance */
    const pick = (model: string, at: Vec3) => nearestHotspot(blenderToThree(at), hotspotsForModel(lesson, model), 0.5)?.id ?? null;
    const range = (from: number, to: number, count: number) => Array.from({ length: count }, (_, i) => from + ((to - from) * i) / (count - 1));
    const expectAll = (model: string, points: Vec3[], id: string) => {
      expect(points.length).toBeGreaterThan(0);
      expect(points.filter((p) => pick(model, p) !== id).map((p) => [...p, pick(model, p)])).toEqual([]);
    };
    const legs = [-1, 1].flatMap((sx) => [-1, 1].map((sy) => [sx, sy]));
    const topFace = range(-1, 1, 41).flatMap((x) => range(-0.6, 0.6, 25).map((y): Vec3 => [x, y, 0.8]));
    const SLABS = ["slab.glb", "select.glb"];

    it("every pick point lies on the box of each model it claims", () => {
      for (const [model, lowest] of [["slab.glb", 0.7], ["select.glb", 0.7], ["goal.glb", 0]] as const) {
        for (const h of hotspotsForModel(lesson, model)) {
          for (const [x, y, z] of [h.at, ...(h.also ?? [])]) {
            const inside = Math.abs(x) <= 1 && Math.abs(y) <= 0.6 && z >= lowest && z <= 0.8;
            expect(inside, `${model} ${h.id} ${[x, y, z]}`).toBe(true);
          }
        }
      }
    });

    it.each([...SLABS, "goal.glb"])("the whole top face of %s selects the table top", (model) => {
      expectAll(model, topFace, "top");
    });

    it.each(SLABS)("all four corner squares under %s select the corner square", (model) => {
      const across = range(0, 0.15, 7);
      expectAll(model, legs.flatMap(([sx, sy]) => across.flatMap((dx) => across.map((dy): Vec3 => [sx * (1 - dx), sy * (0.6 - dy), 0.7]))), "square");
    });

    it("the outer faces of all four legs select the leg", () => {
      const across = range(0, 0.15, 4);
      const points = legs.flatMap(([sx, sy]) =>
        range(0.12, 0.58, 12).flatMap((z) => across.flatMap((d): Vec3[] => [[sx * (1 - d), sy * 0.6, z], [sx, sy * (0.6 - d), z]])),
      );
      expectAll("goal.glb", points, "leg");
    });

    it("all four feet select the foot", () => {
      const across = range(0, 0.15, 4);
      expectAll("goal.glb", legs.flatMap(([sx, sy]) => across.flatMap((dx) => across.map((dy): Vec3 => [sx * (1 - dx), sy * (0.6 - dy), 0]))), "foot");
    });

    it("all four places where a leg meets the slab select that corner", () => {
      expectAll("goal.glb", legs.flatMap(([sx, sy]): Vec3[] => [[sx * 0.85, sy * 0.6, 0.7], [sx, sy * 0.6, 0.7], [sx, sy * 0.45, 0.7]]), "corner");
    });

    it.each([...SLABS, "goal.glb"])("the sides and underside of the slab in %s always select something", (model) => {
      const around = range(-1, 1, 21).flatMap((x) => range(-0.6, 0.6, 13).map((y): Vec3 => [x, y, 0.7]));
      expect(around.filter((p) => pick(model, p) === null)).toEqual([]);
    });
  });
});
