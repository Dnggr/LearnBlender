"use client";

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { parseBuild, type Build } from "@/lib/build";
import type { Box } from "@/lib/cardPlace";
import type { Frame, Mode } from "@/lib/frames";
import { nearestHotspot } from "@/lib/hotspots";
import type { Hotspot } from "@/lib/lessons";
import { canSelect } from "@/lib/selection";
import { sampleTimeline, type Timeline } from "@/lib/timeline";
import { Icon } from "../ui";
import CompareHandle from "./CompareHandle";
import HintLine from "./HintLine";
import KeyCaps from "./KeyCaps";
import PieMenu from "./PieMenu";
import PointingCard, { type CardHandle } from "./PointingCard";
import ScrubBar, { isRunning } from "./ScrubBar";
import type { Look } from "./model";
import { createStage, type Stage } from "./stage";
import ToolColumn from "./ToolColumn";
import { useHold } from "./useHold";
import type { Player } from "./usePlayer";

interface ViewportProps {
  buildUrl: string;
  /** what to show; must be memoised or constant, because the picture is drawn again when it changes */
  frame: Frame;
  /** the orange line round a selected object */
  outline: boolean;
  /** the shape the Ghost tool draws over the frame's; null when there is none */
  ghost: string | null;
  /** groups of faces to show in orange, in place of the frame's selection; must be constant like `frame` */
  highlight?: string[];
  /** must be memoised or constant: the dots are placed again when it changes */
  hotspots: Hotspot[];
  selectedId: string | null;
  /** hotspots of this step stand out */
  stepId?: string;
  onSelect(id: string | null): void;
  /**
   * The animation of the open part. Until it is done it is shown in place of `frame`, and the dots are hidden.
   * While it is `resting` the frame stays too: the part was chosen to look at, and Play or the bar starts it.
   */
  playback?: { timeline: Timeline; player: Player; resting: boolean } | null;
  /** the parts a tap on the model can open while an animation shows another shape than `frame` */
  playbackHotspots?: Hotspot[];
  /** offered in the round menu of a part that has a step */
  onGoToStep(stepId: string): void;
  /** The open part and its card, to show inside the picture with a line to the part. Null shows it elsewhere or nowhere. */
  pointing: { part: Hotspot; card: ReactNode; /** whether the card only has the action being shown */ small: boolean } | null;
  compare: {
    /** the number of the step on screen */
    step: number;
    /** the frame of the step before; must be memoised; null when there is nothing to compare */
    before: Frame | null;
    /** says why there is nothing to compare; left out when there is */
    note?: string;
  };
  /** opens the part the Play tool is for when none with an animation is open; leave it out when there is none */
  onPlay?(): void;
  /** says whether there is a picture; must be constant */
  onReady?(ready: boolean): void;
  /** describes the picture for screen readers */
  label: string;
  /** the number on each dot, by hotspot id; without it dots count from 1 */
  numbers?: Record<string, number>;
  /** sets the size */
  className?: string;
  /** replaces the resting text of the hint line */
  hint?: string;
  /** offered in the hint line when there are no parts to tap */
  onShowFinished?(): void;
  /** drawn over the picture */
  children?: ReactNode;
  /** goes between the picture and the hint line */
  below?: ReactNode;
}

/** How far from a pick point a click on the model still counts, in metres. */
const PICK_DISTANCE = 0.5;
/** How often the viewer starts again after the browser takes its WebGL context away. */
const MAX_RESTARTS = 3;

type Problem = "download" | "damaged" | "unsupported";
const MODE_TEXT: Record<Mode, string> = { object: "Object Mode", edit: "Edit Mode" };
const PROBLEM_TEXT: Record<Problem, string> = {
  download: "The 3D model could not be downloaded.",
  damaged: "The 3D model could not be shown.",
  unsupported: "This device can't show the 3D model.",
};

/** How far the small card stays from what changes, in pixels: room for the lines and points round it. */
const CLEAR = 8;
/** How long the hint line says why there is nothing to compare. */
const NOTE_MS = 5000;

/** The button on a part. */
export const dotId = (hotspotId: string) => `dot-${hotspotId}`;

const lookOf = (frame: Frame): Look => ({ ...frame, outline: frame.mode === "object" });

/** Whether the build has everything the picture names. */
const hasAll = (build: Build, shapes: string[], groups: string[]) =>
  shapes.every((name) => Object.hasOwn(build.shapes, name)) && groups.every((name) => Object.hasOwn(build.groups, name));

