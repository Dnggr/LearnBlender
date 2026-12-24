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

  it("every hotspot with a do list has 1 to 5 non-empty lines", () => {
    const lists = LESSONS.flatMap((l) => l.hotspots).flatMap((h) => (h.do ? [h.do] : []));
    expect(lists.length).toBeGreaterThan(0);
    for (const lines of lists) {
      expect(lines.length).toBeGreaterThanOrEqual(1);
      expect(lines.length).toBeLessThanOrEqual(5);
      for (const line of lines) expect(line.trim()).not.toBe("");
    }
  });

  it("the leg hotspot's do list mentions Edit Mode, face select and extrude", () => {
    const leg = getLesson("2-03-extrude")!.hotspots.find((h) => h.id === "leg");
    const text = leg?.do?.join(" ");
    for (const word of ["Edit Mode", "face select", "extrude"]) expect(text).toContain(word);
  });

  it("a part whose do list ends with the extrude points at the extrude step and its key", () => {
    const lesson = getLesson("2-03-extrude")!;
    const extruded = lesson.hotspots.filter((h) => h.do?.at(-1)?.startsWith("Press E"));
    expect(extruded.map((h) => h.id)).toEqual(["leg", "foot", "corner"]);
    for (const h of extruded) expect([h.key, h.step], h.id).toEqual(["E", "s6"]);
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
