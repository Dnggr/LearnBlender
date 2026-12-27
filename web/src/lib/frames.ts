import { modelForStep } from "./hotspots";
import type { Lesson, UvPicture } from "./lessons";

/** "unity" is no mode of Blender: the learner works in Unity, and the picture is what they see there. */
export type Mode = "object" | "edit" | "paint" | "sculpt" | "draw" | "pose" | "weight" | "unity";
/** What a click selects in Edit Mode: the 1, 2 and 3 keys. */
export type SelectMode = "vertex" | "edge" | "face";
/** Where the camera is. "front", "right", "top" and "bottom" look straight at that side, as Blender's Numpad 1, 3, 7 and Ctrl + Numpad 7 do. */
export type View = "above" | "below" | "front" | "right" | "top" | "bottom";

/** What the viewer shows at rest. */
export interface Frame {
  /** a shape in the lesson's build.json */
  model: string;
  mode: Mode;
  /** without one, Edit Mode shows its dots with selected faces */
  selectMode?: SelectMode;
  /** groups that are selected: of faces, or of anything `selectMode` can hold. In Object Mode: the selected objects */
  select: string[];
  /** in a build that names its objects: the selected object that is the active one, and in Edit Mode the edited one */
  active?: string;
  /** the select modes the selection has been through since it was clicked: each one dropped what it can't hold */
  passed?: SelectMode[];
  /** in an animation: the parts that are new here are selected all at once, not one after another */
  together?: true;
  view: View;
  /** degrees the camera went around the model from `view`, against the clock seen from above */
  turn?: number;
  /** how far the picture has slid to the right and up, in heights of the picture */
  pan?: [number, number];
  /** groups of faces the camera is close to; without them the whole lesson fits in the picture */
  closeup?: string[];
  /** groups of faces that look inwards and are red, as with Face Orientation in Blender */
  inwards?: string[];
  /** the animation in the build that plays over and over; `model` is the shape it starts with */
  clip?: string;
  /** whether the curves of the clip show too */
  graph?: true;
  /** the bones of a rig are hidden: the goal, the exercise and a step in Unity show the model as a player sees it */
  noBones?: true;
  /** what the UV Editor shows, when it is open */
  uv?: UvPicture;
}

/** What of a frame says where the camera is. */
export type Shot = Pick<Frame, "model" | "view" | "turn" | "pan" | "closeup">;

/** Whether two frames look the same way: from the same side, turned and slid as far. */
export const sameAim = (a: Shot, b: Shot): boolean => a.view === b.view && (a.turn ?? 0) === (b.turn ?? 0) && (a.pan ?? [0, 0]).join() === (b.pan ?? [0, 0]).join();

/** Whether two frames have the camera in the same place. */
export const sameShot = (a: Shot, b: Shot): boolean =>
  sameAim(a, b) && (a.closeup ?? []).join() === (b.closeup ?? []).join() && (!a.closeup?.length || a.model === b.model);

/** What the viewer shows for a step. A null step is the finished model. */
export function frameForStep(lesson: Lesson, stepId: string | null): Frame {
  const step = lesson.steps.find((s) => s.id === stepId);
  const { clip, graph, uv } = stepId === null ? lesson.goal : (step ?? {});
  return {
    model: modelForStep(lesson, stepId),
    mode: step?.mode ?? "object",
    ...(step?.selectMode && { selectMode: step.selectMode }),
    select: step?.select ?? [],
    ...(step?.active && { active: step.active }),
    view: step?.view ?? "above",
    ...(step?.turn && { turn: step.turn }),
    ...(step?.pan && { pan: step.pan }),
    ...(step?.closeup && { closeup: step.closeup }),
    ...(step?.inwards && { inwards: step.inwards }),
    ...(clip && { clip }),
    ...(clip && graph && { graph }),
    ...(((clip && stepId === null) || step?.mode === "unity") && { noBones: true as const }),
    ...(uv && { uv }),
  };
}

/**
 * The select mode a frame looks like. Edge and face mode draw the same lines and no points, so they only differ in
 * what is selected, and `looksSame` compares that. Where both have the same selection it holds only what face mode can:
 * whole faces, which are orange with their edges in both. Only the width of those edges differs, too little to see.
 */
const shownSelectMode = ({ selectMode }: Frame) => (selectMode === "edge" ? "face" : selectMode);

/** Whether the UV Editor shows the same in two frames. One that opens or closes is another workspace, not a change to show. */
const sameUv = (a: UvPicture | undefined, b: UvPicture | undefined) => !a || !b || (a.map === b.map && a.image === b.image && a.stretch === b.stretch);

/** Whether two frames give the same picture of the model and of its UV map. The view does not count: that is only the camera. */
export const looksSame = (a: Frame, b: Frame): boolean =>
  a.model === b.model && a.mode === b.mode && shownSelectMode(a) === shownSelectMode(b) && a.select.join() === b.select.join() && a.active === b.active && (a.inwards ?? []).join() === (b.inwards ?? []).join() && sameUv(a.uv, b.uv);

/**
 * The shape that a step shows in dashes over its own: the goal, as what is left to make. Once the last step with the goal
 * is over the learner has made it, and what comes after has nothing left. Null for that and for no step. A goal that
 * moves has none either: the shape it starts with is not what is left to make. After the step `goal.dashesUntil` something
 * else shows it, such as a drawing behind the model.
 */
export function ghostForStep(lesson: Lesson, stepId: string | null): string | null {
  const index = lesson.steps.findIndex((step) => step.id === stepId);
  const { model, dashesUntil } = lesson.goal;
  const made = lesson.steps.findLastIndex((step) => (dashesUntil ? step.id === dashesUntil : step.model === model));
  return index < 0 || lesson.goal.clip || (made >= 0 && index > made) ? null : model;
}

/** What the exercise asks for, or null when the lesson has no model of it. */
export const exerciseFrame = (lesson: Lesson): Frame | null =>
  lesson.exerciseModel ? { model: lesson.exerciseModel, mode: "object", select: [], view: "above", ...(lesson.exerciseClip && { clip: lesson.exerciseClip, noBones: true as const }) } : null;

export const buildUrl = (lesson: Lesson): string => `/lessons/${lesson.id}/build.json`;
