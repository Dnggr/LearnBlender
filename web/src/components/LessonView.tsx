"use client";

import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { labelOf, placeOf, screenAt, screensOf } from "@/lib/flow";
import { buildUrl, exerciseFrame, frameForStep } from "@/lib/frames";
import { hotspotsForModel } from "@/lib/hotspots";
import { exerciseName, type Hotspot, type Lesson } from "@/lib/lessons";
import { loadStep, saveStep } from "@/lib/lessonStep";
import { openPart, stepChange, type OpenPart, type Timeline } from "@/lib/timeline";
import BottomBar from "./lesson/BottomBar";
import ScreenList from "./lesson/ScreenList";
import ScreenText from "./lesson/ScreenText";
import TopLine from "./lesson/TopLine";
import { useCalm } from "./lesson/useCalm";
import { useMoreBelow } from "./lesson/useMoreBelow";
import PartCard from "./PartCard";
import ScrubBar from "./viewport/ScrubBar";
import { usePlayer } from "./viewport/usePlayer";
import Viewport, { dotId } from "./viewport/Viewport";

const NO_SPOTS: Hotspot[] = [];

/**
 * A lesson, one screen at a time: the model, what to do now, Back and Next. The viewer is the same element on every
 * screen and in every window size, so it never starts again.
 */
