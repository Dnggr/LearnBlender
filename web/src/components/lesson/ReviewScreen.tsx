"use client";

import Link from "next/link";
import { useState } from "react";
import type { Lesson } from "@/lib/lessons";
import { ScreenTitle } from "../LessonParts";

export default function ReviewScreen({ cards }: Pick<Lesson, "cards">) {
  return (
    <>
      <ScreenTitle>Review</ScreenTitle>
      <p className="mt-3 leading-relaxed text-muted">
        Answer in your head, then tap to check. These cards join your{" "}
        <Link href="/review" className="text-accent-text underline underline-offset-4">
          review deck
        </Link>{" "}
        when you pass the lesson.
      </p>
      <ul className="mt-4 grid gap-2.5">
        {cards.map(({ id, q, a }) => (
          <ReviewCard key={id} q={q} a={a} />
        ))}
      </ul>
    </>
  );
}

function ReviewCard({ q, a }: Omit<Lesson["cards"][number], "id">) {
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
