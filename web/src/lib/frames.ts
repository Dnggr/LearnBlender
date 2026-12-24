import { modelForStep } from "./hotspots";
import type { Lesson } from "./lessons";

export type Mode = "object" | "edit";
export type View = "above" | "below";

/** What the viewer shows at rest. */
export interface Frame {
  /** a shape in the lesson's build.json */
  model: string;
  mode: Mode;
  /** groups of faces that are selected */
  select: string[];
  view: View;
}

/** What the viewer shows for a step. A null step is the finished model. */
export function frameForStep(lesson: Lesson, stepId: string | null): Frame {
  const step = lesson.steps.find((s) => s.id === stepId);
  return {
    model: modelForStep(lesson, stepId),
    mode: step?.mode ?? "object",
    select: step?.select ?? [],
    view: step?.view ?? "above",
  };
}

/**
 * The frame of the step before, to compare a step with. Null for the first step, and when both look the same.
 * The view does not count, because the two are compared from one angle.
 */
export function frameBefore(lesson: Lesson, stepId: string): Frame | null {
  const index = lesson.steps.findIndex((s) => s.id === stepId);
  if (index < 1) return null;
  const [before, now] = [index - 1, index].map((i) => frameForStep(lesson, lesson.steps[i].id));
  const same = before.model === now.model && before.mode === now.mode && before.select.join() === now.select.join();
  return same ? null : before;
}

/** What the exercise asks for, or null when the lesson has no model of it. */
export const exerciseFrame = (lesson: Lesson): Frame | null =>
  lesson.exerciseModel ? { model: lesson.exerciseModel, mode: "object", select: [], view: "above" } : null;

export const buildUrl = (lesson: Lesson): string => `/lessons/${lesson.id}/build.json`;
