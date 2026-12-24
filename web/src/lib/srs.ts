/**
 * Spaced repetition: each lesson card you've unlocked comes back for review
 * just before you're likely to forget it. A simplified SM-2 schedule: every good
 * review stretches the gap (1 day, 4 days, then ×ease), a miss brings the card
 * back in 10 minutes and starts the ladder again.
 */
export type Grade = "again" | "hard" | "good" | "easy";

export interface Card {
  /** when it is next due (ms since epoch) */
  due: number;
  /** current gap in days (0 while relearning) */
  interval: number;
  ease: number;
  /** good reviews in a row */
  reps: number;
  lapses: number;
}

export type Deck = Record<string, Card>;

export const SRS_STORE = "blearn:srs:v1";
const DAY = 86_400_000;
const MIN = 60_000;

/** What a lesson's card is called in the deck. */
export const cardKey = (lessonId: string, cardId: string) => `${lessonId}:${cardId}`;

export const newCard = (now = Date.now()): Card => ({ due: now, interval: 0, ease: 2.5, reps: 0, lapses: 0 });

export function review(card: Card | undefined, grade: Grade, now = Date.now()): Card {
  const c = card ?? newCard(now);
  if (grade === "again") {
    return { due: now + 10 * MIN, interval: 0, ease: Math.max(1.3, c.ease - 0.2), reps: 0, lapses: c.lapses + 1 };
  }
  const ease = Math.min(3, Math.max(1.3, c.ease + (grade === "hard" ? -0.15 : grade === "easy" ? 0.15 : 0)));
  let interval: number;
  if (c.reps === 0) interval = grade === "hard" ? 1 : grade === "easy" ? 3 : 1;
  else if (c.reps === 1) interval = grade === "hard" ? 2 : grade === "easy" ? 6 : 4;
  else interval = c.interval * (grade === "hard" ? 1.2 : grade === "easy" ? c.ease * 1.3 : c.ease);
  interval = Math.max(1, Math.round(interval));
  return { due: now + interval * DAY, interval, ease, reps: c.reps + 1, lapses: c.lapses };
}

export const isDue = (c: Card | undefined, now = Date.now()) => !!c && c.due <= now;

/** "10 min", "1 day", "4 days", "2 months" */
export function formatGap(ms: number): string {
  if (ms < 50 * MIN) return `${Math.max(1, Math.round(ms / MIN))} min`;
  if (ms < 20 * 60 * MIN) return `${Math.round(ms / (60 * MIN))} h`;
  const d = Math.round(ms / DAY);
  if (d < 45) return `${d} ${d === 1 ? "day" : "days"}`;
  const m = Math.round(d / 30);
  return `${m} ${m === 1 ? "month" : "months"}`;
}

/** Cards were saved by their place in the lesson first: `:0` is now `:c1`. */
const currentId = (id: string) => id.replace(/:(\d+)$/, (_, place) => `:c${Number(place) + 1}`);

export function loadDeck(storage?: Storage): Deck {
  try {
    const d = JSON.parse((storage ?? localStorage).getItem(SRS_STORE) ?? "null") as Deck | null;
    if (!d || typeof d !== "object") return {};
    const out: Deck = {};
    for (const [id, c] of Object.entries(d)) if (c && typeof c.due === "number" && typeof c.ease === "number") out[currentId(id)] ??= c;
    return out;
  } catch {
    return {};
  }
}

export const saveDeck = (d: Deck, storage?: Storage) => (storage ?? localStorage).setItem(SRS_STORE, JSON.stringify(d));
