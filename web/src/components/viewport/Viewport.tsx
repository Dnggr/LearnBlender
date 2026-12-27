"use client";

import { type ReactNode, useEffect, useLayoutEffect, useRef, useState } from "react";
import { parseBuild, shapePositions, type Build } from "@/lib/build";
import { canShow } from "@/lib/canShow";
import { shapesAt } from "@/lib/clip";
import type { Frame, Mode } from "@/lib/frames";
import { nearestHotspot, type Vec3 } from "@/lib/hotspots";
import type { Layout } from "@/lib/keyframes";
import type { Hotspot, TimelinePicture } from "@/lib/lessons";
import { spread } from "@/lib/spread";
import { sampleTimeline, type Timeline } from "@/lib/timeline";
import { Icon } from "../ui";
import { anchorOf, placeOfAnchor } from "./anchor";
import { markLook } from "./markLook";
import ModeLabel from "./ModeLabel";
import type { Look } from "./model";
import { createStage, type Stage } from "./stage";
import TimeStrip from "./TimeStrip";
import { useClip } from "./useClip";
import type { Player } from "./usePlayer";

interface ViewportProps {
  buildUrl: string;
  /** what to show; must be memoised or constant, because the picture is drawn again when it changes */
  frame: Frame;
  /** the orange line around a selected object */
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
   * place of `frame`, and the dots are hidden: not seen, not tapped and not reached with Tab.
   */
  playback?: { timeline: Timeline; player: Player; of: "part" | "step" } | null;
  /** The editor under the model: what it shows in this step, and what its pictures have in common in the lesson. Without it a clip has only the player. */
  strip?: { picture?: TimelinePicture; layout: Layout; graph: boolean; hidden: boolean } | null;
  /** another editor stands under the model, so a clip has no bar there, only a button on the picture */
  noBar?: boolean;
  /** something else lies over the model, so it has no use for a button that turns it back */
  covered?: boolean;
  /** gives the build when there is a picture, and null while there is none; must be constant */
  onReady?(build: Build | null): void;
  /** describes the picture for screen readers */
  label: string;
  /** the number on each dot, by hotspot id; without it dots count from 1 */
  numbers?: Record<string, number>;
  /** sets the size */
  className?: string;
  /** lies over the model */
  children?: ReactNode;
}

/** How wide the round tap area of a number is, in pixels. They are moved apart until none lie over each other. */
const DOT_SIZE = 44;
/** How far from a pick point a click on the model still counts, in metres. */
const PICK_DISTANCE = 0.5;
/** What the keys do to the model: degrees to the right and up, and how much nearer. The arrows turn the view as Numpad 4, 6, 8 and 2 do in Blender. */
const KEY_TURNS: Record<string, [number, number, number?]> = {
  ArrowLeft: [-15, 0],
  ArrowRight: [15, 0],
  ArrowUp: [0, 15],
  ArrowDown: [0, -15],
  "+": [0, 0, 0.8],
  "=": [0, 0, 0.8],
  "-": [0, 0, 1.25],
};
/** How often the viewer starts again by itself after the browser takes its WebGL context away. */
const MAX_RESTARTS = 3;

type Problem = "download" | "damaged" | "unsupported" | "lost";
const PROBLEM_TEXT: Record<Problem, string> = {
  download: "The 3D model could not be downloaded.",
  damaged: "The 3D model could not be shown.",
  unsupported: "Your browser can't show the 3D models. You can follow the steps without them. To see them, search the settings of your browser for \"acceleration\", switch it on, and start the browser again.",
  lost: "The graphics card stopped drawing the 3D model.",
};

/** The button on a part. */
export const dotId = (hotspotId: string) => `dot-${hotspotId}`;

