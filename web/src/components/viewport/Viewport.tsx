"use client";

import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { parseBuild, type Build } from "@/lib/build";
import type { Frame } from "@/lib/frames";
import { nearestHotspot } from "@/lib/hotspots";
import type { Hotspot } from "@/lib/lessons";
import HintLine from "./HintLine";
import { createStage, type Stage } from "./stage";
import ToolColumn from "./ToolColumn";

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
  /** describes the picture for screen readers */
  label: string;
  /** the number on each dot, by hotspot id; without it dots count from 1 */
  numbers?: Record<string, number>;
  /** sets the height; style `data-failed:` for when there is no picture to show */
  className?: string;
  /** replaces the resting text of the hint line */
  hint?: string;
  /** offered in the hint line when there are no parts to tap */
  onShowFinished?(): void;
  /** drawn over the picture */
  children?: ReactNode;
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
  label,
  numbers,
  className = "",
  hint,
  onShowFinished,
  children,
}: ViewportProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const stage = useRef<Stage | null>(null);
  const dots = useRef(new Map<string, HTMLButtonElement>());
  const latest = useRef({ hotspots, onSelect, ready: false });
  /** goes up when the browser takes the WebGL context away, to build a new scene */
  const [attempt, setAttempt] = useState(0);
  const [noWebGL, setNoWebGL] = useState(false);
  /** goes up when the learner asks to load the model again */
  const [retry, setRetry] = useState(0);
  const [loaded, setLoaded] = useState<{ url: string; build?: Build; problem?: Problem } | null>(null);
  const [wire, setWire] = useState(false);
  const [ghostOn, setGhostOn] = useState(true);

  const current = loaded?.url === buildUrl ? loaded : null;
  const usable = current?.build && hasAll(current.build, [frame.model, ghost ?? frame.model], [...frame.select, ...(highlight ?? [])]);
  const build = usable ? current.build! : null;
  const problem = noWebGL || attempt > MAX_RESTARTS ? "unsupported" : (current?.problem ?? (current && !build ? "damaged" : undefined));
  const status = problem ? "failed" : build ? "ready" : "loading";
  const hasGhost = ghost !== null && ghost !== frame.model;
  const ghostShape = hasGhost && ghostOn ? ghost : null;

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
    latest.current = { hotspots, onSelect, ready: status === "ready" };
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
          const hit = nearestHotspot(point, now.hotspots, PICK_DISTANCE);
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
  useEffect(() => stage.current?.look(frame.view), [frame.view, frame.model, stepId, attempt]);
  useEffect(() => stage.current?.setBuild(build), [build, attempt]);
  useEffect(() => {
    if (build) stage.current?.show({ ...frame, outline, highlight });
  }, [build, frame, outline, highlight, attempt]);
  useEffect(() => {
    if (build) stage.current?.setGhost(ghostShape);
  }, [build, ghostShape, attempt]);
  useEffect(() => stage.current?.setWire(wire), [wire, attempt]);

  return (
    <div className={`flex flex-col ${className}`} data-failed={status === "failed" || undefined}>
      <div className="relative min-h-0 flex-1 viewport-picture overflow-clip bg-[#3d3d3d]">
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
              ? "size-9 bg-[#ff9a2e] text-base ring-2 ring-white"
              : stepId !== undefined && h.step === stepId
                ? "size-8 bg-white text-sm ring-4 ring-white/40 group-hover:size-9"
                : "size-6 bg-[#e6e6e6] text-xs ring-2 ring-black/50 group-hover:size-7";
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
                className={`group absolute top-0 left-0 grid size-11 place-items-center rounded-full data-behind:opacity-35 ${selected ? "z-10" : ""}`}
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
              wire={wire}
              onWire={setWire}
              ghost={ghostShape !== null}
              onGhost={hasGhost ? setGhostOn : undefined}
              onView={(view) => stage.current?.look(view === "home" ? frame.view : view)}
            />
            <div className="tools-room pointer-events-none absolute top-1 left-0">
              <p className="flex h-8 items-center rounded-[4px] bg-[#232323] px-2.5 text-xs text-[#e6e6e6]">{frame.mode === "edit" ? "Edit Mode" : "Object Mode"}</p>
            </div>
          </>
        )}
        {problem && (
          <div role="status" className="absolute inset-0 flex flex-col items-center justify-center px-6 pt-9 text-center text-sm text-[#e6e6e6]">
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
      {status !== "failed" && <HintLine hint={hint} loading={status === "loading"} hasParts={hotspots.length > 0} onShowFinished={onShowFinished} />}
    </div>
  );
}
