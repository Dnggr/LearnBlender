import Link from "next/link";
import { useLayoutEffect, useRef } from "react";
import type { Lesson } from "@/lib/lessons";
import { wholeIds } from "@/lib/wholeIds";
import { ScreenTitle, Section } from "../LessonParts";
import { Icon } from "../ui";
import { usePassed } from "../usePassed";
import SelfCheck from "./SelfCheck";
import TickList from "./TickList";

const LINK = "inline-flex min-h-11 items-center text-accent-text underline underline-offset-4";

interface ExerciseScreenProps {
  lesson: Lesson;
  /** how many hints are open */
  hintsShown: number;
  onShowHint(): void;
}

/** The exercise: each line is a paragraph, and lines that begin with "- " are a list together. */
function Task({ text }: { text: string }) {
  const parts: (string | string[])[] = [];
  for (const line of wholeIds(text).split("\n")) {
    const last = parts.at(-1);
    if (!line.startsWith("- ")) parts.push(line);
    else if (Array.isArray(last)) last.push(line.slice(2));
    else parts.push([line.slice(2)]);
  }
  return (
    <div className="mt-3 grid gap-3 text-lg leading-normal">
      {parts.map((part, i) =>
        Array.isArray(part) ? (
          <ul key={i} className="grid list-disc gap-2 pl-5 marker:text-muted">
            {part.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        ) : (
          <p key={i}>{part}</p>
        ),
      )}
    </div>
  );
}

/** What to build without steps, how it is checked, and help for it. */
export default function ExerciseScreen({ lesson, hintsShown, onShowHint }: ExerciseScreenProps) {
  const passed = usePassed()?.has(lesson.id);
  const hintList = useRef<HTMLOListElement>(null);
  const asked = useRef(false);
  // The button moves down below the new hint, and the focus with it. So the hint gets the focus, which also reads it out.
  useLayoutEffect(() => {
    if (!asked.current) return;
    asked.current = false;
    (hintList.current?.lastElementChild as HTMLElement | null)?.focus();
  }, [hintsShown]);
  const showHint = () => {
    asked.current = true;
    onShowHint();
  };
  const { exercise, exerciseContinues, exerciseFromNothing, checks, selfCheck, tickList, hints, manual } = lesson;
  const starter = exerciseFromNothing ? undefined : lesson.starter;
  return (
    <>
      <ScreenTitle>Your turn</ScreenTitle>
      {passed && (
        <p className="mt-3 inline-flex items-center gap-1.5 rounded-sm bg-good/15 px-3 py-1 text-sm font-semibold text-good">
          <Icon.Check width={16} height={16} aria-hidden />
          Passed
        </p>
      )}
      <Task text={exercise} />
      {starter && (
        <Section title={exerciseContinues ? "Go on in the same file" : "Get the starter"}>
          <p className="mt-2 leading-relaxed text-muted">
            {exerciseContinues
              ? "What you need is already in the Blender file from the steps, so don't load the starter again. If it is gone, start a new file, click the gray cube and press Delete. Then open the Blearn tab, pick this lesson and press Load starter file."
              : "The starter comes with the Blearn extension. In Blender, move the mouse over the 3D viewport and press N if the sidebar is closed. Open the Blearn tab, pick this lesson and press Load starter file."}
          </p>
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
          <p className="mt-3 leading-relaxed text-muted">When you are done, open the Blearn tab in the sidebar of the 3D viewport, pick this lesson and press Check my work. N opens the sidebar. The check tells you what to fix. When every check passes, press Send to site.</p>
          {/* A lesson with a starter has this link above, where the starter is. */}
          {!starter && (
            <Link href="/extension" className={LINK}>
              Get the extension
            </Link>
          )}
        </Section>
      )}
      {hints.length > 0 && (
        <Section title="Hints">
          <p className="mt-2 leading-relaxed text-muted">Stuck? Open one hint, then try again before you open the next.</p>
          <ol ref={hintList} className="grid">
            {hints.slice(0, hintsShown).map((hint, i) => (
              <li key={hint} tabIndex={-1} className="mt-3 rounded-md bg-card p-4 leading-relaxed">
                <span className="block text-sm font-semibold text-muted">Hint {i + 1}</span>
                {wholeIds(hint)}
              </li>
            ))}
          </ol>
          {hintsShown < hints.length && (
            <button type="button" onClick={showHint} className="btn btn-ghost mt-4 min-h-11 px-5">
              Show hint {hintsShown + 1}
            </button>
          )}
        </Section>
      )}
      {tickList && <TickList lessonId={lesson.id} entries={tickList} />}
      {selfCheck && <SelfCheck questions={selfCheck} />}
      <Section title="Read more">
        <a href={manual} target="_blank" rel="noreferrer" className={LINK}>
          Blender Manual (new tab)
        </a>
      </Section>
    </>
  );
}
