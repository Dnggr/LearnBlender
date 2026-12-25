"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { isOlder } from "@/lib/extension";
import { lessonNumber, type Lesson } from "@/lib/lessons";
import { recordPass, type Recorded } from "@/lib/recordPass";
import { adviceFor, decodeResult, judgeResult, type Verdict } from "@/lib/result";
import { Confetti, Icon } from "./ui";

function savedMessage(saved: Recorded): string {
  if (!saved.lesson) return "Your browser blocked saving, so the lesson is not ticked off. Allow this site to store data, then press Send to site in Blender again.";
  if (!saved.cards) return "The lesson is ticked off, but your browser had no room for its review cards.";
  return "The lesson is ticked off, and its review cards are saved in this browser.";
}

/** Reads the result in the address after `#`, shows it, and saves it if it is a pass. */
export default function ResultApp() {
  const [result, setResult] = useState<{ verdict: Verdict; saved: Recorded | null; old: boolean } | null>(null);
  useEffect(() => {
    const read = () => {
      const payload = decodeResult(location.hash);
      const verdict = judgeResult(payload);
      setResult({ verdict, saved: verdict.kind === "passed" ? recordPass(verdict.lesson, verdict.total) : null, old: payload !== null && isOlder(payload.ext) });
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  return (
    <>
      {/* There from the start, because a screen reader only says what changes in a place it knows. */}
      <p role="status" className="sr-only">
        {result && summaryOf(result.verdict)}
      </p>
      {result ? <Result verdict={result.verdict} saved={result.saved} /> : <p className="text-muted">Reading your result…</p>}
      {result?.old && (
        <p className="mt-8 rounded-md bg-card p-4 leading-relaxed">
          There is a newer Blearn extension, with more lessons and better checks.{" "}
          <Link href="/extension" className="text-accent-text underline underline-offset-4">
            Get the new version
          </Link>
        </p>
      )}
      <noscript>This page needs JavaScript to read the result.</noscript>
    </>
  );
}

function summaryOf(verdict: Verdict): string {
  if (verdict.kind === "passed") return `Lesson passed. All ${verdict.total} checks passed.`;
  if (verdict.kind === "failed") return `Not there yet. ${verdict.passed} of ${verdict.total} checks passed.`;
  return "Result not saved.";
}

function Result({ verdict, saved }: { verdict: Verdict; saved: Recorded | null }) {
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
