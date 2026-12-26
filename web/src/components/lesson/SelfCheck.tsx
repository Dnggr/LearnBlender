"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { SelfQuestion } from "@/lib/lessons";
import { unbroken } from "@/lib/unbroken";
import { Section } from "../LessonParts";
import { Icon } from "../ui";

export type Answer = "yes" | "no";

/** The first picture among some files, such as those of a paste. */
export const pictureIn = (files: Iterable<File>): File | undefined => [...files].find(({ type }) => type.startsWith("image/"));

/** One question. The advice shows after a No. */
export function Question({ question, answer, onAnswer }: { question: SelfQuestion; answer?: Answer; onAnswer(answer: Answer): void }) {
  // Next keeps the lesson before this one in the document. With the same name, an answer here would clear one there.
  const name = useId();
  return (
    <fieldset className="mt-3 rounded-md bg-card p-4">
      <legend className="sr-only">{question.ask}</legend>
      <p aria-hidden className="leading-relaxed">
        {question.ask}
      </p>
      <div className="mt-3 flex gap-2">
        {(["yes", "no"] as const).map((value) => (
          <label
            key={value}
            className="btn btn-ghost min-h-11 min-w-20 cursor-pointer px-5 has-checked:outline-2 has-checked:outline-fg has-focus-visible:outline-2 has-focus-visible:outline-accent-text"
          >
            <input type="radio" name={name} value={value} checked={answer === value} onChange={() => onAnswer(value)} className="sr-only" />
            {value === "yes" ? "Yes" : "No"}
          </label>
        ))}
      </div>
      <div aria-live="polite">{answer === "no" && <p className="mt-3 leading-relaxed text-muted">{unbroken(question.fix)}</p>}</div>
    </fieldset>
  );
}

/**
 * What no check can measure: does it look good? The learner puts a picture of their own work beside the model of the
 * lesson and answers for themselves. The picture never leaves the browser, and the answers are not kept.
 */
export default function SelfCheck({ questions }: { questions: SelfQuestion[] }) {
  const [picture, setPicture] = useState<string | null>(null);
  const [answers, setAnswers] = useState<Record<number, Answer>>({});
  const input = useRef<HTMLInputElement>(null);
  const show = (file: File | undefined) => {
    if (file) setPicture(URL.createObjectURL(file));
  };

  // The browser keeps the file in memory for as long as it has an address.
  useEffect(() => () => void (picture && URL.revokeObjectURL(picture)), [picture]);
  useEffect(() => {
    const paste = (event: ClipboardEvent) => {
      const file = pictureIn(event.clipboardData?.files ?? []);
      if (!file) return;
      event.preventDefault();
      setPicture(URL.createObjectURL(file));
    };
    document.addEventListener("paste", paste);
    return () => document.removeEventListener("paste", paste);
  }, []);

  const allYes = questions.every((_, i) => answers[i] === "yes");
  return (
    <Section title="Compare it yourself">
      <p className="mt-2 leading-relaxed text-muted">
        {unbroken("The checks count and measure. They can't see whether it looks good, but you can. Press Win + Shift + S and mark your model in Blender. Then press Ctrl + V on this page. Your picture stays on your PC.")}
      </p>
      {picture && (
        // eslint-disable-next-line @next/next/no-img-element -- a picture from the learner's PC, which the server never sees
        <img src={picture} alt="Your own work" className="mt-4 max-h-96 w-full rounded-md bg-card object-contain" />
      )}
      <button type="button" onClick={() => input.current?.click()} className="btn btn-ghost mt-4 min-h-11 px-5">
        {picture ? "Choose another picture" : "Choose a picture"}
      </button>
      <input
        ref={input}
        type="file"
        accept="image/*"
        aria-label="A picture of your own work"
        className="hidden"
        onChange={(event) => {
          show(event.target.files?.[0]);
          event.target.value = ""; // so the same file can be picked again after it changed
        }}
      />
      <p className="mt-6 leading-relaxed text-muted">Now look at both, and answer honestly.</p>
      {questions.map((question, i) => (
        <Question key={question.ask} question={question} answer={answers[i]} onAnswer={(answer) => setAnswers((known) => ({ ...known, [i]: answer }))} />
      ))}
      <div aria-live="polite">
        {allYes && (
          <p className="mt-4 inline-flex items-center gap-1.5 rounded-sm bg-good/15 px-3 py-1 text-sm font-semibold text-good">
            <Icon.Check width={16} height={16} aria-hidden />
            All yes. Keep this one for your portfolio.
          </p>
        )}
      </div>
    </Section>
  );
}
