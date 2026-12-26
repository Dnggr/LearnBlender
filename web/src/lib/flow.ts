import type { Lesson } from "./lessons";

/** One screen of a lesson. Next and Back walk through them. */
export type Screen =
  | { kind: "start" }
  | { kind: "step"; stepId: string; /** 1-based */ number: number }
  | { kind: "mistakes" }
  | { kind: "exercise" }
  | { kind: "review" };

/** The screens of a lesson in order. One that the lesson has nothing for is left out. */
export function screensOf(lesson: Lesson): Screen[] {
  const { steps, mistakes, exercise, exerciseModel, checks, hints, cards } = lesson;
  const screens: Screen[] = [{ kind: "start" }, ...steps.map(({ id }, i): Screen => ({ kind: "step", stepId: id, number: i + 1 }))];
  if (mistakes.length > 0) screens.push({ kind: "mistakes" });
  if (exercise || exerciseModel || checks.length > 0 || hints.length > 0) screens.push({ kind: "exercise" });
  if (cards.length > 0) screens.push({ kind: "review" });
  return screens;
}

/** What is saved for a screen. A step saves its id. */
export const placeOf = (screen: Screen): string => (screen.kind === "step" ? screen.stepId : screen.kind);

/** The index of the screen for a saved place. Without one, or with one the lesson does not have, that is the start. */
export const screenAt = (screens: Screen[], saved: string | null): number =>
  Math.max(0, screens.findIndex((screen) => placeOf(screen) === saved));

/** What an entry of the browser's history keeps of a lesson: which one, and the place in it. */
export interface PlaceInHistory {
  blearn?: { lesson: string; place: string };
}

/**
 * The place that an address or an entry of the browser's history stands for, or null. The entry wins from a step after
 * `#` (`/learn/2-03-extrude#s5`), which is only where the learner came in.
 */
export function placeInHistory(lessonId: string, state: PlaceInHistory | null, hash: string): string | null {
  if (state?.blearn?.lesson === lessonId) return state.blearn.place;
  return hash.slice(1) || null;
}

const NAMES = { start: "Start", mistakes: "Common mistakes", exercise: "Your turn", review: "Review" };

export const labelOf = (screen: Screen, screens: Screen[]): string =>
  screen.kind === "step" ? `Step ${screen.number} of ${screens.filter(({ kind }) => kind === "step").length}` : NAMES[screen.kind];

/** How long after a screen comes a tap is still the second of a double tap, in ms. */
const DOUBLE_TAP_MS = 500;

/**
 * Whether a tap at `now` is the second of a double tap on the button that brought the screen at `shownAt`. It was not
 * aimed at what is under the finger now, also when that is Next or Back again. Both are times of `performance.now()`.
 */
export const isSecondTap = (shownAt: number, now: number): boolean => now - shownAt < DOUBLE_TAP_MS;

/**
 * Whether a keydown is Enter being held: the keyboard repeats it, and each repeat would press the button that has the
 * focus. Next keeps the focus from screen to screen, so a held Enter would run through the lesson.
 */
export const isHeldKey = ({ key, repeat }: { key: string; repeat: boolean }): boolean => repeat && key === "Enter";
