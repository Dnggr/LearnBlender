import { modelForStep } from "./hotspots";
import type { Lesson } from "./lessons";

export type Mode = "object" | "edit";
/** What a click selects in Edit Mode: the 1, 2 and 3 keys. */
export type SelectMode = "vertex" | "edge" | "face";
export type View = "above" | "below";

/** What the viewer shows at rest. */
export interface Frame {
  /** a shape in the lesson's build.json */
  model: string;
  mode: Mode;
  /** without one, Edit Mode shows its dots with selected faces */
  selectMode?: SelectMode;
  /** groups that are selected: of faces, or of anything `selectMode` can hold */
  select: string[];
  /** the select modes the selection has been through since it was clicked: each one dropped what it can't hold */
  passed?: SelectMode[];
  /** in an animation: the parts that are new here are selected all at once, not one after another */
  together?: true;
  view: View;
}

/** What the viewer shows for a step. A null step is the finished model. */
export function frameForStep(lesson: Lesson, stepId: string | null): Frame {
  const step = lesson.steps.find((s) => s.id === stepId);
  return {
    model: modelForStep(lesson, stepId),
    mode: step?.mode ?? "object",
    ...(step?.selectMode && { selectMode: step.selectMode }),
    select: step?.select ?? [],
    view: step?.view ?? "above",
  };
}

/** The select mode a frame looks like: edge and face mode only differ in what is selected. */
const shownSelectMode = ({ selectMode, select }: Frame) => (selectMode === "edge" && select.length === 0 ? "face" : selectMode);

/** Whether two frames give the same picture of the model. The view does not count: that is only the camera. */
export const looksSame = (a: Frame, b: Frame): boolean =>
  a.model === b.model && a.mode === b.mode && shownSelectMode(a) === shownSelectMode(b) && a.select.join() === b.select.join();

/**
 * The frame of the step before, to compare a step with. Null for the first step, and when both look the same.
 * The view does not count, because the two are compared from one angle.
 */
export function frameBefore(lesson: Lesson, stepId: string): Frame | null {
  const index = lesson.steps.findIndex((s) => s.id === stepId);
  if (index < 1) return null;
  const [before, now] = [index - 1, index].map((i) => frameForStep(lesson, lesson.steps[i].id));
  return looksSame(before, now) ? null : before;
}

/** What the exercise asks for, or null when the lesson has no model of it. */
export const exerciseFrame = (lesson: Lesson): Frame | null =>
  lesson.exerciseModel ? { model: lesson.exerciseModel, mode: "object", select: [], view: "above" } : null;

export const buildUrl = (lesson: Lesson): string => `/lessons/${lesson.id}/build.json`;
