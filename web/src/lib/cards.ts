import { LESSONS, lessonNumber, type Lesson } from "./lessons";
import { cardKey, isDue, type Deck } from "./srs";

export interface ReviewCard {
  /** its key in the deck */
  key: string;
  q: string;
  a: string;
  lesson: { id: string; number: string; title: string };
}

/** Every card of the course, by its key in the deck. */
export const allCards = (lessons: Lesson[] = LESSONS): Map<string, ReviewCard> =>
  new Map(
    lessons.flatMap((lesson) =>
      lesson.cards.map(({ id, q, a }) => {
        const key = cardKey(lesson.id, id);
        return [key, { key, q, a, lesson: { id: lesson.id, number: lessonNumber(lesson), title: lesson.title } }] as const;
      }),
    ),
  );

/** The keys of the cards to review now, the one that waited longest first. A card the course no longer has is left out. */
export const dueCards = (deck: Deck, known: ReadonlySet<string>, now = Date.now()): string[] =>
  Object.keys(deck)
    .filter((key) => known.has(key) && isDue(deck[key], now))
    .sort((a, b) => deck[a].due - deck[b].due);

/** When the next card comes back (ms since epoch), or null when none waits. */
export function nextDue(deck: Deck, known: ReadonlySet<string>, now = Date.now()): number | null {
  const later = Object.keys(deck).filter((key) => known.has(key) && deck[key].due > now);
  return later.length > 0 ? Math.min(...later.map((key) => deck[key].due)) : null;
}
