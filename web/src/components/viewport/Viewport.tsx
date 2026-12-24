"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { parseBuild, type Build } from "@/lib/build";
import { canShow } from "@/lib/canShow";
import type { Frame, Mode } from "@/lib/frames";
import { nearestHotspot } from "@/lib/hotspots";
import type { Hotspot } from "@/lib/lessons";
import { spread } from "@/lib/spread";
import { sampleTimeline, type Timeline } from "@/lib/timeline";
import { Icon } from "../ui";
import ModeLabel from "./ModeLabel";
import type { Look } from "./model";
import { createStage, type Stage } from "./stage";
import type { Player } from "./usePlayer";

interface ViewportProps {
  buildUrl: string;
  /** what to show; must be memoised or constant, because the picture is drawn again when it changes */
  frame: Frame;
  /** the orange line round a selected object */
  outline: boolean;
  /** the shape of what comes next, drawn in dashes where it differs from the frame; null when there is none */
  ghost: string | null;
  /** groups of faces to show in orange, in place of the frame's selection; must be constant like `frame` */
  highlight?: string[];
  /** must be memoised or constant: the dots are placed again when it changes */
  hotspots: Hotspot[];
  selectedId: string | null;
  /** The screen of the lesson. A new one brings the camera to its view, and when it is a step its hotspots stand out. */
  place: string;
  /** whether the picture says which mode Blender is in */
  showMode: boolean;
  /** turns the model slowly, until the learner turns it */
  spin: boolean;
  /** for less motion: an animation shows how each action starts, then how it ends, and nothing between */
  calm: boolean;
  /** a number was pressed, or the model near a part */
  onSelect(id: string): void;
  /** A tap on the picture, in place of `onSelect` for the model. Leave it out to let the model select. */
  onTap?(): void;
  /**
   * The animation on screen: how the open part is made, or what the step changes. Until it is done it is shown in
   * place of `frame`, and the dots are hidden.
   */
  playback?: { timeline: Timeline; player: Player; of: "part" | "step" } | null;
  /** says whether there is a picture; must be constant */
  onReady?(ready: boolean): void;
  /** describes the picture for screen readers */
  label: string;
  /** the number on each dot, by hotspot id; without it dots count from 1 */
  numbers?: Record<string, number>;
  /** sets the size */
  className?: string;
}

/** How wide the round tap area of a number is, in pixels. They are moved apart until none lie over each other. */
const DOT_SIZE = 44;
/** How far from a pick point a click on the model still counts, in metres. */
const PICK_DISTANCE = 0.5;
/**
 * How often the viewer starts again after the browser takes its WebGL context away. Only losses that come close
 * together count: a graphics card that Blender uses too may lose one now and then.
 */
const MAX_RESTARTS = 3;
const CLOSE_TOGETHER_MS = 30_000;
/** One press of an arrow key, in radians. */
const TURN = Math.PI / 12;
const ZOOM = 1.15;
const NUDGES: Record<string, Parameters<Stage["nudge"]>[0]> = {
  ArrowLeft: { across: -TURN },
  ArrowRight: { across: TURN },
  ArrowUp: { up: TURN },
  ArrowDown: { up: -TURN },
  "+": { zoom: 1 / ZOOM },
  "=": { zoom: 1 / ZOOM },
  "-": { zoom: ZOOM },
};
/** A press on a number that moves further than this turns the model, in pixels. */
const DRAG_SLOP = 6;

type Problem = "download" | "damaged" | "unsupported" | "lost";
const PROBLEM_TEXT: Record<Problem, string> = {
  download: "The 3D model could not be downloaded.",
  damaged: "The 3D model could not be shown.",
  unsupported: "This device can't show the 3D model.",
  lost: "The 3D model stopped, because the graphics card is busy with something else.",
};

/** The button on a part. */
export const dotId = (hotspotId: string) => `dot-${hotspotId}`;

const lookOf = (frame: Frame): Look => ({ ...frame, outline: frame.mode === "object" });

