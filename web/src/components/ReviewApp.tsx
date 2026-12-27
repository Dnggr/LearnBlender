"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { cardId, dueAt, dueCards, formatGap, gradeCard, refreshQueue, review, type Deck, type Grade } from "@/lib/srs";
import { unbroken } from "@/lib/unbroken";
import { useDeck } from "./useDeck";

/** The cards of one lesson, without the rest of it. */
export interface CardGroup {
  id: string;
  number: string;
  title: string;
  cards: { q: string; a: string }[];
}

/** The two answers. One key each, so a hand can stay on the keyboard. */
const ANSWERS: { grade: Grade; key: string; label: string }[] = [
  { grade: "again", key: "1", label: "I didn't know it" },
  { grade: "good", key: "2", label: "I knew it" },
];

/** Asks the cards that are due, one at a time. A card that was not known comes again at the end, until it is. */
export default function ReviewApp({ groups }: { groups: CardGroup[] }) {
  const { deck: read, readAt } = useDeck();
  const [answered, setAnswered] = useState<Deck | null>(null);
  /** the cards still to ask; null until the browser's deck is read */
  const [queue, setQueue] = useState<string[] | null>(null);
  const [now, setNow] = useState(0);
  const deck = answered ?? read;
  if (read && now !== readAt) {
    // Read for the first time, another tab changed the deck, or the learner came back to this tab.
    setNow(readAt);
    setAnswered(null);
    const due = dueCards(read, groups.map(({ id, cards }) => ({ id, cards: cards.length })), readAt);
    setQueue(refreshQueue(queue ?? [], read, due, readAt));
  }

  if (!deck || !queue) return <p className="mt-6 text-muted">Reading your cards…</p>;
  if (queue.length === 0) return <Nothing key={now} deck={deck} groups={groups} />;

  const id = queue[0];
  const answer = (grade: Grade) => {
    setAnswered(gradeCard(id, grade));
    setQueue(grade === "again" ? [...queue.slice(1), id] : queue.slice(1));
  };
  const group = groups.find((one) => one.cards.some((_, i) => cardId(one.id, i) === id))!;
  const card = group.cards.find((_, i) => cardId(group.id, i) === id)!;
  return (
    <>
      <p className="mt-4 text-muted" role="status">
        {/* One text, because a screen reader may say only the part that is new. */}
        {`${queue.length} ${queue.length === 1 ? "card" : "cards"} left`}
        {/* After an answer the focus is on the button under the next question, and nothing else says what is asked. */}
        <span className="sr-only">. {card.q}</span>
      </p>
      {/* The key also counts how often it was not known, so that the only card left is asked afresh too. */}
      <Question key={`${id} ${deck[id]?.lapses}`} card={card} group={group} gap={(grade) => formatGap(review(deck[id], grade, 0).due)} onAnswer={answer} />
    </>
  );
}

interface QuestionProps {
  card: CardGroup["cards"][number];
  group: CardGroup;
  /** how long the card stays away after an answer */
  gap(grade: Grade): string;
  onAnswer(grade: Grade): void;
}

function Question({ card, group, gap, onAnswer }: QuestionProps) {
  const [open, setOpen] = useState(false);
  const show = useRef<HTMLButtonElement>(null);
  const answer = useRef<HTMLParagraphElement>(null);
  // The button that was pressed is gone, so the focus goes to what came in its place.
  useEffect(() => {
    if (open) answer.current?.focus();
    else show.current?.focus({ preventScroll: true });
  }, [open]);
  useEffect(() => {
    if (!open) return;
    const press = (event: KeyboardEvent) => {
      if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) return;
      const chosen = ANSWERS.find(({ key }) => key === event.key);
      if (chosen) onAnswer(chosen.grade);
    };
    window.addEventListener("keydown", press);
    return () => window.removeEventListener("keydown", press);
  }, [open, onAnswer]);

  return (
    <section aria-label="Card" className="mt-3 rounded-md bg-card p-6">
      <Link href={`/learn/${group.id}`} className="inline-flex min-h-11 items-center text-sm text-accent-text underline underline-offset-4">
        {group.number} {group.title}
      </Link>
      <p className="mt-2 text-2xl leading-snug font-semibold">{unbroken(card.q)}</p>
      {/* The answer has its room from the start, so the buttons under it stay where they are. */}
      <p ref={answer} tabIndex={-1} className={`mt-4 min-h-[3.5rem] text-lg leading-relaxed outline-none! shadow-none! ${open ? "" : "invisible"}`}>
        {unbroken(card.a)}
      </p>
      <div className="mt-4 grid min-h-[5.5rem] content-start">
        {open ? (
          <div className="grid grid-cols-2 gap-3">
            {ANSWERS.map(({ grade, key, label }) => (
              <div key={grade} className="text-center">
                <button type="button" onClick={() => onAnswer(grade)} aria-keyshortcuts={key} className="btn btn-ghost min-h-12 w-full px-4">
                  {label}
                  <kbd aria-hidden className="key-chip min-w-0! px-2! py-0! text-sm">
                    {key}
                  </kbd>
                </button>
                <p className="mt-1.5 text-sm text-muted">{grade === "again" ? "Asks again in a moment" : `Comes back in ${gap(grade)}`}</p>
              </div>
            ))}
          </div>
        ) : (
          <button ref={show} type="button" onClick={() => setOpen(true)} className="btn btn-primary min-h-12 w-full">
            Show answer
          </button>
        )}
      </div>
    </section>
  );
}

/** No card is due: what comes next, or how the first cards get here. */
function Nothing({ deck, groups }: { deck: Deck; groups: CardGroup[] }) {
  const known = groups.flatMap(({ id, cards }) => cards.map((_, i) => deck[cardId(id, i)])).filter((card) => card !== undefined);
  const [now] = useState(() => Date.now());
  return (
    <>
      <p className="mt-6 text-lg font-semibold">{known.length ? "Nothing to review now." : "You have no cards yet."}</p>
      <p className="mt-2 leading-relaxed text-muted">
        {known.length
          ? `You have ${known.length} ${known.length === 1 ? "card" : "cards"}. The next one comes back in ${formatGap(Math.max(0, Math.min(...known.map(dueAt)) - now))}.`
          : "Pass the exercise of a lesson, and press Send to site in Blender. Then the cards of that lesson come here."}
      </p>
      <Link href="/learn" className="btn btn-primary mt-6 px-6 py-3.5 text-base">
        Go to the lessons
      </Link>
    </>
  );
}