export default function LessonView({ lesson }: { lesson: Lesson }) {
  const screens = useMemo(() => screensOf(lesson), [lesson]);
  /** the index of the screen on show, which is remembered */
  const [at, setAt] = useState(0);
  /** what the step on show changes, from when the learner arrives or asks to see it again */
  const [change, setChange] = useState<Timeline | null>(null);
  /** the part the learner tapped; it takes the place of the step's text until it is closed */
  const [open, setOpen] = useState<OpenPart | null>(null);
  const [listOpen, setListOpen] = useState(false);
  const [hintsShown, setHintsShown] = useState(0);
  /** whether the viewer has a picture; an animation waits for it */
  const [ready, setReady] = useState(false);
  const calm = useCalm();
  const text = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLElement>(null);
  const { end, more } = useMoreBelow();

  const screen = screens[at];
  const label = labelOf(screen, screens);
  const place = placeOf(screen);
  const stepId = screen.kind === "step" ? screen.stepId : null;
  /** the step whose model is on show; null is the finished model, or that of the exercise */
  const shownId = open ? open.on : stepId;
  const shown = lesson.steps.find((s) => s.id === shownId);
  const exercise = useMemo(() => (screen.kind === "exercise" ? exerciseFrame(lesson) : null), [lesson, screen]);
  const frame = useMemo(() => exercise ?? frameForStep(lesson, shownId), [lesson, exercise, shownId]);
  // Only a step has numbers. The other screens have nothing to do on the model.
  const spots = useMemo(() => (stepId ? hotspotsForModel(lesson, frame.model) : NO_SPOTS), [lesson, stepId, frame]);
  const numbers = useMemo(() => Object.fromEntries(lesson.hotspots.map((h, i) => [h.id, i + 1])), [lesson]);
  const part = lesson.hotspots.find((h) => h.id === open?.id);

  const timeline = open ? open.timeline : change;
  const player = usePlayer(timeline, {
    autoplay: ready,
    repeats: open !== null && !calm,
    // The viewer goes back to the learner's own step.
    onDone: () => setOpen((now) => now && { ...now, on: stepId }),
  });
  /** the shape an animation shows, to know which parts can be tapped */
  const playingModel = player.status === "done" ? undefined : timeline?.actions[player.index].from.model;
  const playingSpots = useMemo(() => (stepId && playingModel ? hotspotsForModel(lesson, playingModel) : NO_SPOTS), [lesson, stepId, playingModel]);

  const show = (index: number) => {
    const next = screens[index];
    setAt(index);
    setOpen(null);
    setChange(next.kind === "step" ? stepChange(lesson, next.stepId) : null);
  };

  // Come back to the screen from last time.
  const comeBack = useEffectEvent(() => show(screenAt(screens, loadStep(lesson.id, screens.map(placeOf)))));
  // eslint-disable-next-line react-hooks/set-state-in-effect -- the server can't know what this browser saved
  useEffect(() => comeBack(), [lesson]);

  const goTo = (index: number) => {
    const focused = document.activeElement!;
    const fromBar = bar.current!.contains(focused);
    // Safari gives a tapped button no focus, so then there is none to lose. The list gives its focus back by itself.
    const hadFocus = focused !== document.body && !focused.closest("dialog");
    flushSync(() => show(index));
    saveStep(lesson.id, placeOf(screens[index]));
    text.current!.scrollTop = 0;
    // Back, or Next at the last screen, may be gone. What took its place gets the focus.
    if (hadFocus && document.activeElement === document.body) (fromBar ? bar.current!.querySelector<HTMLElement>("[data-forward]") : text.current)!.focus();
  };

  const openCard = (hotspot: Hotspot) => {
    flushSync(() => {
      setOpen(openPart(lesson, hotspot, stepId, open));
      setChange(null);
    });
    text.current!.scrollTop = 0;
  };

  /** Goes back to the step. The button that had the focus may go with the card, and then the part's number gets it. */
  const closeCard = () => {
    const hadFocus = document.activeElement !== document.body;
    flushSync(() => setOpen(null));
    text.current!.scrollTop = 0;
    if (!hadFocus || document.activeElement !== document.body) return;
    ((part && document.getElementById(dotId(part.id))) ?? text.current!).focus({ preventScroll: true });
  };

  const select = (id: string | null) => {
    const hotspot = lesson.hotspots.find((h) => h.id === id);
    if (hotspot) openCard(hotspot);
    else if (open) closeCard();
  };

  /** The list covers the model, so nothing plays behind it. */
  const openList = () => {
    if (open) player.pause();
    else setChange(null);
    setListOpen(true);
  };

  const onKeyDown = useEffectEvent((e: KeyboardEvent) => {
    if (e.key === "Escape" && open) closeCard();
  });
  useEffect(() => {
    const listener = (e: KeyboardEvent) => onKeyDown(e);
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, []);

  const stepNumber = (id: string | undefined) => lesson.steps.findIndex((s) => s.id === id) + 1;

  return (
    <main className="flex min-h-0 flex-1 flex-col pr-[env(safe-area-inset-right)] pl-[env(safe-area-inset-left)]">
      <TopLine label={label} progress={at / (screens.length - 1)} onOpenList={openList} />
      <div className="flex min-h-0 flex-1 flex-col beside:flex-row lg:flex-row">
        <Viewport
          buildUrl={buildUrl(lesson)}
          frame={frame}
          outline={shown?.mode === "object"}
          ghost={shown ? lesson.goal.model : null}
          highlight={timeline ? undefined : part?.faces}
          hotspots={spots}
          selectedId={open?.id ?? null}
          place={place}
          showMode={stepId !== null}
          spin={screen.kind === "start" && !calm}
          calm={calm}
          onSelect={select}
          playback={timeline && { timeline, player, of: open ? "part" : "step" }}
          playbackHotspots={playingSpots}
          onReady={setReady}
          numbers={numbers}
          label={
            part
              ? `3D model: how to make this part, ${part.label}`
              : exercise
                ? `3D model of the ${exerciseName(lesson)} to build`
                : stepId
                  ? `3D model at step ${stepNumber(stepId)}`
                  : `3D model: ${lesson.goal.caption}`
          }
          // The same share on every screen, so the model keeps its size and place.
          className="min-w-0 shrink-0 basis-[42%] md:basis-[54%] beside:flex-[1_1_0px] lg:flex-[1_1_0px]"
        />
        <div className="flex min-h-0 min-w-0 flex-1 flex-col bg-panel beside:flex-[0_0_50%] lg:flex-[0_0_26rem]">
          <p role="status" className="sr-only">
            {label}
          </p>
          {part && timeline && <ScrubBar timeline={timeline} player={player} />}
          <div ref={text} role="region" aria-label={part ? "How to make this part" : label} tabIndex={0} className="min-h-0 flex-1 overflow-y-auto overscroll-contain focus-visible:-outline-offset-2">
            <div className="mx-auto w-full max-w-2xl px-4 pt-3 lg:px-6 lg:pt-6">
              {part ? (
                <PartCard
                  key={part.id}
                  hotspot={part}
                  number={numbers[part.id]}
                  player={player}
                  stepNumber={part.step === stepId ? 0 : stepNumber(part.step)}
                  size="panel"
                  onGoToStep={(id) => goTo(screenAt(screens, id))}
                  onClose={closeCard}
                />
              ) : (
                <ScreenText
                  lesson={lesson}
                  screen={screen}
                  hintsShown={hintsShown}
                  onShowHint={() => setHintsShown(hintsShown + 1)}
                  onWatchAgain={ready && stepId && stepChange(lesson, stepId) ? () => setChange(stepChange(lesson, stepId)) : undefined}
                />
              )}
              <div ref={end} className="h-px" />
              <div className="h-4" />
            </div>
          </div>
          {/* While a part is open, both go back to the step the learner was on. */}
          <BottomBar
            ref={bar}
            more={more}
            first={at === 0}
            last={at === screens.length - 1}
            onBack={() => (open ? closeCard() : goTo(at - 1))}
            onNext={() => (open ? closeCard() : goTo(at + 1))}
          />
        </div>
      </div>
      <ScreenList
        lesson={lesson}
        screens={screens}
        at={at}
        open={listOpen}
        onChoose={(index) => {
          setListOpen(false);
          goTo(index);
        }}
        onClose={() => setListOpen(false)}
      />
    </main>
  );
}