/** A lesson's model drawn the way Blender does, to orbit and click, with a numbered button on each hotspot. */
export default function Viewport({
  buildUrl,
  frame,
  outline,
  ghost,
  highlight,
  hotspots,
  selectedId,
  place,
  showMode,
  spin,
  calm,
  onSelect,
  onTap,
  playback = null,
  onReady,
  label,
  numbers,
  className = "",
}: ViewportProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage | null>(null);
  const dots = useRef(new Map<string, HTMLButtonElement>());
  const latest = useRef({ hotspots, onSelect, onTap, ready: false });
  /** goes up when the browser takes the WebGL context away, to build a new scene */
  const [attempt, setAttempt] = useState(0);
  /** when the context was lost, only the losses close together */
  const losses = useRef<number[]>([]);
  /** it was lost too often, until the learner asks to try again */
  const [gaveUp, setGaveUp] = useState(false);
  const [noWebGL, setNoWebGL] = useState(false);
  /** goes up when the learner asks to load the model again */
  const [retry, setRetry] = useState(0);
  const [loaded, setLoaded] = useState<{ url: string; build?: Build; problem?: Problem } | null>(null);
  const [turned, setTurned] = useState(false);
  /** the step whose change was animated last, to leave the camera alone when that ends */
  const animatedStep = useRef<string | null>(null);

  const current = loaded?.url === buildUrl ? loaded : null;
  const asked = { frame, ghost, timeline: playback?.timeline, highlight };
  const build = current?.build && canShow(current.build, asked) ? current.build : null;
  const problem = noWebGL ? "unsupported" : gaveUp ? "lost" : (current?.problem ?? (current && !build ? "damaged" : undefined));
  const status = problem ? "failed" : build ? "ready" : "loading";

  const player = playback?.player;
  /** the animation on screen; when it is done the frame is back */
  const timeline = playback && player!.status !== "done" ? playback.timeline : null;
  const subscribe = player?.subscribe;
  /** what the subscription to the animation saw last */
  const [seen, setSeen] = useState<{ mode: Mode; repeating: boolean }>({ mode: "object", repeating: false });
  const mode = timeline ? seen.mode : frame.mode;
  /** the main action, while it repeats */
  const repeated = timeline && seen.repeating ? timeline.actions[timeline.main] : null;

  // A part shows where its main action goes while that repeats. A step shows what comes next all the time.
  const ghostShape = timeline && playback!.of === "part" ? (repeated?.to.model ?? null) : ghost;

  const placeDots = () => {
    const now = stage.current;
    const host = hostRef.current;
    if (!now || !host) return;
    const shown = latest.current.hotspots.filter(({ id }) => dots.current.has(id));
    const places = shown.map(({ at }) => now.project(at));
    const apart = spread(places, DOT_SIZE, { width: host.clientWidth, height: host.clientHeight });
    for (const [i, { id }] of shown.entries()) {
      const dot = dots.current.get(id)!;
      const { x, y } = apart[i];
      const { hidden } = places[i];
      dot.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
      dot.toggleAttribute("data-behind", hidden);
    }
  };

  useLayoutEffect(() => {
    latest.current = { hotspots, onSelect, onTap, ready: status === "ready" };
    placeDots();
  });

  useEffect(() => {
    if (gaveUp) return;
    try {
      stage.current = createStage(hostRef.current!, {
        onPick: (point) => {
          const now = latest.current;
          if (!now.ready) return;
          if (now.onTap) return now.onTap();
          const hit = point && nearestHotspot(point, now.hotspots, PICK_DISTANCE);
          if (hit) now.onSelect(hit.id);
        },
        onFrame: placeDots,
        onTurned: setTurned,
        onContextLost: () => {
          const now = performance.now();
          losses.current = [...losses.current.filter((at) => now - at < CLOSE_TOGETHER_MS), now];
          // A device that keeps losing its context would loop for ever.
          if (losses.current.length > MAX_RESTARTS) setGaveUp(true);
          setAttempt((n) => n + 1);
          setTurned(false); // the new scene starts from the view
        },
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
  }, [attempt, gaveUp]);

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

  // Every screen starts from its own view, also when it shows the same shape as the one before.
  const animated = timeline !== null;
  const animatedOf = timeline && playback!.of;
  useEffect(() => {
    if (animatedOf) animatedStep.current = animatedOf === "step" ? place : null;
    // The learner turned the model while the step's change played: that angle stays when it ends.
    else if (animatedStep.current !== place || !stage.current?.isTurned()) stage.current?.look(frame.view);
  }, [animatedOf, frame.view, frame.model, place, attempt]);
  useEffect(() => stage.current?.setSpin(spin), [spin, attempt]);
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
      const sample = sampleTimeline(timeline, seconds);
      const { index } = sample;
      const progress = calm ? Math.round(sample.progress) : sample.progress;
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
  }, [build, timeline, subscribe, calm, attempt]);
  useEffect(() => {
    if (!build || !repeated) return;
    const now = stage.current;
    now?.setArrows(lookOf(repeated.from), lookOf(repeated.to));
    return () => now?.setArrows(null);
  }, [build, repeated, attempt]);

  const ready = status === "ready";
  useEffect(() => onReady?.(ready), [onReady, ready]);

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey || e.altKey || !Object.hasOwn(NUDGES, e.key)) return;
    e.preventDefault();
    stage.current?.nudge(NUDGES[e.key]);
  };

  /** A press on a number that turns into a drag turns the model, as it does beside the number. */
  const pressed = useRef<PointerEvent | null>(null);
  const onDotMove = (e: React.PointerEvent) => {
    const from = pressed.current;
    if (!from || from.pointerId !== e.pointerId || Math.hypot(e.clientX - from.clientX, e.clientY - from.clientY) <= DRAG_SLOP) return;
    pressed.current = null;
    stage.current?.startDrag(from);
  };

  const resetView = () => {
    stage.current?.look(frame.view);
    hostRef.current?.focus({ preventScroll: true }); // the button goes away
  };

  return (
    <div className={`@container-size relative overflow-clip bg-viewport ${className}`}>
      {/* The padding is room for the mode and the reset button, which the model stays out of. */}
      <div
        ref={hostRef}
        role="application"
        aria-roledescription="3D model"
        aria-label={`${label}. The arrow keys turn it, plus and minus zoom.`}
        tabIndex={ready ? 0 : -1}
        onKeyDown={onKeyDown}
        hidden={status === "failed"}
        className="absolute inset-0 cursor-grab pt-2 pb-10 focus-visible:-outline-offset-2 active:cursor-grabbing"
      />
      {ready &&
        hotspots.map((h, i) => {
          const selected = h.id === selectedId;
          const look = selected
            ? "size-[36px] bg-select text-base ring-2 ring-white low:size-[28px] low:text-sm"
            : h.step === place
              ? "size-[32px] bg-white text-sm ring-4 ring-white/40 group-hover:size-[36px] low:size-[22px] low:text-xs low:ring-2 low:group-hover:size-[26px]"
              : "size-[24px] bg-fg text-xs ring-2 ring-black/50 group-hover:size-[28px] low:size-[18px] low:text-[11px] low:ring-1 low:group-hover:size-[22px]";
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
              onClick={() => onSelect(h.id)}
              onPointerDown={(e) => {
                pressed.current = e.isPrimary && e.button === 0 ? e.nativeEvent : null;
              }}
              onPointerMove={onDotMove}
              onPointerUp={() => {
                pressed.current = null;
              }}
              className={`group absolute top-0 left-0 grid size-[44px] place-items-center rounded-full select-none touch-none [-webkit-touch-callout:none] ${animated ? "invisible" : "data-behind:opacity-35"} ${selected ? "z-10" : ""}`}
            >
              <span className={`grid place-items-center rounded-full font-bold text-black tabular-nums transition-[width,height,background-color] duration-200 ${look}`}>
                {numbers?.[h.id] ?? i + 1}
              </span>
            </button>
          );
        })}
      {ready && showMode && (
        <p className="pointer-events-none absolute bottom-2 left-4 text-sm text-fg">
          <ModeLabel mode={mode} />
        </p>
      )}
      {ready && turned && (
        <button type="button" onClick={resetView} aria-label="Reset the view" className="absolute right-1 bottom-0 z-20 grid size-11 place-items-center rounded-sm text-fg hover:bg-field focus-visible:-outline-offset-2">
          <Icon.Rotate aria-hidden />
        </button>
      )}
      {status === "loading" && (
        <p role="status" className="pointer-events-none absolute inset-0 grid place-items-center text-sm text-fg">
          Loading the 3D model
        </p>
      )}
      {problem && (
        <div role="status" className="absolute inset-0 flex flex-col items-center justify-center px-6 text-center text-sm text-fg">
          <p>{PROBLEM_TEXT[problem]}</p>
          {(problem === "download" || problem === "lost") && (
            <button
              type="button"
              onClick={() => {
                losses.current = [];
                setGaveUp(false);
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
    </div>
  );
}