/** A lesson's model drawn the way Blender does, to orbit and click, with a numbered button on each hotspot. */
export default function Viewport({
  buildUrl,
  frame,
  outline,
  ghost,
  highlight,
  hotspots,
  selectedId,
  stepId,
  onSelect,
  playback = null,
  playbackHotspots,
  onGoToStep,
  pointing,
  compare,
  onPlay,
  onReady,
  label,
  numbers,
  className = "",
  hint,
  onShowFinished,
  children,
  below,
}: ViewportProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage | null>(null);
  const dots = useRef(new Map<string, HTMLButtonElement>());
  const latest = useRef({ picks: hotspots, hotspots, pointing, action: null as number | null, onSelect, ready: false });
  const onPlace = useRef(() => {});
  /** goes up when the browser takes the WebGL context away, to build a new scene */
  const [attempt, setAttempt] = useState(0);
  const [noWebGL, setNoWebGL] = useState(false);
  /** goes up when the learner asks to load the model again */
  const [retry, setRetry] = useState(0);
  const [loaded, setLoaded] = useState<{ url: string; build?: Build; problem?: Problem } | null>(null);
  const [wire, setWire] = useState(false);
  const [ghostOn, setGhostOn] = useState(true);
  const [compareOn, setCompareOn] = useState(false);
  /** where the line between before and after is, 0 to 1 of the width */
  const [split, setSplit] = useState(0.5);
  /** the reason not to compare that the learner asked for */
  const [note, setNote] = useState<string | null>(null);
  /** the part with the round menu, where it is, and whether the model is seen from below */
  const [menu, setMenu] = useState<{ part: Hotspot; at: { x: number; y: number }; below: boolean } | null>(null);
  const card = useRef<CardHandle>(null);
  const modeRef = useRef<HTMLParagraphElement>(null);

  const current = loaded?.url === buildUrl ? loaded : null;
  const usable =
    current?.build &&
    hasAll(current.build, [frame.model, ghost ?? frame.model, compare.before?.model ?? frame.model], highlight ?? []) &&
    canSelect(current.build, frame) &&
    (!compare.before || canSelect(current.build, compare.before));
  const build = usable ? current.build! : null;
  const problem = noWebGL || attempt > MAX_RESTARTS ? "unsupported" : (current?.problem ?? (current && !build ? "damaged" : undefined));
  const status = problem ? "failed" : build ? "ready" : "loading";

  const player = playback?.player;
  /** the animation on screen; when it is done the frame is back */
  const timeline = playback && !playback.resting && player!.status !== "done" ? playback.timeline : null;
  const subscribe = player?.subscribe;
  /** what the subscription to the animation saw last */
  const [seen, setSeen] = useState<{ mode: Mode; repeating: boolean }>({ mode: "object", repeating: false });
  const mode = timeline ? seen.mode : frame.mode;
  /** the main action, while it repeats */
  const repeated = timeline && seen.repeating ? timeline.actions[timeline.main] : null;

  const goal = timeline ? (repeated?.to.model ?? null) : ghost;
  const hasGhost = goal !== null && goal !== (repeated?.from.model ?? frame.model);
  const ghostShape = hasGhost && ghostOn ? goal : null;
  // After watching, the learner sees what is left to make, also when they had switched the ghost off.
  const done = player?.status === "done";
  const [wasDone, setWasDone] = useState(done);
  if (done !== wasDone) {
    setWasDone(done);
    if (done) setGhostOn(true);
  }

  // A step that can't be compared switches it off, and so does an open part.
  if (compareOn && !compare.before) setCompareOn(false);
  const before = useMemo(() => (compareOn && compare.before ? lookOf(compare.before) : null), [compareOn, compare.before]);

  const placeDots = () => {
    for (const h of latest.current.hotspots) {
      const dot = dots.current.get(h.id);
      if (!dot || !stage.current) continue;
      const { x, y, hidden } = stage.current.project(h.at);
      dot.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
      dot.toggleAttribute("data-behind", hidden);
    }
    const { pointing, action } = latest.current;
    if (!pointing || !stage.current) return;
    const { part, small } = pointing;
    // The line goes to the dot. Without one it goes to what there is of the part, because it may still have to be made.
    const point = dots.current.has(part.id) && action === null ? part.at : stage.current.partAt(part.faces, part.at);
    const at = stage.current.project(point);
    if (!small) return card.current?.point(at);
    const { change, model, at: rest } = stage.current.boxes(point);
    const grow = (box: Box) => ({ left: box.left - CLEAR, top: box.top - CLEAR, right: box.right + CLEAR, bottom: box.bottom + CLEAR });
    const target = { left: rest.x, top: rest.y, right: rest.x, bottom: rest.y };
    card.current?.point(at, { change: [...change, target].map(grow), model, part: rest, action: action ?? 0 });
  };
  const placeAgain = useCallback(() => stage.current && onPlace.current(), []);

  useLayoutEffect(() => {
    latest.current = { picks: (timeline && playbackHotspots) || hotspots, hotspots, pointing, action: timeline && player!.index, onSelect, ready: status === "ready" };
    onPlace.current = placeDots;
    placeDots();
  });

  useEffect(() => {
    if (attempt > MAX_RESTARTS) return; // a device that keeps losing its context would loop for ever
    try {
      stage.current = createStage(hostRef.current!, {
        onPick: (point) => {
          const now = latest.current;
          if (!now.ready) return;
          if (!point) return now.onSelect(null);
          const hit = nearestHotspot(point, now.picks, PICK_DISTANCE);
          if (hit) now.onSelect(hit.id);
        },
        onFrame: placeDots,
        onContextLost: () => setAttempt((n) => n + 1),
      });
    } catch (error) {
      console.error("Could not start the 3D viewer", error);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- only the browser can say whether WebGL works
      setNoWebGL(true);
    }
    return () => {
      stage.current?.dispose();
      stage.current = null;
    };
  }, [attempt]);

  useEffect(() => {
    const request = new AbortController();
    const load = async () => {
      let json: unknown;
      try {
        const response = await fetch(buildUrl, { signal: request.signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        json = await response.json();
      } catch (error) {
        if (request.signal.aborted) return;
        console.error(`Could not download ${buildUrl}`, error);
        return setLoaded({ url: buildUrl, problem: "download" });
      }
      if (request.signal.aborted) return;
      try {
        setLoaded({ url: buildUrl, build: parseBuild(json) });
      } catch (error) {
        console.error(`Could not read ${buildUrl}`, error);
        setLoaded({ url: buildUrl, problem: "damaged" });
      }
    };
    void load();
    return () => request.abort();
  }, [buildUrl, retry]);

  // The effects from here on bring the stage in line with the props, also after a restart (`attempt`).

  // Every step starts from its own view, also when it shows the same shape as the one before.
  const animated = timeline !== null;
  useEffect(() => {
    if (!animated) stage.current?.look(frame.view);
  }, [animated, frame.view, frame.model, stepId, attempt]);
  useEffect(() => stage.current?.setBuild(build), [build, attempt]);
  useEffect(() => {
    if (build && !animated) stage.current?.show({ ...frame, outline, highlight });
  }, [build, animated, frame, outline, highlight, attempt]);
  useEffect(() => {
    if (build) stage.current?.setGhost(ghostShape);
  }, [build, ghostShape, attempt]);
  useEffect(() => {
    const now = stage.current;
    if (!build || !now || !timeline || !subscribe) return;
    const leave = subscribe((seconds, repeating) => {
      const { index, progress } = sampleTimeline(timeline, seconds);
      const { from, to } = timeline.actions[index];
      now.show(lookOf(from), lookOf(to), progress);
      now.turn(from.view, to.view, progress);
      const shown = progress > 0 ? to.mode : from.mode;
      setSeen((last) => (last.mode === shown && last.repeating === repeating ? last : { mode: shown, repeating }));
    });
    return () => {
      leave();
      now.turn(null);
    };
  }, [build, timeline, subscribe, attempt]);
  useEffect(() => {
    if (!build || !repeated) return;
    const now = stage.current;
    now?.setArrows(lookOf(repeated.from), lookOf(repeated.to));
    return () => now?.setArrows(null);
  }, [build, repeated, attempt]);
  useEffect(() => stage.current?.setWire(wire), [wire, attempt]);

  useEffect(() => {
    if (build) stage.current?.setCompare(before, split);
  }, [build, before, split, attempt]);
  useEffect(() => {
    if (note === null) return;
    const timer = window.setTimeout(() => setNote(null), NOTE_MS);
    return () => window.clearTimeout(timer);
  }, [note]);

  const hold = useHold((part: Hotspot) => {
    if (!stage.current) return; // the viewer stopped during the hold
    const { x, y } = stage.current.project(part.at);
    setMenu({ part, at: { x, y }, below: stage.current.isBelow() });
  });
  const closeMenu = () => {
    setMenu(null);
    if (menu) dots.current.get(menu.part.id)?.focus({ preventScroll: true });
  };

  const ready = status === "ready";
  useEffect(() => onReady?.(ready), [onReady, ready]);

  /** Only while it is still true. */
  const noteNow = note === compare.note ? note : null;
  const running = player !== undefined && isRunning(player);
  const togglePlay = player && (running ? player.pause : player.play);

  return (
    <div className={`flex flex-col ${className}`}>
      <div className="relative min-h-0 flex-1 viewport-picture overflow-clip bg-viewport">
        <div
          ref={hostRef}
          role="img"
          aria-label={before ? `${label}, compared with the step before` : label}
          hidden={status === "failed"}
          className="absolute inset-0 cursor-grab active:cursor-grabbing tools-room"
        />
        <PointingCard ref={card} card={ready ? pointing?.card : null} small={pointing?.small ?? false} onResize={placeAgain} corner={modeRef}>
          {/* The two halves show different shapes, and the dots would be true for one of them. */}
          {ready &&
            !before &&
            hotspots.map((h, i) => {
              const selected = h.id === selectedId;
              const look = selected
                ? "size-9 bg-select text-base ring-2 ring-white"
                : stepId !== undefined && h.step === stepId
                  ? "size-8 bg-white text-sm ring-4 ring-white/40 group-hover:size-9"
                  : "size-6 bg-fg text-xs ring-2 ring-black/50 group-hover:size-7";
              return (
                <button
                  key={h.id}
                  ref={(el) => {
                    if (el) dots.current.set(h.id, el);
                    else dots.current.delete(h.id);
                  }}
                  id={dotId(h.id)}
                  type="button"
                  aria-label={h.label}
                  aria-pressed={selected}
                  aria-keyshortcuts="Shift+F10"
                  // Again on the open part: that plays from the start, or closes what can't be played.
                  onClick={(e) => hold.isTap(e) && onSelect(selected && !h.make ? null : h.id)}
                  {...hold.on(h)}
                  className={`group absolute top-0 left-0 grid size-11 place-items-center rounded-full select-none [-webkit-touch-callout:none] ${animated ? "pointer-events-none opacity-0 focus-visible:opacity-100" : "data-behind:opacity-35"} ${selected ? "z-10" : ""}`}
                >
                  <span className={`grid place-items-center rounded-full font-bold text-black tabular-nums transition-[width,height,background-color] duration-200 ${look}`}>
                    {numbers?.[h.id] ?? i + 1}
                  </span>
                </button>
              );
            })}
        </PointingCard>
        {status !== "failed" && (
          <>
            <ToolColumn
              playing={running}
              onPlay={ready ? (togglePlay ?? onPlay) : undefined}
              wire={wire}
              onWire={setWire}
              ghost={ghostShape !== null}
              onGhost={hasGhost ? setGhostOn : undefined}
              compare={before !== null}
              compareNote={compare.note}
              onCompare={() => (compare.before ? setCompareOn(!compareOn) : setNote(compare.note ?? null))}
              onView={(view) => stage.current?.look(view === "home" ? frame.view : view)}
            />
            <div className="tools-room pointer-events-none absolute top-1 left-0">
              <p ref={modeRef} className="flex h-8 items-center rounded-sm bg-head px-2.5 text-xs text-fg">
                {before && before.mode !== mode && `${MODE_TEXT[before.mode]}, then `}
                {MODE_TEXT[mode]}
              </p>
            </div>
            {timeline && player!.status !== "idle" && <KeyCaps timeline={timeline} index={player!.index} />}
          </>
        )}
        {problem && (
          <div role="status" className="absolute inset-0 flex flex-col items-center justify-center px-6 pt-9 text-center text-sm text-fg">
            <p>{PROBLEM_TEXT[problem]}</p>
            {problem === "download" && (
              <button
                type="button"
                onClick={() => {
                  setLoaded(null);
                  setRetry(retry + 1);
                }}
                className="min-h-11 underline underline-offset-4"
              >
                Try again
              </button>
            )}
          </div>
        )}
        {ready && before && <CompareHandle step={compare.step} onMove={setSplit} />}
        {children}
        {ready && menu && (
          <PieMenu
            at={menu.at}
            label={menu.part.label}
            onClose={closeMenu}
            items={[
              { label: "Watch it made", icon: <Icon.Play width={16} height={16} aria-hidden />, onChoose: menu.part.make && (() => onSelect(menu.part.id)) },
              { label: "Go to its step", onChoose: menu.part.step ? () => onGoToStep(menu.part.step!) : undefined },
              { label: menu.below ? "Look from above" : "Look from below", onChoose: () => stage.current?.look(menu.below ? "above" : "below") },
              { label: "Close", onChoose() {} },
            ]}
          />
        )}
      </div>
      {ready && playback && <ScrubBar timeline={playback.timeline} player={playback.player} />}
      {below}
      {status !== "failed" && <HintLine hint={noteNow ?? (before ? "Drag the line to compare with the step before" : hint)} loading={status === "loading"} hasParts={hotspots.length > 0} onShowFinished={onShowFinished} />}
    </div>
  );
}
