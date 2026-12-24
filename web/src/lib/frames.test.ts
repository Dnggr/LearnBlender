import { describe, expect, it } from "vitest";
import { buildUrl, exerciseFrame, frameBefore, frameForStep, type SelectMode } from "./frames";
import { getLesson } from "./lessons";

const lesson = getLesson("2-03-extrude")!;

describe("frames", () => {
  it("frameForStep gives the shape, mode, selection and view of a step", () => {
    expect(frameForStep(lesson, "s5")).toEqual({ model: "slab", mode: "edit", select: ["feet"], view: "below" });
    expect(frameForStep(lesson, "s1")).toEqual({ model: "slab", mode: "object", select: [], view: "above" });
    expect(frameForStep(lesson, "s6")).toEqual({ model: "table", mode: "edit", select: ["feet"], view: "above" });
  });

  it("frameForStep gives the finished model for null and for a step that does not exist", () => {
    const finished = { model: "table", mode: "object", select: [], view: "above" };
    expect(frameForStep(lesson, null)).toEqual(finished);
    expect(frameForStep(lesson, "s99")).toEqual(finished);
  });

  it("frameBefore gives the frame of the step before", () => {
    expect(frameBefore(lesson, "s6")).toEqual(frameForStep(lesson, "s5"));
    expect(frameBefore(lesson, "s5")).toEqual(frameForStep(lesson, "s4"));
    expect(frameBefore(lesson, "s2")).toEqual(frameForStep(lesson, "s1"));
  });

  it("frameBefore is null when there is nothing to compare", () => {
    expect(frameBefore(lesson, "s1")).toBeNull();
    expect(frameBefore(lesson, "s3")).toBeNull();
    expect(frameBefore(lesson, "s99")).toBeNull();
    // Step 4 only turns the view, and both halves of the picture have the same camera.
    expect(frameBefore(lesson, "s4")).toBeNull();
  });

  it("frameBefore compares two steps that differ only in select mode", () => {
    const modes: Record<string, "vertex" | "edge"> = { s2: "vertex", s3: "edge", s4: "edge" };
    const steps = lesson.steps.map((step) => (modes[step.id] ? { ...step, selectMode: modes[step.id] } : step));
    const switched = { ...lesson, steps };
    expect(frameBefore(switched, "s3")).toEqual({ model: "slab", mode: "edit", selectMode: "vertex", select: [], view: "above" });
    // The same select mode twice is still the same picture.
    expect(frameBefore(switched, "s4")).toBeNull();
  });

  it("frameBefore counts edge and face mode as the same while nothing is selected", () => {
    const compared = (before: SelectMode, now: SelectMode, select: string[] = []) => {
      const modes: Record<string, SelectMode> = { s2: before, s3: now };
      const steps = lesson.steps.map((step) => (modes[step.id] ? { ...step, selectMode: modes[step.id], select } : step));
      return frameBefore({ ...lesson, steps }, "s3");
    };
    expect(compared("edge", "face")).toBeNull();
    expect(compared("face", "edge")).toBeNull();
    // Selected edges are thicker in edge mode, and vertex mode has dots.
    expect(compared("edge", "face", ["feet"])).toMatchObject({ selectMode: "edge" });
    expect(compared("vertex", "face")).toMatchObject({ selectMode: "vertex" });
  });

  it("frameForStep gives the select mode of a step that has one, and no other key for one that has not", () => {
    const steps = lesson.steps.map((step) => (step.id === "s5" ? { ...step, selectMode: "face" as const } : step));
    expect(frameForStep({ ...lesson, steps }, "s5").selectMode).toBe("face");
    expect(frameForStep({ ...lesson, steps }, "s6").selectMode).toBeUndefined();
    expect(frameForStep(lesson, null).selectMode).toBeUndefined();
  });

  it("exerciseFrame shows what the exercise asks for, or is null when the lesson has no model of it", () => {
    expect(exerciseFrame(lesson)).toEqual({ model: "bench", mode: "object", select: [], view: "above" });
    expect(exerciseFrame({ ...lesson, exerciseModel: undefined })).toBeNull();
  });

  it("buildUrl points at the lesson's build.json", () => {
    expect(buildUrl(lesson)).toBe("/lessons/2-03-extrude/build.json");
  });
});
