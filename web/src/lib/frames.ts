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
  /** groups that are selected: of faces, or of anything `selectMode` can hold. In Object Mode: the selected objects */
  select: string[];
  /** the selected object that is the active one, in a build that names its objects */
  active?: string;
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
    ...(step?.active && { active: step.active }),
    view: step?.view ?? "above",
  };
}

/**
 * The select mode a frame looks like. Edge and face mode draw the same lines and no points, so they only differ in
 * what is selected, and `looksSame` compares that. Where both have the same selection it holds only what face mode can:
 * whole faces, which are orange with their edges in both. Only the width of those edges differs, too little to see.
 */
const shownSelectMode = ({ selectMode }: Frame) => (selectMode === "edge" ? "face" : selectMode);

/** Whether two frames give the same picture of the model. The view does not count: that is only the camera. */
export const looksSame = (a: Frame, b: Frame): boolean =>
  a.model === b.model && a.mode === b.mode && shownSelectMode(a) === shownSelectMode(b) && a.select.join() === b.select.join() && a.active === b.active;

/** What the exercise asks for, or null when the lesson has no model of it. */
export const exerciseFrame = (lesson: Lesson): Frame | null =>
  lesson.exerciseModel ? { model: lesson.exerciseModel, mode: "object", select: [], view: "above" } : null;

export const buildUrl = (lesson: Lesson): string => `/lessons/${lesson.id}/build.json`;
