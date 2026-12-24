"use client";

import Link from "next/link";
import { countPassed, nextLesson } from "@/lib/course";
import type { LessonRow } from "@/lib/lessons";
import { Icon } from "./ui";
import { useDueCount } from "./useDueCount";
import { usePassed } from "./usePassed";

/** The Continue button and progress count. Until progress is read it points at the first lesson. */
export default function HomeProgress({ lessons }: { lessons: LessonRow[] }) {
  const passed = usePassed();
  const due = useDueCount();
  const next = nextLesson(lessons, passed ?? new Set());
  const target = next ?? lessons[lessons.length - 1];

  return (
    <div className="mt-8">
      <Link href={`/learn/${target.id}`} className="btn btn-primary px-7 py-3.5 text-base">
        Continue
      </Link>
      <p className="mt-4 flex items-center gap-1.5 text-sm">
        {target.number} {target.title}
        {!next && (
          <span className="inline-flex items-center gap-1 font-semibold text-good">
            <Icon.Check width={16} height={16} aria-hidden />
            Passed
          </span>
        )}
      </p>
      {due > 0 && (
        <Link href="/review" className="flex min-h-11 items-center text-sm text-accent-text underline underline-offset-4">
          {due} {due === 1 ? "card" : "cards"} to review
        </Link>
      )}
      <p className="flex min-h-11 items-center text-sm text-muted">
        {passed ? (
          <Link href="/learn" className="flex min-h-11 items-center text-accent-text underline underline-offset-4">
            {countPassed(lessons, passed)} of {lessons.length} {lessons.length === 1 ? "lesson" : "lessons"} passed
          </Link>
        ) : (
          "Reading your progress…"
        )}
      </p>
    </div>
  );
}
