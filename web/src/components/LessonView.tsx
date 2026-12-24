"use client";

import Link from "next/link";
import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { buildUrl, exerciseFrame, frameBefore, frameForStep } from "@/lib/frames";
import { hotspotsForModel } from "@/lib/hotspots";
import { exerciseName, lessonNumber, type Hotspot, type Lesson } from "@/lib/lessons";
import { loadStep, saveStep } from "@/lib/lessonStep";
import { raised, type Snap } from "@/lib/sheet";
import { openPart, type OpenPart } from "@/lib/timeline";
import { Hints, ReviewCards, Section, YourTurn } from "./LessonParts";
import Outliner, { partRowId } from "./lesson/Outliner";
import Sheet from "./lesson/Sheet";
import SidePanel, { scrollInPanel, showsInPanel, tabButtonId, type Tab } from "./lesson/SidePanel";
import StepList, { stepButtonId } from "./lesson/StepList";
import StepTimeline from "./lesson/StepTimeline";
import { useArrangement } from "./lesson/useArrangement";
import PartCard from "./PartCard";
import StepNav from "./StepNav";
import { Icon } from "./ui";
import { usePlayer } from "./viewport/usePlayer";
import Viewport, { dotId } from "./viewport/Viewport";

const NO_SPOTS: Hotspot[] = [];
const NEEDS_ID = "before-step-1";

const stepCard = (stepId: string) => document.getElementById(stepButtonId(stepId))!.closest("li")!;

/**
 * A lesson: the model, and the text about it in three tabs. It holds what both arrangements share, so a resize across
 * 1024 px keeps the step, the open part, the tab and an animation that plays. The viewer stays the same one.
 */
