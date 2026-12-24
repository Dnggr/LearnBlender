"use client";

import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { parseBuild, type Build } from "@/lib/build";
import type { Frame, Mode } from "@/lib/frames";
import { nearestHotspot } from "@/lib/hotspots";
import type { Hotspot } from "@/lib/lessons";
import { canSelect } from "@/lib/selection";
import { sampleTimeline, type Timeline } from "@/lib/timeline";
import HintLine from "./HintLine";
import KeyCaps from "./KeyCaps";
import ScrubBar, { isRunning } from "./ScrubBar";
import { createStage, type Look, type Stage } from "./stage";
import ToolColumn from "./ToolColumn";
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
const PROBLEM_TEXT: Record<Problem, string> = {
  download: "The 3D model could not be downloaded.",
  damaged: "The 3D model could not be shown.",
  unsupported: "This device can't show the 3D model.",
};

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
  const latest = useRef({ picks: hotspots, hotspots, onSelect, ready: false });
  /** goes up when the browser takes the WebGL context away, to build a new scene */
  const [attempt, setAttempt] = useState(0);
  const [noWebGL, setNoWebGL] = useState(false);
  /** goes up when the learner asks to load the model again */
  const [retry, setRetry] = useState(0);
  const [loaded, setLoaded] = useState<{ url: string; build?: Build; problem?: Problem } | null>(null);
  const [wire, setWire] = useState(false);
  const [ghostOn, setGhostOn] = useState(true);

  const current = loaded?.url === buildUrl ? loaded : null;
  const usable = current?.build && hasAll(current.build, [frame.model, ghost ?? frame.model], highlight ?? []) && canSelect(current.build, frame);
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

  const placeDots = () => {
    for (const h of latest.current.hotspots) {
      const dot = dots.current.get(h.id);
      if (!dot || !stage.current) continue;
      const { x, y, hidden } = stage.current.project(h.at);
      dot.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
      dot.toggleAttribute("data-behind", hidden);
    }
  };

  useLayoutEffect(() => {
    latest.current = { picks: (timeline && playbackHotspots) || hotspots, hotspots, onSelect, ready: status === "ready" };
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

  const ready = status === "ready";
  useEffect(() => onReady?.(ready), [onReady, ready]);

  const running = player !== undefined && isRunning(player);
  const togglePlay = player && (running ? player.pause : player.play);

  return (
    <div className={`flex flex-col ${className}`}>
      <div className="relative min-h-0 flex-1 viewport-picture overflow-clip bg-viewport">
        <div
          ref={hostRef}
          role="img"
          aria-label={label}
          hidden={status === "failed"}
          className="absolute inset-0 cursor-grab active:cursor-grabbing tools-room"
        />
        {status === "ready" &&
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
                type="button"
                aria-label={h.label}
                aria-pressed={selected}
                onClick={() => onSelect(selected ? null : h.id)}
                className={`group absolute top-0 left-0 grid size-11 place-items-center rounded-full ${animated ? "pointer-events-none opacity-0 focus-visible:opacity-100" : "data-behind:opacity-35"} ${selected ? "z-10" : ""}`}
              >
                <span className={`grid place-items-center rounded-full font-bold text-black tabular-nums transition-[width,height,background-color] duration-200 ${look}`}>
                  {numbers?.[h.id] ?? i + 1}
                </span>
              </button>
            );
          })}
        {status !== "failed" && (
          <>
            <ToolColumn
              playing={running}
              onPlay={ready ? (togglePlay ?? onPlay) : undefined}
              wire={wire}
              onWire={setWire}
              ghost={ghostShape !== null}
              onGhost={hasGhost ? setGhostOn : undefined}
              onView={(view) => stage.current?.look(view === "home" ? frame.view : view)}
            />
            <div className="tools-room pointer-events-none absolute top-1 left-0">
              <p className="flex h-8 items-center rounded-sm bg-head px-2.5 text-xs text-fg">{mode === "edit" ? "Edit Mode" : "Object Mode"}</p>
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
        {children}
      </div>
      {ready && playback && <ScrubBar timeline={playback.timeline} player={playback.player} />}
      {below}
      {status !== "failed" && <HintLine hint={hint} loading={status === "loading"} hasParts={hotspots.length > 0} onShowFinished={onShowFinished} />}
    </div>
  );
}
