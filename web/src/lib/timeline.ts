import { frameForStep, looksSame, type Frame } from "./frames";
import { stepShowing } from "./hotspots";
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
}

/** How a part is made, as an animation. */
export interface Timeline {
  actions: Action[];
  duration: number;
  /** the index of the main action */
  main: number;
}

/** Null for a part without `make`. */
export function buildTimeline(lesson: Lesson, hotspot: Hotspot): Timeline | null {
  if (!hotspot.make) return null;
  let from: Frame = { ...frameForStep(lesson, lesson.steps[0].id), mode: "object", selectMode: undefined, select: [], view: "above" };
  let start = 0;
  const actions = hotspot.make.map(({ text, keys = [], model, mode, selectMode, select, together, view, seconds, main = false }): Action => {
    // In a new mode the selection keeps only what that mode can hold, and does not get the rest back later.
    const isSwitch = from.selectMode !== undefined && selectMode !== undefined && selectMode !== from.selectMode;
    const passed = select ? undefined : isSwitch ? [...(from.passed ?? []), from.selectMode!] : from.passed;
    const to: Frame = { model: model ?? from.model, mode: mode ?? from.mode, selectMode: selectMode ?? from.selectMode, select: select ?? from.select, passed, together, view: view ?? from.view };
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
 */
export function stepChange(lesson: Lesson, stepId: string): Timeline | null {
  const index = lesson.steps.findIndex((s) => s.id === stepId);
  if (index < 1) return null;
  const [from, to] = [index - 1, index].map((i) => frameForStep(lesson, lesson.steps[i].id));
  if (looksSame(from, to) && from.view === to.view) return null;
  const action: Action = { text: lesson.steps[index].text, keys: [], from, to, start: 0, end: ACTION_SECONDS, main: true };
  return { actions: [action], duration: ACTION_SECONDS, main: 0 };
}

/** A part whose card is open. */
export interface OpenPart {
  id: string;
  /** the step whose model it is shown on when nothing plays; null is the finished model */
  on: string | null;
  /** its animation, or null when it has none */
  timeline: Timeline | null;
}

/**
 * Opens a part, for a learner who is on `stepId`. Every opening has a timeline of its own, because a new timeline is
 * what makes the player start again: so choosing the part that is already open (`now`) plays it from the start.
 */
export function openPart(lesson: Lesson, hotspot: Hotspot, stepId: string | null, now: OpenPart | null): OpenPart {
  const on = now?.id === hotspot.id ? now.on : stepShowing(lesson, hotspot, stepId, now ? now.on : stepId);
  return { id: hotspot.id, on, timeline: buildTimeline(lesson, hotspot) };
}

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

/** Where the start of the next action is (`direction` 1), or of this or the one before (-1). The end counts as one. */
export function neighbourTime({ actions, duration }: Timeline, seconds: number, direction: 1 | -1): number {
  const stops = [...actions.map((action) => action.start), duration];
  return direction > 0 ? (stops.find((stop) => stop > seconds + SAME_TIME) ?? duration) : (stops.findLast((stop) => stop < seconds - SAME_TIME) ?? 0);
}