export default function LessonView({ lesson }: { lesson: Lesson }) {
  const arrangement = useArrangement();
  const wide = arrangement === "wide";
  const [tab, setTab] = useState<Tab>("steps");
  /** the height of the phone's sheet */
  const [snap, setSnap] = useState<Snap>("half");
  /** the step the learner is on, which is remembered; null before the first one */
  const [stepId, setStepId] = useState<string | null>(null);
  /** whether the viewer shows what to build in Your turn, instead of a step or the finished model */
  const [showExercise, setShowExercise] = useState(false);
  /**
   * The part whose card is open, and the step whose model it is shown on (null is the finished model).
   * That can be another model than the learner's step has. It is only a look: closing the card ends it.
   * `play` is whether it was opened to see how it is made, and `calm` whether the learner asked for less motion:
   * then the animation waits for Play and does not repeat.
   */
  const [open, setOpen] = useState<(OpenPart & { play: boolean; calm: boolean }) | null>(null);
  /** whether the viewer has a picture; an animation waits for it */
  const [ready, setReady] = useState(false);
  /** Whether the open part's card points at the part inside the picture. Else it is in the Parts tab. */
  const pointing = wide && ready;
  const cardRef = useRef<HTMLDivElement>(null);

  const selectedId = open?.id ?? null;
  const shownId = open ? open.on : stepId;
  /** what Your turn asks for, while the viewer shows it */
  const exercise = useMemo(() => (showExercise && !open ? exerciseFrame(lesson) : null), [lesson, showExercise, open]);
  const frame = useMemo(() => exercise ?? frameForStep(lesson, shownId), [lesson, exercise, shownId]);
  const spots = useMemo(() => (exercise ? NO_SPOTS : hotspotsForModel(lesson, frame.model)), [lesson, exercise, frame]);
  const numbers = useMemo(() => Object.fromEntries(lesson.hotspots.map((h, i) => [h.id, i + 1])), [lesson]);
  const stepIndex = lesson.steps.findIndex((s) => s.id === stepId);
  const shownIndex = lesson.steps.findIndex((s) => s.id === shownId);
  const shown = lesson.steps[shownIndex];
  const before = useMemo(() => (open || exercise || !stepId ? null : frameBefore(lesson, stepId)), [lesson, open, exercise, stepId]);
  const compareNote = before
    ? undefined
    : open
      ? "Close the part to compare steps"
      : exercise || !stepId
        ? "Choose a step to compare it with the one before"
        : stepIndex === 0
          ? "There is no step before step 1"
          : frame.view !== frameForStep(lesson, lesson.steps[stepIndex - 1].id).view
            ? "Only the view changes in this step"
            : "This step looks the same as the one before";
  const selected = lesson.hotspots.find((h) => h.id === selectedId);

  const timeline = open?.timeline ?? null;
  const player = usePlayer(timeline, {
    autoplay: ready && open !== null && open.play && !open.calm,
    repeats: open !== null && !open.calm,
    // The viewer goes back to the learner's own step.
    onDone: () => setOpen((now) => now && { ...now, on: stepId }),
  });
  const done = player.status === "done";
  /** a part that was chosen in the list is shown in orange until its animation is started */
  const resting = open !== null && !open.play && player.status === "idle";
  /** Whether the card in the picture only has the action on screen, so the model can be seen while the part is made. */
  const small = pointing && timeline !== null && (player.partWay || (open!.play && !open!.calm && player.status === "idle"));
  /** the animation on screen */
  const playing = done || resting ? null : timeline;
  /** the shape it shows, to know which parts can be tapped */
  const playingModel = playing?.actions[player.index].from.model;
  const playingSpots = useMemo(() => (playingModel ? hotspotsForModel(lesson, playingModel) : NO_SPOTS), [lesson, playingModel]);
  /** the part the Play tool opens */
  const stepPart = lesson.hotspots.find((h) => h.make && h.step === stepId);
  const hint = !timeline
    ? undefined
    : done
      ? "Your turn: do it in Blender"
      : player.status === "idle"
        ? "Press Play to see how it is made"
        : timeline.actions[player.index].text;
  /** what the viewer shows, when that is not the learner's step */
  const status = playing
    ? "How it is made"
    : exercise
      ? `Build this ${exerciseName(lesson)}`
      : !shown
        ? "Finished model"
        : shownId !== stepId
          ? `Model of step ${shownIndex + 1}`
          : undefined;

  // The card moves from the picture to the Parts tab, for example when a tablet is turned: that tab must show it.
  const [wasPointing, setWasPointing] = useState(pointing);
  if (pointing !== wasPointing) {
    setWasPointing(pointing);
    if (!pointing && open) {
      setTab("parts");
      setSnap(raised);
    }
  }
  const showMovedCard = useEffectEvent(() => {
    if (open && !pointing && !showsInPanel(cardRef.current!)) scrollInPanel(cardRef.current!, true);
  });
  useEffect(() => showMovedCard(), [pointing]);

  // Come back to the step from last time.
  useEffect(() => {
    const saved = loadStep(lesson.id, lesson.steps.map((s) => s.id));
    if (!saved) return;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the server can't know what this browser saved
    setStepId(saved);
    scrollInPanel(stepCard(saved), true);
  }, [lesson]);

  /** Moves the learner to a step. Null leaves the steps for the finished model. */
  const setStep = (id: string | null) => {
    setStepId(id);
    setShowExercise(false);
    saveStep(lesson.id, id);
  };

  /** A tab has nothing to show on a sheet that peeks. */
  const openTab = (next: Tab) => {
    setTab(next);
    setSnap(raised);
  };

  /** Opens a part's card, to look at or to `play` how it is made. The part that is open starts again. */
  const openCard = (h: Hotspot, play: boolean) => {
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const jump = tab !== "parts";
    flushSync(() => {
      setOpen({ ...openPart(lesson, h, stepId, open), play, calm });
      if (!pointing) openTab("parts");
    });
    if (pointing) return;
    const card = cardRef.current!;
    if (showsInPanel(card)) return;
    // The side panel has room for the row above its card. A sheet is too low for that, but the row stays if it has the focus.
    const row = document.getElementById(partRowId(h.id))!;
    scrollInPanel(wide || row.matches(":focus-visible, :has(:focus-visible)") ? row : card, jump);
  };

  /** Closes the card. The button that had the focus may go with it, and then the part's dot or row gets it. */
  const closeCard = () => {
    const hadFocus = document.activeElement !== document.body;
    flushSync(() => setOpen(null));
    const lost = () => hadFocus && document.activeElement === document.body;
    if (lost() && selectedId && pointing) document.getElementById(dotId(selectedId))?.focus({ preventScroll: true });
    if (lost() && selectedId) document.getElementById(partRowId(selectedId))?.focus();
    // The row can't have it in another tab or on a sheet that peeks.
    if (lost()) document.getElementById(tabButtonId(tab))?.focus();
  };

  const select = (id: string | null) => {
    const part = lesson.hotspots.find((h) => h.id === id);
    if (part) openCard(part, true);
    else closeCard();
  };

  const showFinished = () => {
    setStep(null);
    setOpen(null);
  };

  const toggleExerciseModel = () => {
    setStep(null);
    setOpen(null);
    setShowExercise(!exercise);
  };

  const onKeyDown = useEffectEvent((e: KeyboardEvent) => {
    if (e.key === "Escape" && selectedId) closeCard();
  });
  useEffect(() => {
    const listener = (e: KeyboardEvent) => onKeyDown(e);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, []);

  /** Shows a step, with its text at the top of the panel. */
  const goToStep = (id: string) => {
    const jump = tab !== "steps";
    flushSync(() => {
      setStep(id);
      setOpen(null);
      setTab("steps");
    });
    // What step 1 needs on the PC is said right above it, and the side panel has room for both.
    const needs = wide && id === lesson.steps[0].id ? document.getElementById(NEEDS_ID) : null;
    scrollInPanel(needs ?? stepCard(id), jump);
  };

  /** The card or menu that asked for it is gone after this, so the step gets the focus. */
  const goToStepFromPart = (id: string) => {
    setSnap(raised);
    goToStep(id);
    document.getElementById(stepButtonId(id))!.focus({ preventScroll: true });
  };

  /** Brings the text of the current step into view. */
  const readStep = () => {
    if (!stepId) return;
    flushSync(() => openTab("steps"));
    scrollInPanel(stepCard(stepId));
  };

  const moveToStep = (index: number) => goToStep(lesson.steps[index].id);

  const card = selected && (
    <PartCard
      key={selected.id}
      hotspot={selected}
      number={numbers[selected.id]}
      player={player}
      stepNumber={lesson.steps.findIndex((s) => s.id === selected.step) + 1}
      size={!pointing ? "panel" : small ? "small" : "floating"}
      onGoToStep={goToStepFromPart}
      onClose={closeCard}
    />
  );

  return (
    // Clear of a notch at either side, and of the home indicator where there is no tab bar.
    <main className="my-0.5 flex min-h-0 flex-1 flex-col gap-0.5 pr-[env(safe-area-inset-right)] pl-[env(safe-area-inset-left)] max-md:mb-0 md:pb-[env(safe-area-inset-bottom)] beside:flex-row lg:flex-row">
      <Viewport
        buildUrl={buildUrl(lesson)}
        frame={frame}
        outline={shown?.mode === "object"}
        ghost={shown ? lesson.goal.model : null}
        highlight={!timeline || resting ? selected?.faces : undefined}
        partFaces={selected?.faces}
        hotspots={spots}
        selectedId={selectedId}
        stepId={shown?.id}
        onSelect={select}
        playback={timeline && { timeline, player, resting }}
        playbackHotspots={playingSpots}
        onGoToStep={goToStepFromPart}
        pointing={pointing && selected ? { part: selected, card, small } : null}
        compare={{ step: stepIndex + 1, before, note: compareNote }}
        onPlay={stepPart && (() => openCard(stepPart, true))}
        onReady={setReady}
        hint={hint}
        numbers={numbers}
        label={
          playing
            ? `3D model: how to make this part, ${selected!.label}`
            : exercise
              ? `3D model of the ${exerciseName(lesson)} to build in Your turn`
              : shown
                ? `3D model at step ${shownIndex + 1}`
                : `3D model: ${lesson.goal.caption}`
        }
        // Not `flex-1`: with its basis of 0% Chrome answers the container queries of `.tools-room` as if the picture had no height.
        className="min-h-0 min-w-0 flex-[1_1_0px] overflow-hidden rounded-md"
        onShowFinished={shown && showFinished}
        below={
          wide ? (
            <StepTimeline
              steps={lesson.steps}
              index={stepIndex}
              finished={stepId === null && !exercise}
              status={status}
              onMove={moveToStep}
              onShowFinished={showFinished}
            />
          ) : (
            // its room, until it is known whether there is one
            arrangement === null && <div className="h-20 shrink-0 bg-panel max-lg:hidden" />
          )
        }
      >
        {/* 44 px to tap, but drawn lower than that, so it stays clear of the model on a small phone */}
        {/* Only where it changes the model: the last steps already show the finished one. The timeline has a flag for it. */}
        {!wide && !playing && (exercise || (shown && frame.model !== lesson.goal.model)) && (
          <button
            type="button"
            onClick={showFinished}
            className="absolute top-1 right-1 inline-flex h-8 items-center gap-1.5 rounded-sm bg-head px-2.5 text-xs text-fg after:absolute after:inset-x-0 after:-top-1 after:-bottom-2 hover:bg-field"
          >
            <Icon.Eye width={16} height={16} aria-hidden />
            {exercise ? "See the steps' finished model" : "See finished model"}
          </button>
        )}
      </Viewport>

      <Sheet arrangement={arrangement} snap={snap} onSnap={setSnap}>
        {arrangement !== null && !wide && <StepNav index={stepIndex} count={lesson.steps.length} status={status} onMove={moveToStep} onRead={readStep} />}
        <SidePanel tab={tab} onTab={openTab} folded={arrangement === "sheet" && snap === "peek"}>
          {{
            steps: (
              <>
                <header className="mb-6">
                  <p className="text-sm text-muted">Lesson {lessonNumber(lesson)}</p>
                  <h1 className="font-display text-2xl leading-tight font-semibold">{lesson.title}</h1>
                </header>
                <Section title="Goal">
                  <p className="mt-2 leading-relaxed">{lesson.goal.caption}</p>
                </Section>
                <Section title="Why it matters">
                  <p className="mt-2 leading-relaxed">{lesson.why}</p>
                </Section>
                <Section title="Follow along">
                  <p className="mt-2 leading-relaxed text-muted">Press Next, or tap a step, to see it in 3D.</p>
                  <p id={NEEDS_ID} className="mt-3 text-sm leading-relaxed">
                    Before step 1, you need Blender 5.2 or newer on your PC, with the Blearn extension installed.{" "}
                    <Link href="/extension" className="relative z-10 py-3.5 text-accent-text underline underline-offset-4">
                      Install the extension
                    </Link>
                  </p>
                  <StepList steps={lesson.steps} stepId={stepId} showing={shownId === stepId} onChoose={goToStep} />
                  <a
                    href={lesson.manual}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-3 inline-flex min-h-11 items-center text-accent-text underline underline-offset-4"
                  >
                    Read more in the Blender Manual (new tab)
                  </a>
                </Section>
                <Section title="Common mistakes">
                  <ul className="mt-3 grid gap-4">
                    {lesson.mistakes.map((m) => (
                      <li key={m.problem} className="border-l-2 border-bad/70 pl-3 leading-relaxed">
                        <p className="font-semibold">{m.problem}</p>
                        <p className="mt-1 text-muted">{m.fix}</p>
                      </li>
                    ))}
                  </ul>
                </Section>
              </>
            ),
            parts: (
              <>
                <Outliner
                  object={lesson.goal.model.charAt(0).toUpperCase() + lesson.goal.model.slice(1)}
                  parts={lesson.hotspots}
                  numbers={numbers}
                  selectedId={selectedId}
                  onChoose={(h) => h.id !== selectedId && openCard(h, false)}
                  onPlay={(h) => openCard(h, true)}
                />
                <div ref={cardRef} aria-live="polite" className="mt-3">
                  {!pointing && card}
                </div>
              </>
            ),
            check: (
              <>
                <YourTurn lesson={lesson} showing={exercise !== null} onToggleModel={toggleExerciseModel} />
                <Hints hints={lesson.hints} />
                <ReviewCards cards={lesson.cards} />
              </>
            ),
          }}
        </SidePanel>
      </Sheet>
    </main>
  );
}
