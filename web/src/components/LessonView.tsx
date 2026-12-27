"use client";

import { useEffect, useEffectEvent, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { animatorBounds } from "@/lib/animator";
import type { Build } from "@/lib/build";
import { isSecondTap, labelOf, placeInHistory, placeOf, screenAt, screensOf, type PlaceInHistory } from "@/lib/flow";
import { buildUrl, exerciseFrame, frameForStep, ghostForStep } from "@/lib/frames";
import { hotspotsForModel } from "@/lib/hotspots";
import { layoutOf } from "@/lib/keyframes";
import { exerciseName, type Hotspot, type Lesson } from "@/lib/lessons";
import { loadStep, saveStep } from "@/lib/lessonStep";
import { hasTapped, saveTapped } from "@/lib/tapped";
import { renderOf, renderUrl } from "@/lib/renders";
import { keyInWords, stepInWords } from "@/lib/spoken";
import { boundsOf } from "@/lib/nodes";
import { buildTimeline, restFrame, stepChange, type Timeline } from "@/lib/timeline";
import AnimatorStrip from "./lesson/AnimatorStrip";
import BottomBar from "./lesson/BottomBar";
import NodeStrip from "./lesson/NodeStrip";
import PartScreen from "./lesson/PartScreen";
import ScreenList from "./lesson/ScreenList";
import ScreenText from "./lesson/ScreenText";
import TopLine from "./lesson/TopLine";
import UvEditor from "./lesson/UvEditor";
import { useCalm } from "./lesson/useCalm";
import { useMoreBelow } from "./lesson/useMoreBelow";
import RenderView from "./viewport/RenderView";
import { isRunning } from "./viewport/ScrubBar";
import { usePlayer } from "./viewport/usePlayer";
import Viewport, { dotId } from "./viewport/Viewport";

const NO_SPOTS: Hotspot[] = [];

/**
 * A lesson, one screen at a time: the model, what to do now, Back and Next. The viewer is the same element on every
 * screen and in every window size, so it never starts again.
 */
export default function LessonView({ lesson, nextId }: { lesson: Lesson; nextId?: string }) {
  const screens = useMemo(() => screensOf(lesson), [lesson]);
  /** the index of the screen on show, which is remembered */
  const [at, setAt] = useState(0);
  /** what the step on show changes, from when the learner arrives or asks to see it again */
  const [change, setChange] = useState<Timeline | null>(null);
  /** the part the learner tapped, and its animation if it has one; it takes the place of the step's text until it is closed */
  const [open, setOpen] = useState<{ part: Hotspot; timeline: Timeline | null } | null>(null);
  /** whether to say that the numbers can be tapped: until one was */
  const [cue, setCue] = useState(false);
  const [listOpen, setListOpen] = useState(false);
  /** whether the learner just went to the screen on show from another one */
  const [moved, setMoved] = useState(false);
  const [hintsShown, setHintsShown] = useState(0);
  /** the lesson's model, when the viewer has a picture of it; an animation waits for that */
  const [build, setBuild] = useState<Build | null>(null);
  const ready = build !== null;
  /** on a screen with a render: whether the learner chose the 3D model in its place */
  const [modelChosen, setModelChosen] = useState(false);
  const calm = useCalm();
  const text = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLElement>(null);
  /** when the learner last went to a screen, as `performance.now()` */
  const wentAt = useRef(-Infinity);
  const { end, more } = useMoreBelow();

  const screen = screens[at];
  const label = labelOf(screen, screens);
  const place = placeOf(screen);
  const stepId = screen.kind === "step" ? screen.stepId : null;
  /** null when the picture is the finished model, or that of the exercise */
  const step = lesson.steps.find((s) => s.id === stepId);
  const exercise = useMemo(() => (screen.kind === "exercise" ? exerciseFrame(lesson) : null), [lesson, screen]);
  const stepFrame = useMemo(() => exercise ?? frameForStep(lesson, stepId), [lesson, exercise, stepId]);
  /** With an open part that was played, the picture its animation ends with: it stays until the part is closed. */
  const frame = restFrame(open?.timeline ?? null, stepFrame);
  // Only a step has numbers. The other screens have nothing to do on the model. The numbers are those of the picture on show.
  const spots = useMemo(() => (stepId ? hotspotsForModel(lesson, frame.model) : NO_SPOTS), [lesson, stepId, frame]);
  const numbers = useMemo(() => Object.fromEntries(lesson.hotspots.map((h, i) => [h.id, i + 1])), [lesson]);
  const nodeBounds = useMemo(() => boundsOf(lesson), [lesson]);
  const animatorSize = useMemo(() => animatorBounds(lesson), [lesson]);
  const layout = useMemo(() => layoutOf(lesson), [lesson]);
  const part = open?.part;
  /** An open part that is not played lights up on the map too. */
  const uvLook = useMemo(() => ({ ...frame, highlight: part && !open.timeline ? part.faces : undefined }), [frame, open, part]);
  // A part is on the model, so its animation is too.
  const render = part ? undefined : renderOf(lesson, screen);
  const renderShown = render !== undefined && !modelChosen;

  const timeline = open ? open.timeline : change;
  const player = usePlayer(timeline, {
    ready,
    repeats: open !== null && !calm,
    // A step has one action, and its picture shows that before and after.
    inSteps: open !== null && calm,
  });
  /** whether an animation of the open part is on the picture; then a tap on that plays and pauses */
  const playing = open !== null && timeline !== null && player.status !== "done";
  const action = timeline?.actions[player.index];
  /** whether the numbers are on the model: there is a picture, and nothing plays on it */
  const numbersShown = ready && (timeline === null || player.status === "done");

  const show = (index: number) => {
    const next = screens[index];
    setAt(index);
    setOpen(null);
    setModelChosen(false);
    // The camera starts from the view of the picture on show. Behind a render nothing plays.
    setChange(next.kind === "step" && !renderOf(lesson, next) ? stepChange(lesson, next.stepId, frame) : null);
  };

  /** The place that this entry of the browser's history stands for, if this lesson has it. */
  const placeHere = () => screens.map(placeOf).find((one) => one === placeInHistory(lesson.id, history.state, location.hash)) ?? null;
  /** The entry as it is, with a place in it. Next keeps its own things there. */
  const entryAt = (index: number) => ({ ...history.state, blearn: { lesson: lesson.id, place: placeOf(screens[index]) } }) satisfies PlaceInHistory;

  // Come back to the screen of this entry of the history, or else to the one from last time.
  const comeBack = useEffectEvent(() => {
    setCue(!hasTapped());
    setMoved(false);
    const index = screenAt(screens, placeHere() ?? loadStep(lesson.id, screens.map(placeOf)));
    history.replaceState(entryAt(index), "");
    show(index);
  });
  // eslint-disable-next-line react-hooks/set-state-in-effect -- the server can't know what this browser saved
  useEffect(() => comeBack(), [lesson]);

  const showAndRemember = (index: number) => {
    const focused = document.activeElement!;
    const fromBar = bar.current!.contains(focused);
    // Safari gives a tapped button no focus, so then there is none to lose. The list gives its focus back by itself.
    const hadFocus = focused !== document.body && !focused.closest("dialog");
    flushSync(() => {
      setMoved(true);
      show(index);
    });
    wentAt.current = performance.now();
    saveStep(lesson.id, placeOf(screens[index]));
    text.current!.scrollTop = 0;
    window.scrollTo(0, 0); // only a very small window scrolls
    // Back, or Next at the last screen, may be gone. What took its place gets the focus.
    if (hadFocus && document.activeElement === document.body) (fromBar ? bar.current!.querySelector<HTMLElement>("[data-forward]") : text.current)!.focus();
  };

  /** Goes to a screen. Each one is an entry in the browser's history, so its Back button goes one screen back. */
  const goTo = (index: number) => {
    if (index !== at) history.pushState(entryAt(index), "", location.pathname);
    showAndRemember(index);
  };

  /** Back or Forward of the browser. On the way out of the lesson the entry is of another page. */
  const onHistory = useEffectEvent(() => {
    const place = placeHere();
    if (place === null || place === placeOf(screen)) return;
    setListOpen(false);
    showAndRemember(screenAt(screens, place));
  });
  useEffect(() => {
    const listener = () => onHistory();
    window.addEventListener("popstate", listener);
    return () => window.removeEventListener("popstate", listener);
  }, []);

  /**
   * Opens a part, which plays at once. The part that is open starts again. The numbers are hidden while it plays, so
   * when one of them had the focus, the part's text gets it. A part that is not made keeps its number on the model.
   */
  const openPart = (id: string) => {
    const hotspot = lesson.hotspots.find((h) => h.id === id)!;
    const fromNumber = lesson.hotspots.some((h) => document.activeElement?.id === dotId(h.id));
    const made = buildTimeline(lesson, hotspot);
    flushSync(() => {
      setOpen({ part: hotspot, timeline: made });
      setChange(null);
      setCue(false);
    });
    saveTapped();
    text.current!.scrollTop = 0;
    if (fromNumber && made) text.current!.focus({ preventScroll: true });
  };

  /** Goes back to the step. The button that had the focus goes, and then the part's number gets it, as it does from the part's text. */
  const closePart = () => {
    const hadFocus = document.activeElement !== document.body;
    flushSync(() => {
      setOpen(null);
      setMoved(false); // the text of the step was said before the part was opened
    });
    text.current!.scrollTop = 0;
    if (!hadFocus || (document.activeElement !== document.body && document.activeElement !== text.current)) return;
    ((part && document.getElementById(dotId(part.id))) ?? text.current!).focus({ preventScroll: true });
  };

  /** The button goes with the last hint, and then the text gets the focus. */
  const showHint = () => {
    const hadFocus = document.activeElement !== document.body;
    flushSync(() => setHintsShown(hintsShown + 1));
    if (hadFocus && document.activeElement === document.body) text.current!.focus({ preventScroll: true });
  };

  /** The list covers the model, so nothing plays behind it. */
  const openList = () => {
    if (open) player.pause();
    else setChange(null);
    setListOpen(true);
  };

  const onKeyDown = useEffectEvent((e: KeyboardEvent) => {
    // With the list open, Esc is for that.
    if (e.key === "Escape" && open && !listOpen) closePart();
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
      <div className="flex min-h-0 flex-1 flex-col beside:flex-row md:flex-row">
        {/* Beside the text, also in half of a screen with Blender in the other half. In a smaller window this box is not there,
            so the picture stays as high when the line under it goes. It gets lower only when the text would have no room. */}
        <div className="contents beside:flex beside:min-w-0 beside:flex-1 beside:flex-col md:flex md:min-w-0 md:flex-1 md:flex-col">
          {/* The same share on every screen, so the model keeps its size and place. */}
          <div className={`flex min-h-0 min-w-0 shrink ${layout ? "basis-[62%]" : "basis-[42%]"} beside:flex-1 md:flex-1 low:h-44 low:flex-none`}>
            {/* As the UV Editing workspace has them: the UV Editor at the left, the 3D viewport at the right. */}
            {stepFrame.uv && (build ? <UvEditor build={build} lesson={lesson} look={uvLook} timeline={timeline} player={player} calm={calm} hidden={frame.uv === undefined} /> : <div className="flex-1 border-r-2 border-gap" />)}
            <Viewport
              buildUrl={buildUrl(lesson)}
              frame={frame}
              outline={step !== undefined && frame.mode === "object"}
              ghost={ghostForStep(lesson, stepId)}
              highlight={timeline ? undefined : part?.faces}
              hotspots={renderShown ? NO_SPOTS : spots}
              selectedId={part?.id ?? null}
              place={place}
              showMode={stepId !== null && !renderShown}
              spin={screen.kind === "start" && !calm && !renderShown}
              covered={renderShown}
              calm={calm}
              onSelect={openPart}
              onTap={playing ? (isRunning(player) ? player.pause : player.play) : undefined}
              playback={timeline && { timeline, player, of: open ? "part" : "step" }}
              // While a part is made, the Timeline of the step has nothing to say about it.
              strip={layout && { picture: step?.timeline, layout, graph: stepFrame.graph === true, hidden: open?.timeline != null }}
              noBar={step?.animator !== undefined}
              onReady={setBuild}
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
              className="min-w-0 flex-1"
            >
              {render && <RenderView src={renderShown ? renderUrl(lesson, render) : null} label={render.label} onChange={(shown) => setModelChosen(!shown)} />}
            </Viewport>
          </div>
          {step?.nodes && <NodeStrip picture={step.nodes} bounds={nodeBounds!} hidden={part !== undefined} />}
          {step?.animator && <AnimatorStrip picture={step.animator} bounds={animatorSize!} />}
          {/* The line has its room from the start, so the text under it stays where it is. Its words wait for the numbers, and an empty scene has none. */}
          {cue && stepId && !renderShown && (
            <p className="shrink-0 bg-head px-4 py-2 text-sm">
              <span className={numbersShown && spots.length > 0 ? "" : "invisible"}>Click a number to see how that part is made.</span>
            </p>
          )}
        </div>
        <div className="flex min-h-56 min-w-0 flex-1 flex-col bg-panel beside:min-h-0 beside:flex-[0_0_50%] md:min-h-0 md:flex-[0_0_20rem] lg:flex-[0_0_26rem]">
          <div ref={text} role="region" aria-label={part ? "How to make this part" : label} tabIndex={0} className="min-h-0 flex-1 overflow-y-auto overscroll-contain focus-visible:-outline-offset-2">
            <div className="mx-auto w-full max-w-2xl px-4 pt-3 lg:px-6 lg:pt-6">
              {part ? (
                <PartScreen
                  key={part.id}
                  hotspot={part}
                  number={numbers[part.id]}
                  timeline={timeline}
                  player={player}
                  calm={calm}
                  stepNumber={part.step === stepId ? 0 : stepNumber(part.step)}
                  onGoToStep={(id) => goTo(screenAt(screens, id))}
                  onClose={closePart}
                />
              ) : (
                <ScreenText
                  lesson={lesson}
                  screen={screen}
                  hintsShown={hintsShown}
                  onShowHint={showHint}
                  onWatchAgain={
                    ready && stepId && stepChange(lesson, stepId)
                      ? () => {
                          setModelChosen(true);
                          setChange(stepChange(lesson, stepId));
                        }
                      : undefined
                  }
                />
              )}
              <div ref={end} className="h-px" />
              <div className="h-4" />
            </div>
          </div>
          <BottomBar
            ref={bar}
            more={more}
            first={at === 0}
            last={at === screens.length - 1}
            nextId={nextId}
            closesTo={part && (screen.kind === "step" ? `step ${screen.number}` : "the lesson")}
            onClose={closePart}
            // The second tap of a double tap is not for the screen that the first one brought.
            onBack={(e) => {
              if (!isSecondTap(wentAt.current, e.timeStamp)) goTo(at - 1);
            }}
            onNext={(e) => {
              if (!isSecondTap(wentAt.current, e.timeStamp)) goTo(at + 1);
            }}
            // On the last screen the way out takes the place of Next, and the same goes for it.
            onLeave={(e) => {
              if (isSecondTap(wentAt.current, e.timeStamp)) e.preventDefault();
            }}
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
      {/* Said once for each screen and each action. The focus stays on Next, so what the step asks for is said too. It is
          the last thing on the page, so that nobody who reads from top to bottom comes across the text twice in a row. */}
      <p role="status" className="sr-only">
        {!part
          ? moved && step
            ? `${label}. ${stepInWords(step)}`
            : label
          : playing
            ? `${part.label}, ${player.index + 1} of ${timeline.actions.length}: ${[action!.text, action!.keys.map(keyInWords).join(", then ")].filter(Boolean).join(" ")}`
            : `${part.label}. ${part.how}`}
      </p>
    </main>
  );
}
