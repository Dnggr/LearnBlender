"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { hotspotsForStep } from "@/lib/hotspots";
import { lessonNumber, modelUrl, type Hotspot, type Lesson } from "@/lib/lessons";
import { Hints, ReviewCards, Section, Shortcut, YourTurn } from "./LessonParts";
import ModelView from "./ModelView";
import { Icon } from "./ui";

const stepButtonId = (stepId: string) => `show-${stepId}`;
const partButtonId = (hotspotId: string) => `part-${hotspotId}`;

/** Scrolls smoothly unless the person asked for less motion. */
function scrollTo(el: HTMLElement | null, block: ScrollLogicalPosition) {
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el?.scrollIntoView({ behavior: calm ? "auto" : "smooth", block });
}

export default function LessonView({ lesson }: { lesson: Lesson }) {
  /** the step shown in the viewer; null is the finished model */
  const [stepId, setStepId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const cardRef = useRef<HTMLDivElement>(null);

  const spots = useMemo(() => hotspotsForStep(lesson.hotspots, stepId), [lesson, stepId]);
  const numbers = useMemo(() => Object.fromEntries(lesson.hotspots.map((h, i) => [h.id, i + 1])), [lesson]);
  const stepIndex = lesson.steps.findIndex((s) => s.id === stepId);
  const step = lesson.steps[stepIndex];
  const selected = lesson.hotspots.find((h) => h.id === selectedId);

  // On a phone the card opens under the viewer, which can be below the fold.
  useEffect(() => {
    if (selectedId) scrollTo(cardRef.current, "nearest");
  }, [selectedId]);

  const showStep = (id: string | null) => {
    setStepId(id);
    setSelectedId(null);
  };

  /** From the list: a part that is not on the current step's model is shown on the finished one. */
  const choosePart = (h: Hotspot) => {
    if (!spots.includes(h)) setStepId(null);
    setSelectedId(h.id);
  };

  const closeCard = () => {
    if (selectedId) document.getElementById(partButtonId(selectedId))?.focus({ preventScroll: true });
    setSelectedId(null);
  };

  /** Shows a step and brings its text into view, clear of the viewer on a phone. */
  const goToStep = (id: string, block: ScrollLogicalPosition = "start") => {
    showStep(id);
    const button = document.getElementById(stepButtonId(id));
    button?.focus({ preventScroll: true });
    scrollTo(button?.closest("li") ?? null, block);
  };

  return (
    <main className="mx-auto w-full max-w-6xl flex-1 px-5 pt-3 pb-28 md:pt-5 md:pb-16">
      <header>
        <p className="text-sm text-muted">Lesson {lessonNumber(lesson)}</p>
        <h1 className="font-[family-name:var(--font-display)] text-[1.7rem] leading-tight font-bold tracking-tight md:text-4xl">{lesson.title}</h1>
      </header>

      <div className="mt-4 md:mt-6 md:grid md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] md:items-start md:gap-10">
        {/* On a phone only the viewer sticks, with the card hanging under it. On wide screens the whole column does. */}
        <div className="contents md:sticky md:top-4 md:-mx-2 md:flex md:max-h-[calc(100svh-2rem)] md:flex-col md:overflow-y-auto md:px-2 md:pb-2">
          <div className="sticky top-0 z-20 -mx-5 md:contents">
            <div className="relative shrink-0 border-y border-line bg-[#12161f] md:order-1 md:overflow-hidden md:rounded-3xl md:border">
              <ModelView
                url={modelUrl(lesson, step?.model ?? lesson.goal.model)}
                hotspots={spots}
                selectedId={selectedId}
                onSelect={setSelectedId}
                numbers={numbers}
                view={step?.view}
                label={step ? `3D model at step ${stepIndex + 1}` : `3D model: ${lesson.goal.caption}`}
                className="h-[44svh] data-failed:h-28 md:h-[min(42svh,30rem)]"
              />
              <p className="pointer-events-none absolute top-3 left-4 rounded-full bg-black/50 px-3 py-1 text-sm font-semibold">
                {step ? `Step ${stepIndex + 1} of ${lesson.steps.length}` : "Finished model"}
              </p>
              {step && (
                <button type="button" onClick={() => showStep(null)} className="btn btn-ghost absolute top-1.5 right-3 min-h-11 px-4 text-sm">
                  Finished model
                </button>
              )}
              {spots.length === 0 && (
                <p className="absolute inset-x-0 bottom-0 flex flex-wrap items-center justify-center gap-x-1.5 px-4 text-sm text-muted">
                  No parts to tap in this step.
                  <button type="button" onClick={() => showStep(null)} className="min-h-11 text-fg underline underline-offset-4">
                    See the finished model
                  </button>
                </p>
              )}
            </div>

            <div
              ref={cardRef}
              aria-live="polite"
              className="absolute inset-x-0 top-full scroll-mb-16 md:static md:order-3 md:scroll-mb-0"
            >
              {selected && (
                <PartCard
                  key={selected.id}
                  hotspot={selected}
                  number={numbers[selected.id]}
                  stepNumber={lesson.steps.findIndex((s) => s.id === selected.step) + 1}
                  onGoToStep={goToStep}
                  onClose={closeCard}
                />
              )}
            </div>
          </div>

          <div className="mt-4 md:order-2">
            <p className="text-sm text-muted">Tap a part to see how to make it. Drag the model to turn it.</p>
            <ul className="mt-1.5 grid sm:grid-cols-2 sm:gap-x-4">
              {lesson.hotspots.map((h) => (
                <li key={h.id}>
                  <button
                    id={partButtonId(h.id)}
                    type="button"
                    aria-pressed={h.id === selectedId}
                    onClick={() => choosePart(h)}
                    className={`flex min-h-11 w-full items-center gap-3 rounded-xl py-1.5 text-left ${h.id === selectedId ? "font-semibold text-accent" : "hover:text-accent"}`}
                  >
                    <span
                      aria-hidden
                      className={`grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold ${h.id === selectedId ? "bg-accent text-black" : "bg-fg text-bg"}`}
                    >
                      {numbers[h.id]}
                    </span>
                    {h.label}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div>
          <Section title="Goal">
            <p className="mt-3 leading-relaxed">{lesson.goal.caption}</p>
          </Section>

          <Section title="Why it matters">
            <p className="mt-3 leading-relaxed">{lesson.why}</p>
          </Section>

          <Section title="Follow along">
            <p className="mt-3 text-muted leading-relaxed">Tap a step to see it on the model.</p>
            <ol className="mt-4 grid gap-3">
              {lesson.steps.map((s, i) => {
                const active = s.id === stepId;
                return (
                  <li
                    key={s.id}
                    aria-current={active ? "step" : undefined}
                    className={`relative scroll-mt-[calc(44svh+0.75rem)] scroll-mb-20 rounded-2xl border p-4 transition-colors md:scroll-my-4 ${
                      active ? "border-accent bg-accent/10" : "border-line bg-white/[0.04] hover:bg-white/[0.07]"
                    }`}
                  >
                    <div className="flex gap-3.5">
                      <span
                        aria-hidden
                        className={`grid size-8 shrink-0 place-items-center rounded-full font-bold ${active ? "bg-accent text-black" : "bg-white/10"}`}
                      >
                        {i + 1}
                      </span>
                      <div className="min-w-0 pt-1">
                        <p className="leading-relaxed">{s.text}</p>
                        <Shortcut keys={s.key} menu={s.menu} />
                        {/* stretched over the whole step, so any tap on it counts */}
                        <button
                          id={stepButtonId(s.id)}
                          type="button"
                          aria-pressed={active}
                          onClick={() => goToStep(s.id, "nearest")}
                          className="mt-3 text-sm font-semibold text-accent after:absolute after:inset-0 after:rounded-2xl"
                        >
                          {active ? `Showing step ${i + 1}` : `Show step ${i + 1} in 3D`}
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ol>
            <a
              href={lesson.manual}
              target="_blank"
              rel="noreferrer"
              className="mt-4 inline-flex min-h-11 items-center text-accent underline underline-offset-4"
            >
              Read more in the Blender Manual (new tab)
            </a>
          </Section>

          <Section title="Common mistakes">
            <ul className="mt-4 grid gap-5">
              {lesson.mistakes.map((m) => (
                <li key={m.problem} className="border-l-2 border-bad/70 pl-4 leading-relaxed">
                  <p className="font-semibold">{m.problem}</p>
                  <p className="mt-1.5 text-muted">{m.fix}</p>
                </li>
              ))}
            </ul>
          </Section>

          <YourTurn lesson={lesson} />
          <Hints hints={lesson.hints} />
          <ReviewCards cards={lesson.cards} />
        </div>
      </div>
    </main>
  );
}

interface PartCardProps {
  hotspot: Hotspot;
  number: number;
  /** 1-based; 0 when the part has no step */
  stepNumber: number;
  onGoToStep(stepId: string): void;
  onClose(): void;
}

/** How to make the selected part. */
function PartCard({ hotspot, number, stepNumber, onGoToStep, onClose }: PartCardProps) {
  return (
    <section
      aria-label="How to make this"
      className="fade-up max-h-[calc(56svh-4rem)] overflow-y-auto rounded-b-3xl border-b border-accent/50 bg-[#1a202d] px-5 pt-3 pb-5 shadow-[0_24px_40px_rgba(0,0,0,0.6)] md:mt-3 md:max-h-none md:rounded-3xl md:border md:shadow-none"
    >
      <div className="flex items-start gap-3">
        <span aria-hidden className="mt-1.5 grid size-8 shrink-0 place-items-center rounded-full bg-accent font-bold text-black">
          {number}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm text-muted">How to make this</p>
          <h2 className="text-lg leading-snug font-bold">{hotspot.label}</h2>
        </div>
        <button type="button" onClick={onClose} aria-label="Close" className="-mt-1 -mr-2 grid size-11 shrink-0 place-items-center rounded-full text-muted hover:text-fg">
          <Icon.Close aria-hidden />
        </button>
      </div>
      <p className="mt-3 text-[0.95rem] leading-relaxed">{hotspot.how}</p>
      <div className="flex flex-wrap items-center justify-between gap-x-4">
        <Shortcut keys={hotspot.key} menu={hotspot.menu} />
        {hotspot.step && (
          <button type="button" onClick={() => onGoToStep(hotspot.step!)} className="btn btn-primary mt-3 min-h-11 px-5 text-sm">
            Go to step {stepNumber}
          </button>
        )}
      </div>
    </section>
  );
}
