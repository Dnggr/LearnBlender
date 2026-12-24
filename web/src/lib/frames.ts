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

/** What the exercise asks for, or null when the lesson has no model of it. */
export const exerciseFrame = (lesson: Lesson): Frame | null =>
  lesson.exerciseModel ? { model: lesson.exerciseModel, mode: "object", select: [], view: "above" } : null;

export const buildUrl = (lesson: Lesson): string => `/lessons/${lesson.id}/build.json`;
