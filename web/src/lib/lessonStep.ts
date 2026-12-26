export const STEP_STORE = "blearn:step:v1";

/** The place each lesson was left at, by lesson id: a step id, or the kind of another screen (see `placeOf` in flow.ts). Missing, corrupt or blocked storage reads as none. */
export function loadSteps(storage?: Storage): Record<string, unknown> {
  try {
    // localStorage is looked up in here because a browser can throw on access.
    const data: unknown = JSON.parse((storage ?? localStorage).getItem(STEP_STORE) ?? "null");
    return data && typeof data === "object" && !Array.isArray(data) ? { ...data } : {};
  } catch {
    return {};
  }
}

/** The place the learner was at, or null. A place that the lesson no longer has counts as none. */
export function loadStep(lessonId: string, validPlaces: string[], storage?: Storage): string | null {
  const saved = loadSteps(storage)[lessonId];
  return validPlaces.find((id) => id === saved) ?? null;
}

/** Remembers the place for next time; null forgets it. Does not throw if it can't be saved. */
export function saveStep(lessonId: string, stepId: string | null, storage?: Storage): void {
  const { [lessonId]: before, ...others } = loadSteps(storage);
  if (stepId === null && before === undefined) return;
  try {
    (storage ?? localStorage).setItem(STEP_STORE, JSON.stringify(stepId === null ? others : { ...others, [lessonId]: stepId }));
  } catch {
    // Storage is full or blocked, so the place only lasts until the page closes.
  }
}
