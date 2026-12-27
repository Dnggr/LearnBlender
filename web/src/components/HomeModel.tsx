"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useMemo, useRef, useState, useSyncExternalStore } from "react";
import { flushSync } from "react-dom";
import type { Build } from "@/lib/build";
import { buildUrl, frameForStep } from "@/lib/frames";
import { hotspotsForModel } from "@/lib/hotspots";
import type { Hotspot, Lesson } from "@/lib/lessons";
import { buildTimeline, restFrame, type Timeline } from "@/lib/timeline";
import { Icon } from "./ui";
import { Keys } from "./LessonParts";
import { useCalm } from "./lesson/useCalm";
import { isRunning } from "./viewport/ScrubBar";
import { usePlayer } from "./viewport/usePlayer";

// The text of the page is there at once, and the 3D code comes after it.
const Viewport = dynamic(() => import("./viewport/Viewport"), { ssr: false, loading: () => <div className="flex-1 bg-viewport" /> });

const WIDE = "(min-width: 1024px)";
const subscribe = (onChange: () => void) => {
  const asked = window.matchMedia(WIDE);
  asked.addEventListener("change", onChange);
  return () => asked.removeEventListener("change", onChange);
};
/** Whether there is room beside the text. A small screen does not download the model. */
const useWide = () =>
  useSyncExternalStore(
    subscribe,
    () => window.matchMedia(WIDE).matches,
    () => false,
  );

/** The model of a lesson on the home page, to try what the site does: a click on a part shows how it is made. */
export default function HomeModel({ lesson, number }: { lesson: Lesson; number: string }) {
  const [open, setOpen] = useState<{ part: Hotspot; timeline: Timeline | null } | null>(null);
  const [build, setBuild] = useState<Build | null>(null);
  const text = useRef<HTMLDivElement>(null);
  const calm = useCalm();
  const wide = useWide();

  const goal = useMemo(() => frameForStep(lesson, null), [lesson]);
  const spots = useMemo(() => hotspotsForModel(lesson, lesson.goal.model), [lesson]);
  const timeline = open?.timeline ?? null;
  const player = usePlayer(timeline, { ready: build !== null, repeats: false, inSteps: calm });
  const playing = timeline !== null && player.status !== "done";
  const action = playing ? timeline.actions[player.index] : undefined;
  /** the lesson's own picture comes back when the animation is over, so all numbers can be clicked again */
  const frame = playing ? restFrame(timeline, goal) : goal;

  const control = !playing
    ? { name: "Watch again", Sign: Icon.Rotate, press: player.replay }
    : isRunning(player)
      ? { name: "Pause", Sign: Icon.Pause, press: player.pause }
      : { name: "Play", Sign: Icon.Play, press: player.play };

  return (
    <div className="hidden h-[34rem] flex-col overflow-clip rounded-md border-2 border-gap lg:flex">
      {wide ? (
        <Viewport
          buildUrl={buildUrl(lesson)}
          frame={frame}
          outline={false}
          ghost={null}
          highlight={timeline ? undefined : open?.part.faces}
          hotspots={spots}
          selectedId={open?.part.id ?? null}
          place="home"
          showMode={false}
          // Its numbers are to be clicked, so they stay where they are.
          spin={false}
          calm={calm}
          onSelect={(id) => {
            const part = spots.find((spot) => spot.id === id)!;
            setOpen({ part, timeline: buildTimeline(lesson, part) });
            // The numbers are hidden while it plays, and the one that had the focus would lose it.
            text.current!.focus({ preventScroll: true });
          }}
          onTap={playing ? (isRunning(player) ? player.pause : player.play) : undefined}
          playback={timeline && { timeline, player, of: "part" }}
          onReady={setBuild}
          label={`3D model: ${lesson.goal.caption}`}
          className="min-h-0 flex-1"
        />
      ) : (
        <div className="flex-1 bg-viewport" />
      )}
      {/* As high for the longest text as for the first one, so the model keeps its size. */}
      <div
        ref={text}
        tabIndex={-1}
        onKeyDown={(e) => {
          if (e.key !== "Escape" || !open) return;
          // What had the focus goes, so it goes back to the number of the part.
          const number = text.current!.parentElement!.querySelector<HTMLElement>("[aria-pressed=true]");
          flushSync(() => setOpen(null));
          number?.focus({ preventScroll: true });
        }}
        className="h-[9.5rem] outline-none shrink-0 overflow-y-auto bg-card px-4 py-3 text-sm leading-relaxed"
      >
        {!open ? (
          <>
            <p className="text-base font-semibold">Try it: click a number.</p>
            <p className="mt-1 text-muted">
              You see how that part is made, key by key. In lesson{" "}
              <Link href={`/learn/${lesson.id}`} className="text-accent-text underline underline-offset-4">
                {number}
              </Link>{" "}
              you build this brazier yourself, from one cylinder.
            </p>
          </>
        ) : (
          <>
            <div className="-mt-2 flex items-center gap-1">
              <p className="min-w-0 flex-1 font-semibold">
                {open.part.label}
                {action && <span className="ml-2 font-normal text-muted tabular-nums">{`${player.index + 1} of ${timeline!.actions.length}`}</span>}
              </p>
              {/* One button for all three, so it keeps the focus. */}
              {timeline && (
                <button type="button" onClick={control.press} aria-label={control.name} title={control.name} className="grid size-11 place-items-center rounded-sm hover:bg-field focus-visible:-outline-offset-2">
                  <control.Sign aria-hidden />
                </button>
              )}
              <Link href={`/learn/${lesson.id}`} className="grid min-h-11 place-items-center px-2 text-accent-text underline underline-offset-4">
                Lesson {number}
              </Link>
            </div>
            <p role="status">{action ? action.text : open.part.how}</p>
            {action && <Keys keys={action.keys} />}
          </>
        )}
      </div>
    </div>
  );
}
