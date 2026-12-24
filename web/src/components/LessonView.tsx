"use client";

import Link from "next/link";
import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { hotspotsForModel, modelForStep, stepShowing } from "@/lib/hotspots";
import { exerciseName, lessonNumber, modelUrl, type Hotspot, type Lesson } from "@/lib/lessons";
import { loadStep, saveStep } from "@/lib/lessonStep";
import { Hints, ReviewCards, Section, Shortcut, YourTurn } from "./LessonParts";
import ModelView from "./ModelView";
import PartCard from "./PartCard";
import StepNav from "./StepNav";

const NO_SPOTS: Hotspot[] = [];

const stepButtonId = (stepId: string) => `show-${stepId}`;
const partButtonId = (hotspotId: string) => `part-${hotspotId}`;

/**
 * Scrolls smoothly unless the person asked for less motion, or it is a long way (`jump`).
 * An element that does not fit starts at its top, whatever `block` says.
 */
function bringIntoView(el: HTMLElement, block: ScrollLogicalPosition, jump = false) {
  const calm = jump || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // the scroll margins are the room taken by the viewer above and the navigation below
  const { scrollMarginTop, scrollMarginBottom } = getComputedStyle(el);
  const room = window.innerHeight - parseFloat(scrollMarginTop) - parseFloat(scrollMarginBottom);
  el.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: el.offsetHeight > room ? "start" : block });
}

