"use client";

import { useLayoutEffect, useRef } from "react";
import { isAtEnd, neighbourTime, type Timeline } from "@/lib/timeline";
import { Icon } from "../ui";
import type { Player } from "./usePlayer";

interface ScrubBarProps {
  timeline: Timeline;
  player: Player;
  /** the player goes from action to action, and shows each at its end */
  calm: boolean;
}

export const isRunning = ({ status }: Player) => status === "playing" || status === "repeating";

/** Half the width of a browser's own slider thumb: how far its middle stays from the ends of the slider. */
const THUMB = "8px";
/** Where a part of the way (0 to 1) is on the track. */
const along = (part: string | number) => `calc(${THUMB} + (100% - 2 * ${THUMB}) * ${part})`;

/** Play and pause, and a track to drag through the animation, with a mark where each action starts. */
export default function ScrubBar({ timeline, player, calm }: ScrubBarProps) {
  const track = useRef<HTMLDivElement>(null);
  const slider = useRef<HTMLInputElement>(null);
  /** the time on show, in seconds */
  const now = useRef(0);
  const { duration, actions } = timeline;
  const { subscribe, seek, index } = player;
  const running = isRunning(player);
  /** whether the learner holds the bar */
  const held = useRef(false);

  // Let go with the bar at the end, the animation is done. Until then the bar stays, because it is what the finger holds.
  // The bar itself says where it is: with less motion it stands at the end all through the last action, and React
  // does not tell of a drag that leaves it there.
  useLayoutEffect(() => {
    const letGo = () => {
      if (held.current && isAtEnd(timeline, Number(slider.current!.value))) seek(duration);
      held.current = false;
    };
    window.addEventListener("pointerup", letGo);
    window.addEventListener("pointercancel", letGo);
    return () => {
      window.removeEventListener("pointerup", letGo);
      window.removeEventListener("pointercancel", letGo);
    };
  }, [seek, timeline, duration]);

  // Without React, because this happens at every frame. In a layout effect, here and above: when the lesson is left, a
  // plain effect ends some time after the elements are gone, and a frame in between would find no bar to move.
  useLayoutEffect(
    () =>
      subscribe((seconds) => {
        now.current = seconds;
        // A screen reader speaks at each new value, so its own slider stands still while it plays. The drawing moves.
        if (!running) slider.current!.value = String(seconds);
        track.current!.style.setProperty("--at", String(seconds / duration));
      }),
    [subscribe, duration, running],
  );

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    // With less motion the bar stands at the end of an action, so the way to the others counts from its start.
    const from = calm ? actions[index].start : now.current;
    const [back, forward] = [neighbourTime(timeline, from, -1), neighbourTime(timeline, from, 1)];
    const targets: Record<string, number> = {
      ArrowLeft: back,
      ArrowDown: back,
      ArrowRight: forward,
      ArrowUp: forward,
      Home: 0,
      End: duration,
    };
    if (!Object.hasOwn(targets, e.key)) return;
    e.preventDefault();
    seek(targets[e.key]);
  };

  // 44 px high at every text size, like the numbers: with large text on a small phone the room is for the words.
  return (
    <div className="-ml-3 flex h-[44px] min-w-0 flex-1 items-center gap-1">
      <button
        type="button"
        onClick={running ? player.pause : player.play}
        aria-label={running ? "Pause" : "Play"}
        className="grid size-[44px] shrink-0 place-items-center text-fg hover:bg-field focus-visible:-outline-offset-2"
      >
        {running ? <Icon.Pause aria-hidden /> : <Icon.Play aria-hidden />}
      </button>
      <div ref={track} className="relative h-[44px] min-w-0 flex-1 rounded-sm has-focus-visible:shadow-[0_0_0_2px_var(--gap)] has-focus-visible:outline-2 has-focus-visible:-outline-offset-2 has-focus-visible:outline-accent-text">
        <div className="absolute inset-y-0 my-auto h-1.5 rounded-full bg-gap" style={{ left: THUMB, right: THUMB }} />
        <div className="absolute inset-y-0 my-auto h-1.5 rounded-full bg-accent" style={{ left: THUMB, width: `calc((100% - 2 * ${THUMB}) * var(--at, 0))` }} />
        {actions.map(({ start }) => (
          <span key={start} data-mark className="absolute inset-y-0 my-auto h-3.5 w-0.5 -translate-x-1/2 bg-muted" style={{ left: along(start / duration) }} />
        ))}
        <span className="absolute inset-y-0 my-auto h-5 w-2.5 -translate-x-1/2 rounded-[3px] bg-fg shadow-[0_0_0_2px_var(--panel)]" style={{ left: along("var(--at, 0)") }} />
        {/* The browser's own slider lies over the drawing and does the work. */}
        <input
          ref={slider}
          type="range"
          min={0}
          max={duration}
          step="any"
          defaultValue={0}
          aria-label="How it is made"
          aria-valuetext={`Action ${index + 1} of ${actions.length}: ${actions[index].text}`}
          onPointerDown={(e) => {
            e.currentTarget.value = String(now.current);
            held.current = true;
          }}
          onChange={(e) => seek(Number(e.currentTarget.value), held.current)}
          onKeyDown={onKeyDown}
          className="absolute inset-0 m-0 size-full cursor-ew-resize opacity-0 [touch-action:pan-y]"
        />
      </div>
    </div>
  );
}
