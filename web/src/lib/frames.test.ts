import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { boxRound, parseBuild } from "./build";
import { buildUrl, exerciseFrame, frameForStep, ghostForStep, looksSame, sameShot, type SelectMode } from "./frames";
import { hotspotsForModel } from "./hotspots";
import { getLesson, LESSONS } from "./allLessons";
import type { Lesson } from "./lessons";

const lesson = getLesson("2-03-extrude")!;
/** The lesson without its select modes, as one that does not use them. */
const plain: Lesson = {
  ...lesson,
  steps: lesson.steps.map((step) => ({ ...step, selectMode: undefined })),
  hotspots: lesson.hotspots.map((spot) => ({ ...spot, make: spot.make?.map((action) => ({ ...action, selectMode: undefined })) })),
};

describe("frames", () => {
  it("frameForStep gives the shape, mode, selection and view of a step", () => {
    expect(frameForStep(lesson, "s7")).toMatchObject({ model: "slab", mode: "edit", selectMode: "face", select: ["feet"], view: "below" });
    expect(frameForStep(lesson, "s1")).toEqual({ model: "slab", mode: "object", select: [], view: "above" });
    expect(frameForStep(lesson, "s8")).toEqual({ model: "table", mode: "edit", selectMode: "face", select: ["feet"], view: "below" });
  });

  it("frameForStep gives a view straight at a side, as lesson 1-01 has for Front, Right and Top", () => {
    const looking = getLesson("1-01-look-around")!;
    expect(["s16", "s17", "s18", "s19", "s20", "s21"].map((id) => frameForStep(looking, id).view)).toEqual(["above", "front", "right", "top", "right", "above"]);
  });

  it("frameForStep gives the finished model for null and for a step that does not exist", () => {
    const finished = { model: "table", mode: "object", select: [], view: "above" };
    expect(frameForStep(lesson, null)).toEqual(finished);
    expect(frameForStep(lesson, "s99")).toEqual(finished);
  });

  it("looksSame compares the shape, the mode and the selection of two frames, not the view", () => {
    const same = (a: string, b: string) => looksSame(frameForStep(lesson, a), frameForStep(lesson, b));
    for (const [a, b] of [["s3", "s4"], ["s6", "s7"], ["s7", "s8"]]) expect(same(a, b), b).toBe(false);
    expect(same("s4", "s5"), "the dots go").toBe(false);
    expect(same("s5", "s6")).toBe(true);
  });

  it("frameForStep gives the active object of a step that names one, and looksSame tells it apart", () => {
    const steps = lesson.steps.map((step) => (step.id === "s1" ? { ...step, select: ["top", "feet"], active: "feet" } : step));
    const picked = frameForStep({ ...lesson, steps }, "s1");
    expect(picked).toEqual({ model: "slab", mode: "object", select: ["top", "feet"], active: "feet", view: "above" });
    expect(Object.hasOwn(frameForStep(lesson, "s1"), "active")).toBe(false);
    expect(looksSame(picked, { ...picked, active: "top" })).toBe(false);
    expect(looksSame(picked, { ...picked, active: undefined })).toBe(false);
    expect(looksSame(picked, { ...picked, view: "below" })).toBe(true);
  });

  it("looksSame counts edge and face mode as the same while the same faces are selected, or nothing", () => {
    const same = (a: SelectMode, b: SelectMode, select: string[] = []) => {
      const [before, now] = [a, b].map((selectMode) => ({ ...frameForStep(lesson, "s2"), selectMode, select }));
      return looksSame(before, now);
    };
    expect(same("edge", "face")).toBe(true);
    expect(same("face", "edge")).toBe(true);
    expect(same("vertex", "vertex")).toBe(true);
    // The edges of a selected face are orange in both, only a little wider in edge mode. Vertex mode has dots.
    expect(same("edge", "face", ["feet"])).toBe(true);
    expect(same("vertex", "face", ["feet"])).toBe(false);
    expect(same("vertex", "face")).toBe(false);
  });

  it("frameForStep gives the select mode of a step that has one, and no other key for one that has not", () => {
    const steps = plain.steps.map((step) => (step.id === "s5" ? { ...step, selectMode: "face" as const } : step));
    expect(frameForStep({ ...lesson, steps }, "s5").selectMode).toBe("face");
    expect(Object.hasOwn(frameForStep({ ...lesson, steps }, "s6"), "selectMode")).toBe(false);
    expect(frameForStep(lesson, null).selectMode).toBeUndefined();
  });

  it("a step whose faces are red with Face Orientation looks different from one without", () => {
    const steps = lesson.steps.map((step) => (step.id === "s5" ? { ...step, inwards: ["feet"] } : step));
    const red = frameForStep({ ...lesson, steps }, "s5");
    expect(red.inwards).toEqual(["feet"]);
    expect(Object.hasOwn(frameForStep(lesson, "s5"), "inwards")).toBe(false);
    expect(looksSame(red, frameForStep(lesson, "s5"))).toBe(false);
    expect(looksSame({ ...red, inwards: [] }, frameForStep(lesson, "s5"))).toBe(true);
  });

  it("frameForStep gives the closeup of a step that has one, and sameShot says whether the camera is in the same place", () => {
    const steps = lesson.steps.map((step) => (step.id === "s8" ? { ...step, closeup: ["feet"] } : step));
    const close = frameForStep({ ...lesson, steps }, "s8");
    expect(close.closeup).toEqual(["feet"]);
    const whole = frameForStep(lesson, "s8");
    expect(Object.hasOwn(whole, "closeup")).toBe(false);
    expect(sameShot(close, whole)).toBe(false);
    expect(sameShot(close, { ...close, closeup: ["feet"] })).toBe(true);
    expect(sameShot(whole, { ...whole, closeup: [] })).toBe(true);
    expect(sameShot(whole, { ...whole, view: "above" })).toBe(false);
    // The whole lesson is the same for every shape, and the faces of a closeup can lie elsewhere in another one.
    expect(sameShot(whole, { ...whole, model: "slab" })).toBe(true);
    expect(sameShot(close, { ...close, model: "slab" })).toBe(false);
  });

  it("frameForStep gives how far a step has turned and slid the view, and sameShot compares both", () => {
    const steps = lesson.steps.map((step) => (step.id === "s2" ? { ...step, view: undefined, turn: 150, pan: [0.3, 0] as [number, number] } : step));
    const turned = frameForStep({ ...lesson, steps }, "s2");
    expect(turned).toMatchObject({ view: "above", turn: 150, pan: [0.3, 0] });
    expect(sameShot(turned, { ...turned, pan: [0.3, 0] })).toBe(true);
    expect(sameShot(turned, { ...turned, turn: 40 })).toBe(false);
    expect(sameShot(turned, { ...turned, pan: undefined })).toBe(false);
  });

  it("the closeup of a step has the numbers that belong to the step in it", () => {
    for (const each of LESSONS) {
      if (!each.steps.some(({ closeup }) => closeup)) continue;
      const build = parseBuild(JSON.parse(readFileSync(fileURLToPath(new URL("../../public", import.meta.url)) + buildUrl(each), "utf8")));
      for (const { id, model, closeup } of each.steps) {
        if (!closeup) continue;
        const { min, max } = boxRound(build, { shape: model, groups: closeup })!;
        for (const hotspot of hotspotsForModel(each, model).filter(({ step }) => step === id)) {
          expect(hotspot.at.every((value, axis) => value >= min[axis] - 0.01 && value <= max[axis] + 0.01), `${each.id} ${id} ${hotspot.id}`).toBe(true);
        }
      }
    }
  });

  it("ghostForStep is the goal until the last step that shows it, and nothing after that", () => {
    const mirror = getLesson("2-07-mirror")!; // the goal has its modifier, and the last steps apply that
    const ghosts = mirror.steps.map(({ id }) => ghostForStep(mirror, id));
    expect(ghosts.slice(0, 24)).toEqual(Array(24).fill(mirror.goal.model));
    expect(ghosts.slice(24)).toEqual(Array(mirror.steps.length - 24).fill(null));
    expect(lesson.steps.map(({ id }) => ghostForStep(lesson, id))).toEqual(lesson.steps.map(() => "table"));
    // Here the goal goes away in a step and comes back, so the dashes show what is missing.
    const yard = getLesson("1-04-collections")!;
    expect(yard.steps.some(({ model }) => model !== yard.goal.model)).toBe(true);
    for (const { id } of yard.steps) expect(ghostForStep(yard, id)).toBe(yard.goal.model);
    expect(ghostForStep(lesson, null)).toBeNull();
    expect(ghostForStep({ ...lesson, goal: { ...lesson.goal, clip: "hop" } }, lesson.steps[0].id)).toBeNull();
  });

  it("ghostForStep stops after the step in dashesUntil, where a drawing shows the goal from there on", () => {
    const drawn = getLesson("10-01-reference")!;
    const ghosts = drawn.steps.map(({ id }) => ghostForStep(drawn, id));
    expect(ghosts.slice(0, 9)).toEqual(Array(9).fill("helmet"));
    expect(ghosts.slice(9)).toEqual(Array(drawn.steps.length - 9).fill(null));
  });

  it("exerciseFrame shows what the exercise asks for, or is null when the lesson has no model of it", () => {
    expect(exerciseFrame(lesson)).toEqual({ model: "bench", mode: "object", select: [], view: "above" });
    expect(exerciseFrame({ ...lesson, exerciseModel: undefined })).toBeNull();
  });

  it("buildUrl points at the lesson's build.json", () => {
    expect(buildUrl(lesson)).toBe("/lessons/2-03-extrude/build.json");
  });
});

describe("a frame with a clip", () => {
  const moving: Lesson = { ...lesson, goal: { ...lesson.goal, clip: "hop", graph: true }, exerciseModel: "table", exerciseClip: "ride", steps: lesson.steps.map((step, i) => (i === 1 ? { ...step, clip: "hop" } : step)) };

  it("names the clip of the goal, of a step and of the exercise", () => {
    expect(frameForStep(moving, null)).toMatchObject({ clip: "hop", graph: true, noBones: true });
    expect(frameForStep(moving, moving.steps[1].id)).toMatchObject({ clip: "hop" });
    expect(frameForStep(moving, moving.steps[1].id)).not.toHaveProperty("graph");
    expect(frameForStep(moving, moving.steps[1].id)).not.toHaveProperty("noBones");
    const inUnity = { ...moving, steps: moving.steps.map((step) => ({ ...step, mode: "unity" as const })) };
    expect(frameForStep(inUnity, moving.steps[1].id)).toMatchObject({ mode: "unity", noBones: true });
    expect(frameForStep(moving, moving.steps[0].id)).not.toHaveProperty("clip");
    expect(exerciseFrame(moving)).toMatchObject({ clip: "ride", noBones: true });
  });
});