export default function LessonView({ lesson }: { lesson: Lesson }) {
  /** the step shown in the viewer; null is the finished model */
  const [stepId, setStepId] = useState<string | null>(null);
  /** whether the viewer shows what to build in Your turn, instead of a step or the finished model */
  const [showExercise, setShowExercise] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  /** the viewer with Back and Next; on a phone it stays at the top of the screen */
  const viewerRef = useRef<HTMLDivElement>(null);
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

  // Come back to the step from last time, without moving the page.
  useEffect(() => {
    const saved = loadStep(lesson.id, lesson.steps.map((s) => s.id));
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the server can't know what this browser saved
    if (saved) setStepId(saved);
  }, [lesson]);

  /** Sets what the viewer shows. Null is the finished model. */
  const setStep = (id: string | null) => {
    setStepId(id);
    setShowExercise(false);
    saveStep(lesson.id, id);
  };

  /**
   * Applies a change and closes the card. The page is up to date afterwards, so places in it can be measured.
   * On a phone the card is in the page above the steps. The part of it that was already behind the viewer is
   * taken off the scroll position, so the text being read stays where it is. (The browser would not do this in
   * Safari, and `overflow-anchor` stops the others from doing it as well.)
   */
  const closeCard = (change?: () => void) => {
    const { top, height } = cardRef.current!.getBoundingClientRect();
    const hidden = Math.min(height, viewerRef.current!.getBoundingClientRect().bottom - top);
    flushSync(() => {
      change?.();
      setSelectedId(null);
    });
    if (hidden > 0) window.scrollBy(0, -hidden);
  };

  /** The same, and if the card had taken the learner away from their place, goes back there. */
  const closeCardAndReturn = (change?: () => void) => {
    const cardInView = cardRef.current!.getBoundingClientRect().bottom > viewerRef.current!.getBoundingClientRect().bottom;
    const back = cardInView ? readingAt.current : null;
    closeCard(change);
    if (back !== null) window.scrollTo(0, back);
    readingAt.current = null;
  };

  /** Opens a part's card and brings it into view. On a phone it can be far above the step being read. */
  const openCard = (id: string, change?: () => void) => {
    const card = cardRef.current!;
    const { top, bottom, height } = card.getBoundingClientRect();
    const viewerBottom = viewerRef.current!.getBoundingClientRect().bottom;
    // Reading below the card, or below where it will be. The place is stored as it is without a card.
    if (top < viewerBottom - 1 && bottom <= viewerBottom) readingAt.current = window.scrollY - height;
    flushSync(() => {
      change?.();
      setSelectedId(id);
    });
    bringIntoView(card, "nearest", readingAt.current !== null);
  };

  const select = (id: string | null) => (id ? openCard(id) : closeCardAndReturn());

  const showFinished = () => closeCardAndReturn(() => setStep(null));

  const toggleExerciseModel = () =>
    closeCardAndReturn(() => {
      setStep(null);
      setShowExercise(!showExercise);
    });

  /** From the list: a part that is not on the current model is shown on one that has it. */
  const choosePart = (h: Hotspot) => openCard(h.id, () => setStep(stepShowing(lesson, h, stepId)));

  /** For X and Esc: the button that had the focus may be gone, so the focus goes to the part in the list. */
  const dismissCard = () => {
    if (selectedId) document.getElementById(partButtonId(selectedId))?.focus({ preventScroll: true });
    closeCardAndReturn();
  };

  const onKeyDown = useEffectEvent((e: KeyboardEvent) => {
    if (e.key === "Escape" && selectedId) dismissCard();
  });
  useEffect(() => {
    const listener = (e: KeyboardEvent) => onKeyDown(e);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, []);

  /** Shows a step and brings its text into view, clear of the viewer on a phone. */
  const goToStep = (id: string, { block = "start", focus = true }: { block?: ScrollLogicalPosition; focus?: boolean } = {}) => {
    closeCard(() => setStep(id));
    readingAt.current = null;
    const button = document.getElementById(stepButtonId(id))!;
    if (focus) button.focus({ preventScroll: true });
    bringIntoView(button.closest("li")!, block);
  };

  /** Back and Next keep the focus, so they can be pressed again. At either end the one that was pressed is disabled and can't keep it. */
  const moveToStep = (index: number) => {
    const end = index > stepIndex ? lesson.steps.length - 1 : 0;
    goToStep(lesson.steps[index].id, { focus: index === end });
  };

  return (
    <main className="mx-auto [overflow-anchor:none] w-full max-w-6xl flex-1 px-5 pt-3 pb-28 md:pt-5 md:pb-16">
      <header>
        <p className="text-sm text-muted">Lesson {lessonNumber(lesson)}</p>
        <h1 className="font-[family-name:var(--font-display)] text-[1.7rem] leading-tight font-bold tracking-tight md:text-4xl">{lesson.title}</h1>
      </header>

      <div className="mt-4 md:mt-6 md:grid md:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] md:items-start md:gap-10">
        {/* On a phone only the viewer sticks, and the card scrolls away with the page. On wide screens the whole column sticks. */}
        <div className="contents md:sticky md:top-4 md:-mx-2 md:flex md:max-h-[calc(100svh-2rem)] md:flex-col md:overflow-y-auto md:px-2 md:pb-2">
          <div className="sticky top-0 z-20 -mx-5 md:contents">
            <div ref={viewerRef} className="shrink-0 border-y border-line bg-[#12161f] md:order-1 md:overflow-hidden md:rounded-3xl md:border">
              <div className="relative">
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
                  className="h-[calc(44svh-3.5rem)] data-failed:h-28 md:h-[min(44svh-3.5rem,30rem)]"
                />
                {/* 44 px to tap, but drawn lower than that, so it stays clear of the model on a small phone */}
                {(step || exerciseModel) && (
                  <button type="button" onClick={showFinished} className="absolute top-0 left-0 h-9 rounded-br-2xl border-r border-b border-line bg-white/5 px-4 text-sm font-semibold after:absolute after:inset-x-0 after:top-0 after:h-11 hover:bg-white/10 focus-visible:-outline-offset-2!">
                    {exerciseModel ? "Model from the steps" : "Finished model"}
                  </button>
                )}
                {spots.length === 0 && !exerciseModel && (
                  <p className="pointer-events-none absolute right-13 bottom-0 left-0 flex flex-wrap items-center justify-center gap-x-1.5 px-4 text-sm text-muted">
                    No parts to tap in this step.
                    <button type="button" onClick={showFinished} className="pointer-events-auto min-h-11 text-fg underline underline-offset-4">
                      See the finished model
                    </button>
                  </p>
                )}
              </div>
              <StepNav
                index={stepIndex}
                count={lesson.steps.length}
                otherwise={exerciseModel ? `Build this ${exerciseName(lesson)}` : "Finished model"}
                onMove={moveToStep}
                onRead={() => step && goToStep(step.id)}
              />
            </div>
          </div>

          <div ref={cardRef} aria-live="polite" className="-mx-5 scroll-mt-[calc(44svh+2px)] scroll-mb-16 md:order-2 md:mx-0 md:scroll-m-0">
            {selected && (
              <PartCard
                key={selected.id}
                hotspot={selected}
                number={numbers[selected.id]}
                stepNumber={lesson.steps.findIndex((s) => s.id === selected.step) + 1}
                onGoToStep={goToStep}
                onClose={dismissCard}
              />
            )}
          </div>

          <div className="mt-4 md:order-3">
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
            <p className="mt-3 leading-relaxed">
              Before step 1, you need Blender 5.2 or newer on your PC, with the Blearn extension installed.{" "}
              <Link href="/extension" className="py-3 text-accent underline underline-offset-4">
                Install the extension
              </Link>
            </p>
            <p className="mt-1 text-muted leading-relaxed">Press Next under the model, or tap a step, to see it in 3D.</p>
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
                          onClick={() => goToStep(s.id, { block: "nearest" })}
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
