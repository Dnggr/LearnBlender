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

/** Who learns a little earlier today than yesterday still finds the cards of today. */
const EARLY = 8 * 60 * MIN;

/** When a card can be asked again. */
export const dueAt = (c: Card) => (c.interval ? c.due - EARLY : c.due);

export const isDue = (c: Card | undefined, now = Date.now()) => !!c && dueAt(c) <= now;

/** The key of a lesson's card in the deck. */
export const cardId = (lessonId: string, index: number) => `${lessonId}:${index}`;

/** The cards of these lessons that are due, in the order of the course. A card that a lesson no longer has does not count. */
export const dueCards = (deck: Deck, lessons: { id: string; cards: number }[], now = Date.now()): string[] =>
  lessons.flatMap(({ id, cards }) => Array.from({ length: cards }, (_, i) => cardId(id, i))).filter((id) => isDue(deck[id], now));

/**
 * The cards still to ask, after the deck was read again. A card that was answered somewhere else since, such as in
 * another tab, leaves: asked twice in a row it would count as known for longer than it is. One that was not known stays
 * until it is. Cards that became due join at the end.
 */
export function refreshQueue(queue: string[], deck: Deck, due: string[], now = Date.now()): string[] {
  const open = queue.filter((id) => isDue(deck[id], now) || deck[id]?.reps === 0);
  return [...open, ...due.filter((id) => !open.includes(id))];
}

/** Saves one answer and returns the deck with it. It reads the deck again, because another tab may have added cards. */
export function gradeCard(id: string, grade: Grade, now = Date.now(), storage?: Storage): Deck {
  const deck = loadDeck(storage);
  const next = { ...deck, [id]: review(deck[id], grade, now) };
  try {
    saveDeck(next, storage);
  } catch {
    // Storage is full or blocked, so the answer only lasts until the page closes.
  }
  return next;
}

/** "10 min", "1 day", "4 days", "2 months" */
export function formatGap(ms: number): string {
  if (ms < 50 * MIN) return `${Math.max(1, Math.round(ms / MIN))} min`;
  if (ms < 20 * 60 * MIN) return `${Math.round(ms / (60 * MIN))} h`;
  const d = Math.round(ms / DAY);
  if (d < 45) return `${d} ${d === 1 ? "day" : "days"}`;
  const m = Math.round(d / 30);
  return `${m} ${m === 1 ? "month" : "months"}`;
}

export function loadDeck(storage?: Storage): Deck {
  try {
    const d = JSON.parse((storage ?? localStorage).getItem(SRS_STORE) ?? "null") as Deck | null;
    if (!d || typeof d !== "object" || Array.isArray(d)) return {};
    const out: Deck = {};
    for (const [id, c] of Object.entries(d)) if (c && [c.due, c.ease, c.interval, c.reps, c.lapses].every(Number.isFinite)) out[id] = c;
    return out;
  } catch {
    return {};
  }
}

export const saveDeck = (d: Deck, storage?: Storage) => (storage ?? localStorage).setItem(SRS_STORE, JSON.stringify(d));
