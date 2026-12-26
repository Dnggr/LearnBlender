import { frameForStep, looksSame, sameAim, type Frame } from "./frames";
import type { Hotspot, Lesson } from "./lessons";

/** How long an action plays when the lesson does not say. */
export const ACTION_SECONDS = 1.6;
export const MAIN_SECONDS = 2.4;
/** How often the main action repeats after the last one, and how fast. */
export const REPEATS = 3;
const REPEAT_SPEED = 0.5;
/** Times closer than this are the same one: a slider rounds them a little. */
const SAME_TIME = 1e-6;

export interface Action {
  text: string;
  keys: string[];
  /** what the viewer shows when the action starts and when it ends */
  from: Frame;
  to: Frame;
  /** in seconds from the start of the timeline */
  start: number;
  end: number;
  main: boolean;
  /** the camera starts from where it is, and not from the view of `from` */
  fromHere?: true;
}

/** How a part is made, as an animation. */
export interface Timeline {
  actions: Action[];
  duration: number;
  /** the index of the main action */
  main: number;
}

/** Null for a part without `make`. Every call gives a new timeline, and a new one is what makes the player start. */
export function buildTimeline(lesson: Lesson, hotspot: Hotspot): Timeline | null {
  if (!hotspot.make) return null;
  const begin = frameForStep(lesson, hotspot.from ?? lesson.steps[0].id);
  let from: Frame = { ...begin, mode: "object", selectMode: undefined, select: hotspot.from ? begin.select : [], view: "above", closeup: hotspot.make[0].closeup };
  let start = 0;
  const actions = hotspot.make.map(({ text, keys = [], model, mode, selectMode, select, together, view, closeup, inwards, uv, seconds, main = false, active }): Action => {
    // In a new mode the selection keeps only what that mode can hold, and does not get the rest back later.
    const isSwitch = from.selectMode !== undefined && selectMode !== undefined && selectMode !== from.selectMode;
    const passed = select ? undefined : isSwitch ? [...(from.passed ?? []), from.selectMode!] : from.passed;
    const to: Frame = { model: model ?? from.model, mode: mode ?? from.mode, selectMode: selectMode ?? from.selectMode, select: select ?? from.select, active: active ?? (select && (mode ?? from.mode) !== "edit" ? undefined : from.active), passed, together, view: view ?? from.view, closeup: closeup ?? from.closeup, ...((inwards ?? from.inwards) && { inwards: inwards ?? from.inwards }), ...((uv ?? from.uv) && { uv: uv ?? from.uv }) };
    const end = start + (seconds ?? (main ? MAIN_SECONDS : ACTION_SECONDS));
    const action = { text, keys, from, to, start, end, main };
    from = to;
    start = end;
    return action;
  });
  return { actions, duration: start, main: actions.findIndex((action) => action.main) };
}

/**
 * What a step changes, as an animation of one action from the step before to this one. Every call gives a new timeline,
 * so the player starts again. Null for the first step, and when the learner would see no difference.
 *
 * `arriving` is the picture on show when the learner comes to the step. The camera then starts from there: a cut to the
 * view of the step before would be a third view on the way Back. A step that only changes the view has nothing to play
 * unless the camera is in the view of the step before. Null brings it to the step's view, which the viewer glides to.
 * Without `arriving`, as for Watch again, the camera starts from the view of the step before.
 */
export function stepChange(lesson: Lesson, stepId: string, arriving?: Frame): Timeline | null {
  const index = lesson.steps.findIndex((s) => s.id === stepId);
  if (index < 1) return null;
  const [from, to] = [index - 1, index].map((i) => frameForStep(lesson, lesson.steps[i].id));
  if (looksSame(from, to) && (sameAim(from, to) || (arriving && !sameAim(arriving, from)))) return null;
  const { text, seconds = ACTION_SECONDS } = lesson.steps[index];
  const action: Action = { text, keys: [], from, to, start: 0, end: seconds, main: true, ...(arriving && { fromHere: true }) };
  return { actions: [action], duration: seconds, main: 0 };
}

/**
 * What the picture shows at rest: the step's frame, or with a part's animation what that ends with. The end stays until
 * the part is closed, because its text is about that picture and the step may have another object selected.
 */
export const restFrame = (part: Timeline | null, step: Frame): Frame => (part ? part.actions[part.actions.length - 1].to : step);

/** The action that plays at a time, and how far it is, from 0 to 1. It starts and ends slowly. */
export function sampleTimeline({ actions }: Timeline, seconds: number): { index: number; progress: number } {
  const next = actions.findIndex((action) => seconds < action.end);
  const index = next < 0 ? actions.length - 1 : next;
  const { start, end } = actions[index];
  const t = Math.min(1, Math.max(0, (seconds - start) / (end - start)));
  return { index, progress: t * t * (3 - 2 * t) };
}

/**
 * What to show after watching for `clock` seconds: the timeline once, then its main action a few times, slowly.
 * `seconds` is a time on the timeline.
 */
export function playAt(timeline: Timeline, clock: number, repeats: boolean): { phase: "playing" | "repeating" | "done"; seconds: number } {
  const { actions, duration, main } = timeline;
  const { start, end } = actions[main];
  const pass = (end - start) / REPEAT_SPEED;
  if (clock >= duration + (repeats ? REPEATS * pass : 0)) return { phase: "done", seconds: duration };
  if (clock <= duration) return { phase: "playing", seconds: clock };
  // Stops short of `end`, where the action after it starts.
  return { phase: "repeating", seconds: Math.min(start + ((clock - duration) % pass) * REPEAT_SPEED, end - 1e-6) };
}

/** Whether a time is the end. The lengths of the actions can add up to a hair more than a slider can say. */
export const isAtEnd = ({ duration }: Timeline, seconds: number): boolean => seconds > duration - SAME_TIME;

/** Where the start of the next action is (`direction` 1), or of this or the one before (-1). The end counts as one. */
export function neighbourTime({ actions, duration }: Timeline, seconds: number, direction: 1 | -1): number {
  const stops = [...actions.map((action) => action.start), duration];
  return direction > 0 ? (stops.find((stop) => stop > seconds + SAME_TIME) ?? duration) : (stops.findLast((stop) => stop < seconds - SAME_TIME) ?? 0);
}