/** Hotspots as they are on the picture: with a clip, where the model has moved them to. */
type Placed = (hotspot: Hotspot) => Vec3;
const atRest: Placed = ({ at }) => at;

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
  strip = null,
  noBar = false,
  covered = false,
  onReady,
  label,
  numbers,
  className = "",
  children,
}: ViewportProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage | null>(null);
  const dots = useRef(new Map<string, HTMLButtonElement>());
  const latest = useRef({ hotspots, onSelect, onTap, ready: false });
  const placed = useRef(atRest);
  /** goes up to build a new scene, when the browser took the WebGL context away */
  const [attempt, setAttempt] = useState(0);
  /** how often that happened since the page came, or since the learner asked to try again */
  const [losses, setLosses] = useState(0);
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
  const gaveUp = losses > MAX_RESTARTS;
  const problem = noWebGL ? "unsupported" : gaveUp ? "lost" : (current?.problem ?? (current && !build ? "damaged" : undefined));
  const status = problem ? "failed" : build ? "ready" : "loading";

  const player = playback?.player;
  /** the animation on screen; when it is done the frame shows, which for a part is what its animation ends with */
  const timeline = playback && player!.status !== "done" ? playback.timeline : null;
  const subscribe = player?.subscribe;
  /** what the subscription to the animation saw last */
  const [seen, setSeen] = useState<{ mode: Mode; repeating: boolean }>({ mode: "object", repeating: false });
  const mode = timeline ? seen.mode : frame.mode;
  /** the main action, while it repeats */
  const repeated = timeline && seen.repeating ? timeline.actions[timeline.main] : null;

  /** the clip of the frame, which waits while an animation is on the picture */
  const clip = (build && frame.clip && build.clips?.[frame.clip]) || null;
  const clipPlayer = useClip(timeline ? null : clip, calm, place);
  const subscribeClip = clipPlayer?.subscribe;

  // A part shows where its main action goes while that repeats. A step shows what comes next all the time.
  // While the model moves, the dashes of another pose would only be in the way.
  const ghostShape = clip && !timeline ? null : timeline && playback!.of === "part" ? (repeated?.to.model ?? null) : ghost;

  const placeDots = () => {
    const now = stage.current;
    const host = hostRef.current;
    if (!now || !host) return;
    const shown = latest.current.hotspots.filter(({ id }) => dots.current.has(id));
    const places = shown.map((hotspot) => now.project(placed.current(hotspot)));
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
    if (gaveUp) return; // a device that keeps losing its context would loop for ever
    try {
      stage.current = createStage(hostRef.current!, {
        onPick: (point) => {
          const now = latest.current;
          if (!now.ready) return;
          if (now.onTap) return now.onTap();
          const hit = point && nearestHotspot(point, now.hotspots.map((hotspot) => ({ ...hotspot, at: placed.current(hotspot) })), PICK_DISTANCE);
          if (hit) now.onSelect(hit.id);
        },
        onFrame: placeDots,
        onTurned: setTurned,
        onContextLost: () => {
          setAttempt((n) => n + 1);
          setLosses((n) => n + 1);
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
    else if (animatedStep.current !== place || !stage.current?.isTurned()) {
      animatedStep.current = null; // Back to that step is a new visit
      stage.current?.look({ model: frame.model, view: frame.view, turn: frame.turn, pan: frame.pan, closeup: frame.closeup });
    }
  }, [animatedOf, frame.view, frame.turn, frame.pan, frame.model, frame.closeup, place, attempt]);
  useEffect(() => stage.current?.setSpin(spin), [spin, attempt]);
  useEffect(() => stage.current?.setBuild(build), [build, attempt]);
  useEffect(() => {
    if (build && !animated && !clip) stage.current?.show({ ...frame, outline, highlight });
  }, [build, animated, clip, frame, outline, highlight, attempt]);
  useEffect(() => {
    const now = stage.current;
    if (!build || !now || !clip || !subscribeClip) return;
    // Each number stays on the part that it is about.
    const anchors = new Map(hotspots.map((hotspot) => [hotspot.id, anchorOf(build, frame.model, hotspot.at)]));
    const leave = subscribeClip((at) => {
      const { from, to, mix } = shapesAt(clip, at);
      const look = { ...frame, outline, highlight };
      now.show({ ...look, model: from }, { ...look, model: to }, mix);
      const [start, end] = [shapePositions(build, from), shapePositions(build, to)];
      placed.current = (hotspot) => {
        const anchor = anchors.get(hotspot.id);
        return anchor ? placeOfAnchor(anchor, start, end, mix) : hotspot.at;
      };
    });
    return () => {
      leave();
      placed.current = atRest;
    };
  }, [build, clip, subscribeClip, frame, outline, highlight, hotspots, attempt]);
  useEffect(() => {
    if (build) stage.current?.setGhost(ghostShape);
  }, [build, ghostShape, attempt]);
  useEffect(() => stage.current?.showBones(!frame.noBones), [frame.noBones, attempt]);
  useEffect(() => {
    const now = stage.current;
    if (!build || !now || !timeline || !subscribe) return;
    const leave = subscribe((seconds, repeating) => {
      const sample = sampleTimeline(timeline, seconds);
      const { index } = sample;
      const progress = calm ? Math.round(sample.progress) : sample.progress;
      const { from, to, fromHere } = timeline.actions[index];
      now.show(lookOf(from), lookOf(to), progress);
      now.turn(from, to, progress, fromHere);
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
  useEffect(() => onReady?.(ready ? build : null), [onReady, ready, build]);

  const resetView = () => {
    stage.current?.look(frame);
    hostRef.current?.focus({ preventScroll: true }); // the button goes away
  };

  return (
    <div className={`flex flex-col overflow-clip bg-viewport ${className}`}>
      <div className="relative min-h-0 flex-1 overflow-clip">
        {/* The padding is room for the mode and the reset button, which the model stays out of. */}
        <div
          ref={hostRef}
          role="img"
          aria-label={label}
          tabIndex={ready && !covered ? 0 : -1}
          hidden={status === "failed"}
          onKeyDown={(e) => {
            const move = KEY_TURNS[e.key];
            if (!move || e.ctrlKey || e.metaKey || e.altKey || covered) return;
            e.preventDefault();
            stage.current?.nudge(...move);
          }}
          className="peer absolute inset-0 cursor-grab pt-2 pb-10 active:cursor-grabbing"
        />
        {/* Only with the keyboard: a mouse shows by itself that the model turns. The canvas covers a ring of the host itself. */}
        <div aria-hidden className="pointer-events-none absolute inset-0 hidden outline-2 -outline-offset-2 outline-accent-text peer-focus-visible:block">
          <p className="absolute top-2 left-2 rounded-sm bg-gap px-2 py-1 text-sm text-fg">Arrow keys turn, + and - zoom</p>
        </div>
        {ready &&
          hotspots.map((h, i) => {
            const selected = h.id === selectedId;
            const number = numbers?.[h.id] ?? i + 1;
            return (
              <button
                key={h.id}
                ref={(el) => {
                  if (el) dots.current.set(h.id, el);
                  else dots.current.delete(h.id);
                }}
                id={dotId(h.id)}
                type="button"
                aria-label={`${number}: ${h.label}`}
                aria-pressed={selected}
                onClick={() => onSelect(h.id)}
                className={`group absolute top-0 left-0 grid size-[44px] place-items-center rounded-full select-none [-webkit-touch-callout:none] ${animated ? "invisible" : "data-behind:opacity-35"} ${selected ? "z-10" : ""}`}
              >
                <span className={`grid place-items-center rounded-full leading-none font-bold text-black tabular-nums transition-[width,height,background-color] duration-200 ${markLook(selected, h.step === place)}`}>
                  {number}
                </span>
              </button>
            );
          })}
        {ready && showMode && (
          <p className="pointer-events-none absolute bottom-2 left-4 text-sm text-fg">
            <ModeLabel mode={mode} />
          </p>
        )}
        {ready && noBar && clipPlayer && (
          <button type="button" onClick={clipPlayer.playing ? clipPlayer.pause : clipPlayer.play} aria-label={clipPlayer.playing ? "Pause the animation" : "Play the animation"} className="absolute bottom-0 left-1/2 z-20 grid h-11 w-12 -translate-x-1/2 place-items-center rounded-sm text-fg hover:bg-field focus-visible:-outline-offset-2">
            {clipPlayer.playing ? <Icon.Pause aria-hidden /> : <Icon.Play aria-hidden />}
          </button>
        )}
        {ready && turned && !covered && (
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
            <p className="max-w-[28rem] leading-relaxed">{PROBLEM_TEXT[problem]}</p>
            {(problem === "download" || problem === "lost") && (
              <button
                type="button"
                onClick={() => {
                  if (problem === "lost") {
                    setLosses(0);
                    return setAttempt(attempt + 1);
                  }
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
      {/* While another animation plays it keeps its room, so the model keeps its size. */}
      {(strip || clip) && !noBar && <TimeStrip key={place} picture={strip?.picture} clip={clip} player={clipPlayer} graph={strip?.graph ?? frame.graph === true} layout={strip?.layout ?? null} hidden={strip?.hidden ?? false} />}
    </div>
  );
}
