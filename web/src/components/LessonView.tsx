"use client";

import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { hotspotsForModel, modelForStep, stepShowing } from "@/lib/hotspots";
import { exerciseName, lessonNumber, modelUrl, type Hotspot, type Lesson } from "@/lib/lessons";
import { Hints, ReviewCards, Section, Shortcut, YourTurn } from "./LessonParts";
import ModelView from "./ModelView";
import { Icon } from "./ui";

const NO_SPOTS: Hotspot[] = [];

const stepButtonId = (stepId: string) => `show-${stepId}`;
const partButtonId = (hotspotId: string) => `part-${hotspotId}`;

/** Scrolls smoothly unless the person asked for less motion, or it is a long way. */
function scrollTo(el: HTMLElement | null, block: ScrollLogicalPosition, jump = false) {
  const calm = jump || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el?.scrollIntoView({ behavior: calm ? "auto" : "smooth", block });
}

export default function LessonView({ lesson }: { lesson: Lesson }) {
  /** the step shown in the viewer; null is the finished model */
  const [stepId, setStepId] = useState<string | null>(null);
  /** whether the viewer shows what to build in Your turn, instead of a step or the finished model */
  const [showExercise, setShowExercise] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  /** where the learner was reading, if opening the card took them away from it */
  const readingAt = useRef<number | null>(null);

  const exerciseModel = showExercise ? lesson.exerciseModel : undefined;
  const model = exerciseModel ?? modelForStep(lesson, stepId);
  const spots = useMemo(() => (exerciseModel ? NO_SPOTS : hotspotsForModel(lesson, model)), [lesson, model, exerciseModel]);
  const numbers = useMemo(() => Object.fromEntries(lesson.hotspots.map((h, i) => [h.id, i + 1])), [lesson]);
  const stepIndex = lesson.steps.findIndex((s) => s.id === stepId);
  const step = lesson.steps[stepIndex];
  const selected = lesson.hotspots.find((h) => h.id === selectedId);

  // On a phone the card is part of the page, under the place where the viewer starts. That can be
  // below the fold, or far above the step the learner is reading.
  useEffect(() => {
    if (!selectedId) return;
    const card = cardRef.current!;
    // the scroll margins are the room taken by the viewer above and the navigation below
    const { scrollMarginTop, scrollMarginBottom } = getComputedStyle(card);
    const room = window.innerHeight - parseFloat(scrollMarginTop) - parseFloat(scrollMarginBottom);
    // A card that does not fit starts at its heading, not at its last line.
    scrollTo(card, card.offsetHeight > room ? "start" : "nearest", readingAt.current !== null);
  }, [selectedId]);

  const select = (id: string | null) => {
    if (!id) readingAt.current = null;
    else if (!selectedId && cardRef.current!.getBoundingClientRect().top < 0) readingAt.current = window.scrollY;
    setSelectedId(id);
  };

  const showStep = (id: string | null) => {
    setStepId(id);
    setShowExercise(false);
    select(null);
  };

  const toggleExerciseModel = () => {
    showStep(null);
    setShowExercise(!showExercise);
  };

  /** From the list: a part that is not on the current model is shown on one that has it. */
  const choosePart = (h: Hotspot) => {
    setStepId(stepShowing(lesson, h, stepId));
    setShowExercise(false);
    select(h.id);
  };

  /** Closes the card and goes back to where the learner was reading. */
  const closeCard = () => {
    if (selectedId) document.getElementById(partButtonId(selectedId))?.focus({ preventScroll: true });
    const back = readingAt.current;
    const cardInView = cardRef.current!.getBoundingClientRect().bottom > 0;
    flushSync(() => select(null));
    if (back !== null && cardInView) window.scrollTo({ top: back });
  };

  const onKeyDown = useEffectEvent((e: KeyboardEvent) => {
    if (e.key === "Escape" && selectedId) closeCard();
  });
  useEffect(() => {
    const listener = (e: KeyboardEvent) => onKeyDown(e);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, []);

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
        {/* On a phone only the viewer sticks, and the card scrolls away with the page. On wide screens the whole column sticks. */}
        <div className="contents md:sticky md:top-4 md:-mx-2 md:flex md:max-h-[calc(100svh-2rem)] md:flex-col md:overflow-y-auto md:px-2 md:pb-2">
          <div className="sticky top-0 z-20 -mx-5 md:contents">
            <div className="relative shrink-0 border-y border-line bg-[#12161f] md:order-1 md:overflow-hidden md:rounded-3xl md:border">
              <ModelView
                url={modelUrl(lesson, model)}
                hotspots={spots}
                selectedId={selectedId}
                stepId={step?.id}
                onSelect={select}
                numbers={numbers}
                view={step?.view}
                label={
                  exerciseModel
                    ? `3D model of the ${exerciseName(lesson)} to build in Your turn`
                    : step
                      ? `3D model at step ${stepIndex + 1}`
                      : `3D model: ${lesson.goal.caption}`
                }
                className="h-[44svh] data-failed:h-28 md:h-[min(42svh,30rem)]"
              />
              <p className="pointer-events-none absolute top-3 left-4 rounded-full bg-black/50 px-3 py-1 text-sm font-semibold">
                {exerciseModel ? `Build this ${exerciseName(lesson)}` : step ? `Step ${stepIndex + 1} of ${lesson.steps.length}` : "Finished model"}
              </p>
              {(step || exerciseModel) && (
                <button type="button" onClick={() => showStep(null)} className="btn btn-ghost absolute top-1.5 right-3 min-h-11 px-4 text-sm">
                  {exerciseModel ? "Model from the steps" : "Finished model"}
                </button>
              )}
              {spots.length === 0 && !exerciseModel && (
                <p className="pointer-events-none absolute inset-x-0 bottom-0 flex flex-wrap items-center justify-center gap-x-1.5 px-4 text-sm text-muted">
                  No parts to tap in this step.
                  <button type="button" onClick={() => showStep(null)} className="pointer-events-auto min-h-11 text-fg underline underline-offset-4">
                    See the finished model
                  </button>
                </p>
              )}
            </div>
          </div>

          <div ref={cardRef} aria-live="polite" className="-mx-5 scroll-mt-[calc(44svh+2px)] scroll-mb-16 md:order-3 md:mx-0 md:scroll-m-0">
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

          <div className="mt-4 md:order-2">
            <p className="text-sm text-muted">
              {exerciseModel
                ? "Drag the model to turn it. The parts below are on the model from the steps."
                : "Tap a part to see how to make it. Drag the model to turn it."}
            </p>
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

          <YourTurn lesson={lesson} showing={exerciseModel !== undefined} onToggleModel={toggleExerciseModel} />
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
      className="fade-up rounded-b-3xl border-b border-accent/50 bg-[#1a202d] px-5 pt-3 pb-5 md:mt-3 md:rounded-3xl md:border"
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
