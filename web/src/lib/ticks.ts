export const TICKS_STORE = "blearn:ticks:v1";

/** What of each lesson's tick list is ticked, by its text: a text that changes has to be looked at again. */
export type Ticks = Record<string, string[]>;

export function loadAllTicks(storage?: Storage): Ticks {
  try {
    // localStorage is looked up in here because a browser can throw on access.
    const data: unknown = JSON.parse((storage ?? localStorage).getItem(TICKS_STORE) ?? "null");
    if (!data || typeof data !== "object" || Array.isArray(data)) return {};
    return Object.fromEntries(Object.entries(data).filter(([, texts]) => Array.isArray(texts) && texts.every((text) => typeof text === "string")));
  } catch {
    return {};
  }
}

/** Missing, corrupt or blocked storage reads as nothing ticked. */
export const loadTicks = (lessonId: string, storage?: Storage): string[] => loadAllTicks(storage)[lessonId] ?? [];

/** Does not throw if it can't be saved. Then the ticks only last until the page closes. */
export function saveTicks(lessonId: string, ticked: string[], storage?: Storage): void {
  try {
    (storage ?? localStorage).setItem(TICKS_STORE, JSON.stringify({ ...loadAllTicks(storage), [lessonId]: ticked }));
  } catch {
    // Storage is full or blocked.
  }
}
