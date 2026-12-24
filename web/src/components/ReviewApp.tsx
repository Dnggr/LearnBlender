"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { dueCards, nextDue, type ReviewCard } from "@/lib/cards";
import { formatGap, review, type Grade } from "@/lib/srs";
import { useDeck } from "./useDeck";

const GRADES: { grade: Grade; label: string; key: string }[] = [
  { grade: "again", label: "Forgot", key: "1" },
  { grade: "hard", label: "Hard", key: "2" },
  { grade: "good", label: "Good", key: "3" },
  { grade: "easy", label: "Easy", key: "4" },
];

/** The cards that are due, one at a time. `cards` are all the cards of the course. */
export default function ReviewApp({ cards }: { cards: ReviewCard[] }) {
  const known = useMemo(() => new Set(cards.map(({ key }) => key)), [cards]);
  const { deck, setDeck, loaded } = useDeck();
  /** read again after each card, because a forgotten one is back in 10 minutes */
  const [now, setNow] = useState(0);
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState(0);
  /** the question and its answer, which gets the focus when a button that had it goes away */
  const card = useRef<HTMLDivElement>(null);

  // eslint-disable-next-line react-hooks/set-state-in-effect -- the server's clock is not the learner's
  useEffect(() => setNow(Date.now()), []);

  const due = dueCards(deck, known, now);
  const shown = cards.find(({ key }) => key === due[0]);

  const grade = (as: Grade) => {
    if (!shown) return;
    const time = Date.now();
    setDeck({ ...deck, [shown.key]: review(deck[shown.key], as, time) });
    setNow(time);
    setOpen(false);
    setDone(done + 1);
    card.current?.focus({ preventScroll: true });
  };
  const showAnswer = () => {
    setOpen(true);
    card.current?.focus({ preventScroll: true });
  };

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!open || e.ctrlKey || e.metaKey || e.altKey) return;
      const chosen = GRADES.find(({ key }) => key === e.key);
      if (chosen) grade(chosen.grade);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  if (!loaded || now === 0) return <p className="mt-4 text-muted">Reading your cards…</p>;
  if (!shown) return <NothingDue hasCards={Object.keys(deck).some((key) => known.has(key))} done={done} next={nextDue(deck, known, now)} now={now} />;

  return (
    <>
      <p className="mt-4 text-muted">
        {due.length} {due.length === 1 ? "card" : "cards"} to go
      </p>
      <div ref={card} tabIndex={-1} aria-live="polite" className="mt-6 rounded-md bg-card p-5 md:p-7">
        <Link href={`/learn/${shown.lesson.id}`} className="inline-flex min-h-11 items-center text-sm text-accent-text underline underline-offset-4">
          {shown.lesson.number} {shown.lesson.title}
        </Link>
        <p className="mt-2 text-xl leading-snug font-semibold">{shown.q}</p>
        {open && <p className="mt-4 border-t border-line pt-4 text-lg leading-normal">{shown.a}</p>}
      </div>
      <div className="mt-4">
        {!open ? (
          <button type="button" onClick={showAnswer} className="btn btn-primary min-h-14 w-full text-base">
            Show answer
          </button>
        ) : (
          <>
            <p className="mb-2 text-sm text-muted">How well did you know it?</p>
            <div className="grid grid-cols-4 gap-2">
              {GRADES.map(({ grade: as, label }) => (
                <button key={as} type="button" onClick={() => grade(as)} className="btn btn-ghost min-h-14 flex-col gap-0! leading-tight">
                  {label}
                  <span className="text-xs font-normal text-fg/80">{formatGap(review(deck[shown.key], as, now).due - now)}</span>
                </button>
              ))}
            </div>
            <p className="mt-2 text-sm text-muted max-md:hidden">You can also press 1 to 4. The time is when the card comes back.</p>
          </>
        )}
      </div>
    </>
  );
}

function NothingDue({ hasCards, done, next, now }: { hasCards: boolean; done: number; next: number | null; now: number }) {
  return (
    <>
      <p className="mt-4 text-lg leading-relaxed" role="status">
        {!hasCards ? "You have no cards yet. Each lesson you pass adds a few here." : done > 0 ? `Done for now. You reviewed ${done} ${done === 1 ? "card" : "cards"}.` : "Nothing to review right now."}
      </p>
      {next !== null && <p className="mt-2 text-muted">The next card comes back in {formatGap(next - now)}.</p>}
      <Link href="/learn" className="btn btn-primary mt-8 min-h-12 px-6">
        Go to the lessons
      </Link>
    </>
  );
}
