"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { lessonNumber, type Lesson } from "@/lib/lessons";
import { loadProgress, markPassed } from "@/lib/progress";
import { decodeResult, judgeResult, type Verdict } from "@/lib/result";
import { loadDeck, newCard, saveDeck } from "@/lib/srs";
import { Confetti, Icon } from "./ui";

/** Ticks the lesson and adds its review cards. Returns false if this browser can't save. */
function recordPass(lesson: Lesson, total: number): boolean {
  const fresh = Object.fromEntries(lesson.cards.map((_, i) => [`${lesson.id}:${i}`, newCard()]));
  try {
    saveDeck({ ...fresh, ...loadDeck() });
  } catch {
    return false;
  }
  markPassed(lesson.id, total, total);
  return lesson.id in loadProgress();
}

/** Reads the result in the address after `#`, shows it, and saves it if it is a pass. */
export default function ResultApp() {
  const [result, setResult] = useState<{ verdict: Verdict; saved: boolean } | null>(null);
  useEffect(() => {
    const read = () => {
      const verdict = judgeResult(decodeResult(location.hash));
      setResult({ verdict, saved: verdict.kind === "passed" && recordPass(verdict.lesson, verdict.total) });
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  if (!result) return <p className="text-muted">Reading your result…</p>;
  const { verdict, saved } = result;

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
          <p className="mt-3 text-muted leading-relaxed">
            {saved
              ? "The lesson is ticked off, and its review cards are saved in this browser."
              : "Your browser blocked saving, so the lesson is not ticked off. Allow this site to store data, then press Send to site in Blender again."}
          </p>
          <BackLink lesson={verdict.lesson} />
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
            {verdict.failed.map((check) => (
              <li key={check.label} className="glass rounded-2xl p-4 flex gap-3">
                <Icon.Close className="shrink-0 mt-0.5 text-bad" aria-hidden />
                <div>
                  <p className="font-semibold">{check.label}</p>
                  {check.hint && <p className="mt-1 text-sm text-muted leading-relaxed">{check.hint}</p>}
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
  return <h1 className="font-[family-name:var(--font-display)] text-4xl md:text-5xl font-bold tracking-tight">{children}</h1>;
}

function LessonName({ lesson }: { lesson: Lesson }) {
  return (
    <p className="mb-2 text-sm text-muted">
      {lessonNumber(lesson)} {lesson.title}
    </p>
  );
}

function BackLink({ lesson }: { lesson?: Lesson }) {
  return (
    <Link href={lesson ? `/learn/${lesson.id}` : "/"} className="btn btn-primary mt-8 px-6 py-3.5 text-base">
      {lesson ? "Back to the lesson" : "Go to the home page"}
    </Link>
  );
}

function Problem({ lesson, children }: { lesson?: Lesson; children: React.ReactNode }) {
  return (
    <>
      <Heading>Result not saved</Heading>
      <p className="mt-4 text-muted leading-relaxed">{children}</p>
      <BackLink lesson={lesson} />
    </>
  );
}
