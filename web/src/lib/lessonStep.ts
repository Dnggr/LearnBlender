export const STEP_STORE = "blearn:step:v1";

/** The step each lesson was left on, by lesson id. Missing, corrupt or blocked storage reads as none. */
function readSteps(storage?: Storage): Record<string, unknown> {
  try {
    // localStorage is looked up in here because a browser can throw on access.
    const data: unknown = JSON.parse((storage ?? localStorage).getItem(STEP_STORE) ?? "null");
    return data && typeof data === "object" && !Array.isArray(data) ? { ...data } : {};
  } catch {
    return {};
  }
}

/** The step the learner was on, or null. A step that the lesson no longer has counts as none. */
export function loadStep(lessonId: string, validStepIds: string[], storage?: Storage): string | null {
  const saved = readSteps(storage)[lessonId];
  return validStepIds.find((id) => id === saved) ?? null;
}

/** Remembers the step for next time; null forgets it. Does not throw if it can't be saved. */
export function saveStep(lessonId: string, stepId: string | null, storage?: Storage): void {
  const { [lessonId]: before, ...others } = readSteps(storage);
  if (stepId === null && before === undefined) return;
  try {
    (storage ?? localStorage).setItem(STEP_STORE, JSON.stringify(stepId === null ? others : { ...others, [lessonId]: stepId }));
  } catch {
    // Storage is full or blocked, so the step only lasts until the page closes.
  }
}
