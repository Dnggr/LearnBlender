"use client";

import Link from "next/link";
import { useState } from "react";
import { countPassed, groupByLevel, nextLesson } from "@/lib/course";
import type { LessonRow } from "@/lib/lessons";
import { matches } from "@/lib/search";
import { Icon } from "./ui";
import SearchField from "./SearchField";
import { usePassed } from "./usePassed";

/**
 * Every level with its lessons under it, as Blender lists the things in a file. Until progress is read no row says
 * whether it is passed.
 */
export default function LessonList({ lessons }: { lessons: LessonRow[] }) {
  const passed = usePassed();
  const [typed, setTyped] = useState("");
  const nextId = passed && nextLesson(lessons, passed)?.id;

  const levels = groupByLevel(lessons)
    .map((level) => ({ ...level, shown: level.lessons.filter((lesson) => matches(typed, `${level.name} ${lesson.number} ${lesson.title} ${lesson.about}`)) }))
    .filter((level) => !typed.trim() || level.shown.length > 0);
  const count = levels.reduce((sum, level) => sum + level.shown.length, 0);

  return (
    <>
      <p className="mt-2 text-sm text-muted">
        {passed ? `${countPassed(lessons, passed)} of ${lessons.length} ${lessons.length === 1 ? "lesson" : "lessons"} passed` : "Reading your progress…"}
      </p>
      <SearchField label="Search for a lesson, such as &quot;bevel&quot; or &quot;walk&quot;" value={typed} onChange={setTyped} found={`${count} ${count === 1 ? "lesson" : "lessons"} found`} />
      {typed.trim() && count === 0 && <p className="mt-6">No lesson found. Try another word.</p>}
      <ol className="mt-4 grid gap-0.5">
        {levels.map((level) => {
          const empty = level.lessons.length === 0;
          return (
            <li key={level.number} className="rounded-md bg-card">
              <div className={`flex gap-3 rounded-md px-3 py-2.5 ${empty ? "" : "bg-head"}`}>
                <span aria-hidden className={`w-4 shrink-0 text-center font-display text-xl font-semibold ${empty ? "text-muted" : ""}`}>
                  {level.number}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-3">
                    <h2 className={`font-display text-xl font-semibold ${empty ? "text-muted" : ""}`}>
                      <span className="sr-only">Level {level.number}: </span>
                      {level.name}
                    </h2>
                    {passed && !empty && (
                      <span className="shrink-0 text-sm text-muted">
                        {countPassed(level.lessons, passed)} of {level.lessons.length} passed
                      </span>
                    )}
                  </div>
                  <p className="text-sm leading-relaxed text-muted">{level.learn}</p>
                  {empty && <p className="mt-1 text-sm text-muted">No lessons written yet.</p>}
                </div>
              </div>
              {!empty && (
                <ol className="p-1">
                  {level.shown.map((lesson) => (
                    <li key={lesson.id}>
                      <Row lesson={lesson} state={!passed ? "unknown" : passed.has(lesson.id) ? "passed" : lesson.id === nextId ? "next" : "open"} />
                    </li>
                  ))}
                </ol>
              )}
            </li>
          );
        })}
      </ol>
    </>
  );
}

function Row({ lesson, state }: { lesson: LessonRow; state: "unknown" | "passed" | "next" | "open" }) {
  const next = state === "next";
  return (
    <Link
      href={`/learn/${lesson.id}`}
      className={`flex min-h-11 items-center gap-3 rounded-sm px-2 py-2 text-[0.95rem] leading-snug focus-visible:-outline-offset-2 ${next ? "bg-accent font-semibold text-white focus-visible:outline-white" : "hover:bg-white/5"}`}
    >
      <span aria-hidden className="grid size-4 shrink-0 place-items-center">
        {state === "passed" && <Icon.Check width={16} height={16} strokeWidth={3} className="text-good" />}
        {state === "open" && <span className="size-2.5 rounded-full border border-muted" />}
        {next && <Icon.Play width={16} height={16} />}
      </span>
      <span className={`w-11 shrink-0 whitespace-nowrap ${next ? "" : "text-muted"}`}>{lesson.number}</span>
      <span className="min-w-0 flex-1">{lesson.title}</span>
      {state === "passed" && <span className="shrink-0 text-sm text-good max-sm:sr-only">Passed</span>}
      {state === "open" && <span className="sr-only">Not passed yet</span>}
      {next && <span className="shrink-0 text-sm">Do next</span>}
    </Link>
  );
}
