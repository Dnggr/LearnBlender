import Link from "next/link";
import { useState } from "react";
import type { Lesson } from "@/lib/lessons";
import { recordPass } from "@/lib/recordPass";
import { ScreenTitle, Section } from "../LessonParts";
import { Icon } from "../ui";
import { usePassed } from "../usePassed";

const LINK = "inline-flex min-h-11 items-center text-accent-text underline underline-offset-4";

interface ExerciseScreenProps {
  lesson: Lesson;
  /** how many hints are open */
  hintsShown: number;
  onShowHint(): void;
}

/** What to build without steps, how it is checked, and help for it. */
export default function ExerciseScreen({ lesson, hintsShown, onShowHint }: ExerciseScreenProps) {
  const { exercise, starter, checks, hints, manual } = lesson;
  /** null until this browser's progress is read */
  const passedLessons = usePassed();
  const passed = passedLessons?.has(lesson.id);
  const [message, setMessage] = useState("");

  /** For the phone beside the PC: Send to site only reaches the browser on the PC. */
  const tickOff = () => {
    const saved = recordPass(lesson, checks.length);
    setMessage(saved.lesson ? "Ticked off. Its review cards are in your deck." : "Your browser blocked saving. Allow this site to store data, then try again.");
    window.dispatchEvent(new Event("storage")); // `usePassed` reads again
  };
  return (
    <>
      <ScreenTitle>Your turn</ScreenTitle>
      {passed && (
        <p className="mt-3 inline-flex items-center gap-1.5 rounded-sm bg-good/15 px-3 py-1 text-sm font-semibold text-good">
          <Icon.Check width={16} height={16} aria-hidden />
          Passed
        </p>
      )}
      <p className="mt-3 text-lg leading-normal">{exercise}</p>
      {starter && (
        <Section title="Get the starter">
          <p className="mt-2 leading-relaxed text-muted">The starter comes with the Blearn extension. In Blender, open the Blearn tab, pick this lesson and press Load starter file.</p>
          <Link href="/extension" className={LINK}>
            Get the extension
          </Link>
        </Section>
      )}
      {checks.length > 0 && (
        <Section title="What will be checked">
          <ul className="mt-2 grid list-disc gap-1.5 pl-5 text-muted marker:text-fg">
            {checks.map(({ label }, i) => (
              <li key={i}>{label}</li>
            ))}
          </ul>
          <p className="mt-3 leading-relaxed text-muted">When you are done, press Check my work in the Blearn tab. It tells you what to fix. When every check passes, press Send to site.</p>
          {passedLessons && !passed && (
            <>
              <p className="mt-3 leading-relaxed text-muted">Is Blender on another device than this page? Send to site can&apos;t reach it here.</p>
              <button type="button" onClick={tickOff} className="btn btn-ghost mt-2 min-h-11 px-5">
                Every check passed: tick it off here
              </button>
            </>
          )}
          <p role="status" className="mt-2 font-semibold empty:hidden">
            {message}
          </p>
        </Section>
      )}
      {hints.length > 0 && (
        <Section title="Hints">
          <p className="mt-2 leading-relaxed text-muted">Stuck? Open one hint, then try again before you open the next.</p>
          <ol aria-live="polite" className="grid">
            {hints.slice(0, hintsShown).map((hint, i) => (
              <li key={hint} className="mt-3 rounded-md bg-card p-4 leading-relaxed">
                <span className="block text-sm font-semibold text-muted">Hint {i + 1}</span>
                {hint}
              </li>
            ))}
          </ol>
          {hintsShown < hints.length && (
            <button type="button" onClick={onShowHint} className="btn btn-ghost mt-4 min-h-11 px-5">
              Show hint {hintsShown + 1}
            </button>
          )}
        </Section>
      )}
      <Section title="Read more">
        <a href={manual} target="_blank" rel="noreferrer" className={LINK}>
          Blender Manual (new tab)
        </a>
      </Section>
    </>
  );
}
