"use client";

import { useState } from "react";
import type { Lesson } from "@/lib/lessons";
import { ScreenTitle } from "../LessonParts";

export default function ReviewScreen({ cards }: Pick<Lesson, "cards">) {
  return (
    <>
      <ScreenTitle>Review</ScreenTitle>
      <p className="mt-3 leading-relaxed text-muted">See what you remember. Answer each card in your head, then tap it to check. Come back tomorrow and try again, because that is how it sticks.</p>
      <ul className="mt-4 grid gap-2.5">
        {cards.map((card) => (
          <ReviewCard key={card.q} {...card} />
        ))}
      </ul>
    </>
  );
}

function ReviewCard({ q, a }: Lesson["cards"][number]) {
  const [open, setOpen] = useState(false);
  return (
    <li>
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="w-full rounded-md bg-card p-4 text-left transition-colors hover:bg-white/5">
        <span className="block font-medium">{q}</span>
        {!open && <span className="mt-1 block text-sm text-muted">Show answer</span>}
        <span hidden={!open} className="mt-1 font-semibold block">
          {a}
        </span>
      </button>
    </li>
  );
}
