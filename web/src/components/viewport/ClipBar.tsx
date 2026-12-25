"use client";

import { useLayoutEffect, useRef } from "react";
import { endFrame, firstFrame, frameNumbers, lastFrame, valueNumbers, valueRange, type Clip, type Curve } from "@/lib/clip";
import { Icon } from "../ui";
import type { ClipPlayer } from "./useClip";

interface ClipBarProps {
  clip: Clip;
  player: ClipPlayer;
  /** whether to show the curves over the Timeline */
  graph: boolean;
}

/** Blender's colors for the three axes in the Graph Editor. */
const AXIS_COLOR: Record<Curve["axis"], string> = { x: "#ff5a72", y: "#8bdc00", z: "#5aa9ff" };
/** Room at both ends of the Timeline, for the number at the playhead. */
const EDGE = "18px";
const across = (part: number | string) => `calc(${EDGE} + (100% - 2 * ${EDGE}) * ${part})`;

/** The curves of a clip as the Graph Editor draws them: frames to the right, the value upward. */
function Graph({ curves, first, last }: { curves: Curve[]; first: number; last: number }) {
  const range = valueRange(curves);
  const x = (frame: number) => ((frame - first) / (last - first)) * 100;
  const y = (value: number) => (1 - (value - range[0]) / (range[1] - range[0])) * 100;
  const line = (places: [number, number][]) => places.map(([frame, value]) => `${x(frame).toFixed(2)},${y(value).toFixed(2)}`).join(" ");
  const marks = curves.flatMap(({ keys }, curve) => keys.map((key, i) => ({ ...key, id: `${curve}-${i}` })));
  return (
    <div role="img" aria-label={`Graph Editor: ${curves.map(({ label }) => label).join(", ")}`} className="border-b border-gap bg-head">
      <p className="flex gap-3 border-b border-gap px-2 py-1 text-xs">
        {curves.map(({ label, axis }) => (
          <span key={label} style={{ color: AXIS_COLOR[axis] }}>
            {label}
          </span>
        ))}
      </p>
      <div className="relative h-24 overflow-clip lg:h-32">
        {valueNumbers(range).map((value) => (
          <div key={value} className="absolute inset-x-0 border-t border-white/10" style={{ top: `${y(value)}%` }}>
            {/* A number at the very edge would be cut in half. */}
            {y(value) > 8 && y(value) < 92 && <span className="absolute left-1 -translate-y-1/2 bg-head pr-1 text-xs text-muted tabular-nums">{value}</span>}
          </div>
        ))}
        <div className="absolute inset-y-0" style={{ left: EDGE, right: EDGE }}>
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible" fill="none">
            {marks.map(({ id, at, left, right }) => (
              <polyline key={id} points={line([left ?? at, at, right ?? at])} stroke="#e6e6e6" strokeOpacity={0.55} vectorEffect="non-scaling-stroke" />
            ))}
            {curves.map(({ label, axis, points }) => (
              <polyline key={label} points={line(points)} stroke={AXIS_COLOR[axis]} strokeWidth={2} vectorEffect="non-scaling-stroke" />
            ))}
          </svg>
          {marks.flatMap(({ id, at, left, right }) =>
            [left, right, at].map(
              (place, i) =>
                place && (
                  <span key={`${id}-${i}`} className={`absolute -translate-1/2 rounded-full ${i === 2 ? "size-2 bg-select" : "size-1.5 border border-fg/80"}`} style={{ left: `${x(place[0])}%`, top: `${y(place[1])}%` }} />
                ),
            ),
          )}
        </div>
      </div>
    </div>
  );
}

/** Blender's Timeline under the picture: play and pause, the frames with a diamond at each keyframe, and a playhead to drag. */
export default function ClipBar({ clip, player, graph }: ClipBarProps) {
  const [first, last, end] = [firstFrame(clip), lastFrame(clip), endFrame(clip)];
  const strip = useRef<HTMLDivElement>(null);
  const number = useRef<HTMLSpanElement>(null);
  const slider = useRef<HTMLInputElement>(null);
  const { subscribe, playing } = player;
  const part = (frame: number) => (frame - first) / (last - first);

  // Without React, because this happens at every frame.
  useLayoutEffect(
    () =>
      subscribe((frame) => {
        const whole = Math.min(end, Math.floor(frame));
        strip.current!.style.setProperty("--at", String((Math.min(last, frame) - first) / (last - first)));
        number.current!.textContent = String(whole);
        slider.current!.value = String(whole);
        slider.current!.setAttribute("aria-valuetext", `Frame ${whole} of ${end}`);
      }),
    [subscribe, first, last, end],
  );

  return (
    <div className="flex shrink-0 items-end border-t border-gap bg-panel select-none">
      <button type="button" onClick={playing ? player.pause : player.play} aria-label={playing ? "Pause the animation" : "Play the animation"} className="grid size-[48px] shrink-0 place-items-center text-fg hover:bg-field focus-visible:-outline-offset-2">
        {playing ? <Icon.Pause aria-hidden /> : <Icon.Play aria-hidden />}
      </button>
      <div ref={strip} className="relative min-w-0 flex-1 has-focus-visible:outline-2 has-focus-visible:-outline-offset-2 has-focus-visible:outline-accent-text">
        {graph && clip.curves && <Graph curves={clip.curves} first={first} last={last} />}
        <div className="relative h-[48px] bg-head">
          {end < last && <span className="absolute inset-y-0 right-0 bg-black/35" style={{ left: across(part(end + 0.5)) }} />}
          {frameNumbers(clip).map((frame) => (
            <span key={frame} className="absolute inset-y-0 w-px bg-white/10" style={{ left: across(part(frame)) }}>
              <span className="absolute top-1 -translate-x-1/2 text-xs text-muted tabular-nums">{frame}</span>
            </span>
          ))}
          {clip.keys.map((frame) => (
            <span key={frame} data-key={frame} className="absolute bottom-2.5 size-2.5 -translate-x-1/2 rotate-45 border border-gap bg-select" style={{ left: across(part(frame)) }} />
          ))}
        </div>
        <span aria-hidden className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-accent-text" style={{ left: across("var(--at, 0)") }}>
          <span ref={number} className="absolute bottom-[27px] left-1/2 min-w-6 -translate-x-1/2 rounded-sm bg-accent px-1 text-center text-xs font-semibold text-white tabular-nums">
            {first}
          </span>
        </span>
        {/* The browser's own slider lies over the drawing and does the work. Half its thumb is 8 px, so its ends lie on those of the frames. */}
        <input
          ref={slider}
          type="range"
          min={first}
          max={last}
          step={1}
          defaultValue={first}
          aria-label="Frame"
          onChange={(e) => player.seek(Math.min(end, Number(e.currentTarget.value)))}
          className="absolute inset-y-0 right-2.5 left-2.5 m-0 h-full w-[calc(100%-1.25rem)] cursor-ew-resize opacity-0 [touch-action:pan-y]"
        />
      </div>
    </div>
  );
}
