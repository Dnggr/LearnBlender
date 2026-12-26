import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { hasGroup, parseBuild } from "./build";
import { buildUrl } from "./frames";
import { getLesson, LESSONS } from "./allLessons";
import { exerciseName, firstWords, lessonNumber } from "./lessons";

const publicDir = fileURLToPath(new URL("../../public", import.meta.url));
const sourceDir = fileURLToPath(new URL("../../../lessons", import.meta.url));

describe("firstWords", () => {
  it("cuts a long text after a word, without the punctuation there", () => {
    expect(firstWords("In a new Blender file, first click", 5)).toBe("In a new Blender file…");
    expect(firstWords("Press Tab again.", 5)).toBe("Press Tab again.");
    expect(firstWords("Set the lamp:\n- Power: 50 W", 5)).toBe("Set the lamp…");
  });
});

describe("lessons", () => {
  it("has lesson 2-03-extrude with 6 checks and 3 hints", () => {
    const lesson = getLesson("2-03-extrude");
    expect(lesson?.checks).toHaveLength(6);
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

  it("every shape and group named by a lesson is in its build.json", () => {
    for (const lesson of LESSONS) {
      const build = parseBuild(JSON.parse(readFileSync(publicDir + buildUrl(lesson), "utf8")));
      const exercise = lesson.exerciseModel ? [lesson.exerciseModel] : [];
      const actions = lesson.hotspots.flatMap((h) => h.make ?? []);
      const models = [
        lesson.goal.model,
        ...lesson.steps.map((s) => s.model),
        ...lesson.hotspots.flatMap((h) => h.models ?? []),
        ...actions.flatMap((action) => action.model ?? []),
        ...exercise,
      ];
      for (const model of models) expect(Object.keys(build.shapes), lesson.id).toContain(model);
      const selected = [...lesson.steps, ...actions].flatMap((s) => s.select ?? []);
      for (const group of selected) expect(hasGroup(build, group) || [...(build.objects ?? []), build.rig?.object, build.rig?.body].includes(group), `${lesson.id} ${group}`).toBe(true);
      // A part is made of faces, so a group of edges or vertices won't do.
      for (const h of lesson.hotspots) for (const group of h.faces ?? []) expect(Object.keys(build.groups), `${lesson.id} ${h.id}`).toContain(group);
    }
  });

  it("2-03 shows a different model for the exercise than for the steps", () => {
    const lesson = getLesson("2-03-extrude")!;
    expect(lesson.exerciseModel).toBe("bench");
    expect([lesson.goal.model, ...lesson.steps.map((s) => s.model)]).not.toContain(lesson.exerciseModel);
  });

  it("exerciseName reads the object the exercise asks for from its checks", () => {
    const lesson = getLesson("2-03-extrude")!;
    expect(exerciseName(lesson)).toBe("bench");
    expect(exerciseName({ ...lesson, checks: [] })).toBe("model");
  });

  it("the actions of the leg mention Edit Mode, face select and extrude", () => {
    const leg = getLesson("2-03-extrude")!.hotspots.find((h) => h.id === "leg");
    const text = leg?.make?.map((action) => action.text).join(" ");
    for (const word of ["Edit Mode", "face select", "extrude"]) expect(text).toContain(word);
  });

  it("a part whose last action is the extrude points at the extrude step and its key", () => {
    const lesson = getLesson("2-03-extrude")!;
    const extruded = lesson.hotspots.filter((h) => h.make?.at(-1)?.text.startsWith("Press E"));
    expect(extruded.map((h) => h.id)).toEqual(["leg", "foot", "corner"]);
    for (const h of extruded) expect([h.key, h.step], h.id).toEqual(["E", "s8"]);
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
