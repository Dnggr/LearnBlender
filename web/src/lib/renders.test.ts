import { describe, expect, it } from "vitest";
import { LESSONS } from "./allLessons";
import type { Lesson } from "./lessons";
import { renderOf, renderUrl } from "./renders";

const render = (file: string) => ({ file: `${file}.webp`, label: file });
const plain = LESSONS[0];
const lesson: Lesson = {
  ...plain,
  goal: { ...plain.goal, render: render("goal") },
  steps: plain.steps.map((step, i) => (i === 1 ? { ...step, render: render("key") } : step)),
  exerciseRender: render("exercise"),
};

describe("renderOf", () => {
  it("gives the render of a step, of the goal at the start and of the exercise", () => {
    const [first, second] = lesson.steps;
    expect(renderOf(lesson, { kind: "step", stepId: second.id, number: 2 })?.file).toBe("key.webp");
    expect(renderOf(lesson, { kind: "step", stepId: first.id, number: 1 })).toBeUndefined();
    expect(renderOf(lesson, { kind: "start" })?.file).toBe("goal.webp");
    expect(renderOf(lesson, { kind: "exercise" })?.file).toBe("exercise.webp");
    expect(renderOf(lesson, { kind: "review" })).toBeUndefined();
  });

  it("has none in a lesson without renders", () => {
    expect(renderOf(plain, { kind: "start" })).toBeUndefined();
  });

  it("knows where the file is", () => {
    expect(renderUrl(lesson, render("key"))).toBe(`/lessons/${lesson.id}/key.webp`);
  });
});
