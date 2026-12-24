import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { exerciseName, getLesson, LESSONS, lessonNumber, modelUrl } from "./lessons";

const publicDir = fileURLToPath(new URL("../../public", import.meta.url));
const sourceDir = fileURLToPath(new URL("../../../lessons", import.meta.url));

describe("lessons", () => {
  it("has lesson 2-03-extrude with 5 checks and 3 hints", () => {
    const lesson = getLesson("2-03-extrude");
    expect(lesson?.checks).toHaveLength(5);
    expect(lesson?.checks.map((c) => c.rule)).toContain("top_coverage");
    expect(lesson?.hints).toHaveLength(3);
    expect(getLesson("9-99-nope")).toBeUndefined();
  });

  it("every hotspot step refers to a real step", () => {
    for (const lesson of LESSONS) {
      const steps = lesson.steps.map((s) => s.id);
      for (const h of lesson.hotspots) if (h.step !== undefined) expect(steps, `${lesson.id} ${h.id}`).toContain(h.step);
    }
  });

  it("every model named by a lesson exists in public/lessons/<id>/", () => {
    for (const lesson of LESSONS) {
      const exercise = lesson.exerciseModel ? [lesson.exerciseModel] : [];
      for (const file of [lesson.goal.model, ...lesson.steps.map((s) => s.model), ...exercise]) {
        const url = modelUrl(lesson, file);
        expect(url).toBe(`/lessons/${lesson.id}/${file}`);
        expect(existsSync(publicDir + url), url).toBe(true);
      }
    }
  });

  it("2-03 shows a different model for the exercise than for the steps", () => {
    const lesson = getLesson("2-03-extrude")!;
    expect(lesson.exerciseModel).toBe("bench.glb");
    expect([lesson.goal.model, ...lesson.steps.map((s) => s.model)]).not.toContain(lesson.exerciseModel);
  });

  it("exerciseName reads the object the exercise asks for from its checks", () => {
    const lesson = getLesson("2-03-extrude")!;
    expect(exerciseName(lesson)).toBe("bench");
    expect(exerciseName({ ...lesson, checks: [] })).toBe("model");
  });

  // Only web/ is guaranteed to be there when the site is deployed.
  it.skipIf(!existsSync(sourceDir))("generated lessons.json matches ../lessons source files", () => {
    const sources = readdirSync(sourceDir)
      .filter((name) => name.endsWith(".json"))
      .map((name) => JSON.parse(readFileSync(`${sourceDir}/${name}`, "utf8")))
      .sort((a, b) => a.level - b.level || a.order - b.order);
    expect(LESSONS).toEqual(sources);
  });

  it("lessonNumber formats 2-03", () => {
    expect(lessonNumber(getLesson("2-03-extrude")!)).toBe("2-03");
  });
});
