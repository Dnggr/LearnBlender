import { loadProgress, PROGRESS_STORE } from "./progress";
import { loadDeck, SRS_STORE, type Deck } from "./srs";

/** What a backup file holds: the passed lessons and the review deck. */
export interface Backup {
  app: "blearn";
  v: 1;
  savedAt: string;
  progress: ReturnType<typeof loadProgress>;
  deck: Deck;
}

export const makeBackup = (now = new Date(), storage?: Storage): Backup => ({ app: "blearn", v: 1, savedAt: now.toISOString(), progress: loadProgress(storage), deck: loadDeck(storage) });

export const backupFileName = (now = new Date()) => `blearn-${now.toISOString().slice(0, 10)}.json`;

/**
 * Adds a backup to what this browser has, and says how many lessons and cards came new. Nothing is lost: a lesson
 * keeps its first pass, and of a card that both have the one reviewed more often stays. Null when the text is not a
 * backup. Throws when it can't be saved.
 */
export function restoreBackup(text: string, storage?: Storage): { lessons: number; cards: number } | null {
  let data: Partial<Backup> | null;
  try {
    data = JSON.parse(text);
  } catch {
    return null;
  }
  if (data?.app !== "blearn" || data.v !== 1) return null;
  // Read the way the browser's own are read, which leaves out anything damaged.
  const theirs = { progress: readWith(loadProgress, PROGRESS_STORE, data.progress), deck: readWith(loadDeck, SRS_STORE, data.deck) };
  const ours = { progress: loadProgress(storage), deck: loadDeck(storage) };

  const progress = { ...theirs.progress, ...ours.progress };
  for (const [id, entry] of Object.entries(theirs.progress)) if (entry.passedAt < progress[id].passedAt) progress[id] = entry;
  const deck = { ...theirs.deck, ...ours.deck };
  const reviews = (card: Deck[string]) => card.reps + card.lapses;
  for (const [id, card] of Object.entries(theirs.deck)) if (reviews(card) > reviews(deck[id])) deck[id] = card;

  const store = storage ?? localStorage;
  store.setItem(PROGRESS_STORE, JSON.stringify(progress));
  store.setItem(SRS_STORE, JSON.stringify(deck));
  const added = (all: object, before: object) => Object.keys(all).length - Object.keys(before).length;
  return { lessons: added(progress, ours.progress), cards: added(deck, ours.deck) };
}

function readWith<T>(load: (storage: Storage) => T, key: string, value: unknown): T {
  return load({ getItem: (asked: string) => (asked === key ? JSON.stringify(value ?? null) : null) } as Storage);
}
