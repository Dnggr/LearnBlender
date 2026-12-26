import { loadSteps, STEP_STORE } from "./lessonStep";
import { loadProgress, PROGRESS_STORE, type Progress } from "./progress";
import { loadDeck, SRS_STORE, type Card, type Deck } from "./srs";
import { loadAllTicks, TICKS_STORE, type Ticks } from "./ticks";

/** The number of the file format. A file with a higher one comes from a newer Blearn. */
const FORMAT = 1;

/** Everything about the learner that this browser keeps, as the text of a file. */
export function makeBackup(now = new Date(), storage?: Storage): string {
  const stores = {
    [PROGRESS_STORE]: loadProgress(storage),
    [SRS_STORE]: loadDeck(storage),
    [STEP_STORE]: loadSteps(storage),
    [TICKS_STORE]: loadAllTicks(storage),
  };
  return JSON.stringify({ blearn: FORMAT, saved: now.toISOString(), stores }, null, 1);
}

export type Restored = { ok: true; /** the ids of all lessons that are passed now */ passed: ReadonlySet<string> } | { ok: false; why: "not a backup" | "newer" | "blocked" };

/**
 * Whether a schedule has come further than another one of the same card. A card that was forgotten starts again with
 * more lapses and fewer good answers in a row, so the lapses come first: an older file must not bring back the long gap
 * from before that.
 */
const further = (a: Card, b: Card): boolean => (a.lapses === b.lapses ? a.reps > b.reps : a.lapses > b.lapses);

/**
 * Adds what is in the file to what this browser has. Nothing is lost: a lesson that is passed in one of them stays
 * passed, and a card keeps the schedule that has come further. For the place in a lesson, this browser wins.
 */
export function restoreBackup(text: string, storage?: Storage): Restored {
  let file: { blearn?: unknown; stores?: Record<string, unknown> } | null;
  try {
    file = JSON.parse(text);
  } catch {
    return { ok: false, why: "not a backup" };
  }
  if (!file || typeof file !== "object" || typeof file.blearn !== "number" || !file.stores || typeof file.stores !== "object") return { ok: false, why: "not a backup" };
  if (file.blearn > FORMAT) return { ok: false, why: "newer" };
  // Read by the same functions as the browser's own storage, so a damaged part counts as empty here too.
  const { stores } = file;
  const from = { getItem: (key: string) => (key in stores ? JSON.stringify(stores[key]) : null) } as Storage;

  const progress: Progress = { ...loadProgress(storage) };
  for (const [id, theirs] of Object.entries(loadProgress(from))) if (!progress[id] || theirs.passedAt < progress[id].passedAt) progress[id] = theirs;
  const deck: Deck = { ...loadDeck(storage) };
  for (const [id, theirs] of Object.entries(loadDeck(from))) if (!deck[id] || further(theirs, deck[id])) deck[id] = theirs;
  const ticks: Ticks = { ...loadAllTicks(storage) };
  for (const [id, theirs] of Object.entries(loadAllTicks(from))) ticks[id] = [...new Set([...(ticks[id] ?? []), ...theirs])];
  const steps = { ...loadSteps(from), ...loadSteps(storage) };
  try {
    const into = storage ?? localStorage;
    for (const [key, value] of [[PROGRESS_STORE, progress], [SRS_STORE, deck], [STEP_STORE, steps], [TICKS_STORE, ticks]] as const) into.setItem(key, JSON.stringify(value));
  } catch {
    return { ok: false, why: "blocked" };
  }
  return { ok: true, passed: new Set(Object.keys(progress)) };
}
