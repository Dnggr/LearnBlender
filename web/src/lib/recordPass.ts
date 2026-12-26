import type { LessonRow } from "./lessons";
import { loadProgress, markPassed } from "./progress";
import { cardId, loadDeck, newCard, saveDeck } from "./srs";

/** What this browser kept of a pass. */
export interface Recorded {
  lesson: boolean;
  cards: boolean;
}

/** Ticks the lesson, then adds its review cards. Cards that are already in the deck keep their schedule. */
export function recordPass(lesson: Pick<LessonRow, "id" | "cards">, total: number, storage?: Storage): Recorded {
  // The tick comes first: it matters more, and must not be lost when the cards can't be saved.
  markPassed(lesson.id, total, total, new Date(), storage);
  const ticked = lesson.id in loadProgress(storage);
  const fresh = Object.fromEntries(Array.from({ length: lesson.cards }, (_, i) => [cardId(lesson.id, i), newCard()]));
  try {
    saveDeck({ ...fresh, ...loadDeck(storage) }, storage);
  } catch {
    return { lesson: ticked, cards: false };
  }
  return { lesson: ticked, cards: true };
}
