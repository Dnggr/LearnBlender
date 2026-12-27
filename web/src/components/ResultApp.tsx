"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { LessonRow } from "@/lib/lessons";
import { recordPass, type Recorded } from "@/lib/recordPass";
import { adviceFor, decodeResult, judgeResult, type ResultLesson, type Verdict } from "@/lib/result";
import { unbroken } from "@/lib/unbroken";
import { Confetti, Icon } from "./ui";

function savedMessage(saved: Recorded): string {
  if (!saved.lesson) return "Your browser blocked saving, so the lesson is not ticked off. Allow this site to store data, then press Send to site in Blender again.";
  if (!saved.cards) return "The lesson is ticked off, but your browser had no room for its review cards.";
  return "The lesson is ticked off, and its cards are waiting for you on the page Review.";
}

/** The result in one line, for a screen reader: the browser goes to the part after `#`, so none begins to read by itself. */
export function resultInWords(verdict: Verdict): string {
  if (verdict.kind === "passed") return `Lesson passed. All ${verdict.total} checks passed.`;
  if (verdict.kind === "failed") return `Not there yet. ${verdict.passed} of ${verdict.total} checks passed.`;
  return "Result not saved.";
}

/** Reads the result in the address after `#`, shows it, and saves it if it is a pass. */
export default function ResultApp({ lessons }: { lessons: ResultLesson[] }) {
  const [result, setResult] = useState<{ verdict: Verdict; saved: Recorded | null } | null>(null);
  useEffect(() => {
    const read = () => {
      const verdict = judgeResult(decodeResult(location.hash), lessons);
      setResult({ verdict, saved: verdict.kind === "passed" ? recordPass(verdict.lesson, verdict.total) : null });
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, [lessons]);

  return (
    <>
      {result ? <Result lessons={lessons} {...result} /> : <p className="text-muted">Reading your result…</p>}
      <p role="status" className="sr-only">
        {result && resultInWords(result.verdict)}
      </p>
    </>
  );
}

function Result({ lessons, verdict, saved }: { lessons: ResultLesson[]; verdict: Verdict; saved: Recorded | null }) {
  switch (verdict.kind) {
    case "passed":
      return (
        <>
          <Confetti fire />
          <LessonName lesson={verdict.lesson} />
          <Heading>Lesson passed</Heading>
          <p className="mt-4 flex items-center gap-2 text-good font-semibold">
            <Icon.Check aria-hidden />
            All {verdict.total} checks passed
          </p>
          {saved && <p className="mt-3 text-muted leading-relaxed">{savedMessage(saved)}</p>}
          <div className="mt-8 flex flex-wrap gap-3">
            <NextLink next={lessons[lessons.indexOf(verdict.lesson) + 1]} />
            {saved?.cards && (
              <Link href="/review" className="btn btn-ghost px-6 py-3.5 text-base">
                Review the cards
              </Link>
            )}
            <Link href={`/learn/${verdict.lesson.id}`} className="btn btn-ghost px-6 py-3.5 text-base">
              Back to the lesson
            </Link>
          </div>
        </>
      );
    case "failed":
      return (
        <>
          <LessonName lesson={verdict.lesson} />
          <Heading>Not there yet</Heading>
          <p className="mt-4 font-semibold">
            {verdict.passed} of {verdict.total} checks passed. Fix this in Blender, then press Check my work again:
          </p>
          <ul className="mt-5 grid gap-3">
            {verdict.failed.map((check, i) => (
              <li key={i} className="rounded-md bg-card p-4 flex gap-3">
                <Icon.Close className="shrink-0 mt-0.5 text-bad" aria-hidden />
                <div>
                  <p className="font-semibold">{check.label}</p>
                  <p className="mt-1 text-sm text-muted leading-relaxed">{adviceFor(check, verdict.failed)}</p>
                </div>
              </li>
            ))}
          </ul>
          <BackLink lesson={verdict.lesson} />
        </>
      );
    case "outdated":
      return (
        <Problem lesson={verdict.lesson}>
          This result doesn&apos;t match the current version of the lesson, so install the latest extension and check your work again.
        </Problem>
      );
    case "unknown-lesson":
      return <Problem>This result is for a lesson that isn&apos;t on this site.</Problem>;
    case "invalid":
      return <Problem>This result link is damaged or incomplete, so press Send to site in Blender again.</Problem>;
  }
}

function Heading({ children }: { children: React.ReactNode }) {
  return <h1 className="font-display text-4xl md:text-5xl font-semibold">{children}</h1>;
}

function LessonName({ lesson }: { lesson: LessonRow }) {
  return (
    <p className="mb-2 text-sm text-muted">
      {lesson.number} {lesson.title}
    </p>
  );
}

/** On to the lesson after the one that was passed. */
function NextLink({ next }: { next?: LessonRow }) {
  return (
    <Link href={next ? `/learn/${next.id}` : "/learn"} className="btn btn-primary px-6 py-3.5 text-base">
      {next ? `Next lesson: ${unbroken(next.number)}` : "All lessons"}
      {next && <Icon.Next width={18} height={18} aria-hidden />}
    </Link>
  );
}

function BackLink({ lesson }: { lesson?: LessonRow }) {
  return (
    <Link href={lesson ? `/learn/${lesson.id}` : "/"} className="btn btn-primary mt-8 px-6 py-3.5 text-base">
      {lesson ? "Back to the lesson" : "Go to the home page"}
    </Link>
  );
}

function Problem({ lesson, children }: { lesson?: LessonRow; children: React.ReactNode }) {
  return (
    <>
      <Heading>Result not saved</Heading>
      <p className="mt-4 text-muted leading-relaxed">{children}</p>
      <BackLink lesson={lesson} />
    </>
  );
}
