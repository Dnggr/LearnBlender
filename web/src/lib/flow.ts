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

const NAMES = { start: "Start", mistakes: "Common mistakes", exercise: "Your turn", review: "Review" };

export const labelOf = (screen: Screen, screens: Screen[]): string =>
  screen.kind === "step" ? `Step ${screen.number} of ${screens.filter(({ kind }) => kind === "step").length}` : NAMES[screen.kind];
