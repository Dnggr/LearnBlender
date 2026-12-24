"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { exerciseName, type Lesson } from "@/lib/lessons";
import { loadProgress } from "@/lib/progress";
import { Icon } from "./ui";

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-12 first:mt-8 md:first:mt-0">
      <h2 className="font-[family-name:var(--font-display)] text-2xl font-bold tracking-tight">{title}</h2>
      {children}
    </section>
  );
}

/** The hotkey as keycaps, and the menu path that does the same thing. */
export function Shortcut({ keys, menu }: { keys?: string; menu?: string }) {
  if (!keys && !menu) return null;
  return (
    <p className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-sm text-muted">
      {keys && (
        <span className="inline-flex flex-wrap items-center gap-1">
          {keys.split(" + ").map((k, i) => (
            <span key={k} className="inline-flex items-center gap-1">
              {i > 0 && "+"}
              <kbd className="key-chip inline-block border-b-2 border-black/50 bg-white/15 text-fg">{k}</kbd>
            </span>
          ))}
        </span>
      )}
      {keys && menu && "or"}
      {menu && <span className="font-medium text-fg/85">{menu}</span>}
    </p>
  );
}

interface YourTurnProps {
  lesson: Lesson;
  /** whether the viewer shows the exercise's model now */
  showing: boolean;
  /** shows that model, or goes back to the finished one */
  onToggleModel(): void;
}

export function YourTurn({ lesson, showing, onToggleModel }: YourTurnProps) {
  const [passed, setPassed] = useState(false);
  useEffect(() => {
    const read = () => setPassed(lesson.id in loadProgress());
    read();
    // "Send to site" opens a new tab, so a pass can arrive while this one is open.
    window.addEventListener("storage", read);
    return () => window.removeEventListener("storage", read);
  }, [lesson.id]);

  return (
    <Section title="Your turn">
      {passed && (
        <p className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-good/15 px-3 py-1 text-sm font-semibold text-good">
          <Icon.Check width={16} height={16} aria-hidden />
          Passed
        </p>
      )}
      <p className="mt-3 leading-relaxed">{lesson.exercise}</p>
      {lesson.exerciseModel && (
        <button type="button" aria-pressed={showing} onClick={onToggleModel} className={`btn btn-ghost mt-4 min-h-11 px-5 ${showing ? "ring-2 ring-accent" : ""}`}>
          See the {exerciseName(lesson)} in 3D
        </button>
      )}
      <h3 className="mt-6 font-semibold">What the extension will check</h3>
      <ul className="mt-2 grid list-disc gap-1.5 pl-5 text-muted marker:text-accent">
        {lesson.checks.map((check, i) => (
          <li key={i}>{check.label}</li>
        ))}
      </ul>
      <Link href="/extension" className="btn btn-primary mt-6 px-6 py-3.5">
        Get the extension
      </Link>
    </Section>
  );
}

/** Hints open one at a time, so the learner can stop at the first one that helps. */
export function Hints({ hints }: { hints: string[] }) {
  const [shown, setShown] = useState(0);
  return (
    <Section title="Hints">
      <p className="mt-3 text-muted leading-relaxed">Stuck? Open one hint, then try again before you open the next.</p>
      <ol aria-live="polite" className="grid">
        {hints.slice(0, shown).map((hint, i) => (
          <li key={hint} className="fade-up mt-3 rounded-2xl border border-line bg-white/[0.04] p-4 leading-relaxed">
            <span className="block text-sm font-semibold text-accent">Hint {i + 1}</span>
            {hint}
          </li>
        ))}
      </ol>
      {shown < hints.length && (
        <button type="button" onClick={() => setShown(shown + 1)} className="btn btn-ghost mt-4 min-h-11 px-5">
          Show hint {shown + 1}
        </button>
      )}
    </Section>
  );
}

export function ReviewCards({ cards }: { cards: Lesson["cards"] }) {
  return (
    <Section title="Review cards">
      <p className="mt-3 text-muted leading-relaxed">Answer in your head, then tap to check. These cards join your review deck when you pass the lesson.</p>
      <ul className="mt-4 grid gap-2.5">
        {cards.map((card) => (
          <ReviewCard key={card.q} {...card} />
        ))}
      </ul>
    </Section>
  );
}

function ReviewCard({ q, a }: { q: string; a: string }) {
  const [open, setOpen] = useState(false);
  return (
    <li>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="w-full rounded-2xl border border-line bg-white/[0.04] p-4 text-left transition-colors hover:bg-white/[0.08]"
      >
        <span className="block font-medium">{q}</span>
        <span className={`mt-1 block ${open ? "font-semibold text-accent" : "text-sm text-muted"}`}>{open ? a : "Show answer"}</span>
      </button>
    </li>
  );
}
