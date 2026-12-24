export const PROGRESS_STORE = "blearn:progress:v1";

export interface LessonProgress {
  /** ISO time of the first pass */
  passedAt: string;
  passed: number;
  total: number;
}

export type Progress = Record<string, LessonProgress>;

const isEntry = (e: Partial<LessonProgress> | null): e is LessonProgress =>
  typeof e?.passedAt === "string" && typeof e.passed === "number" && typeof e.total === "number";

/** Missing, corrupt or blocked storage reads as no progress. */
export function loadProgress(storage?: Storage): Progress {
  try {
    // localStorage is looked up in here because a browser can throw on access.
    const data: unknown = JSON.parse((storage ?? localStorage).getItem(PROGRESS_STORE) ?? "null");
    if (!data || typeof data !== "object" || Array.isArray(data)) return {};
    return Object.fromEntries(Object.entries(data).filter(([, entry]) => isEntry(entry)));
  } catch {
    return {};
  }
}

/** Records a pass and returns the new progress. Does not throw if it can't be saved. */
export function markPassed(id: string, passed: number, total: number, now = new Date(), storage?: Storage): Progress {
  const progress = loadProgress(storage);
  const next = { ...progress, [id]: { passedAt: progress[id]?.passedAt ?? now.toISOString(), passed, total } };
  try {
    (storage ?? localStorage).setItem(PROGRESS_STORE, JSON.stringify(next));
  } catch {
    // Storage is full or blocked, so the pass only lasts until the page closes.
  }
  return next;
}
