"use client";

import { useLayoutEffect, useRef } from "react";
import { endFrame, frameNumbers, valueNumbers, valueRange, type Clip, type Curve } from "@/lib/clip";
import { GRAPH_LINE, type Layout, LINE, MARKERS, NUMBERS, pictureOf, spanOf, timelineInWords } from "@/lib/keyframes";
import type { ChannelRow, Diamonds, TimelinePicture } from "@/lib/lessons";
import { CLOSED_EYE, EYE, Mark, ring } from "../lesson/Outliner";
import { Icon } from "../ui";
import type { ClipPlayer } from "./useClip";

interface TimeStripProps {
  /** the editor as it is when the step is done; left out on a screen that is no step in Blender */
  picture?: TimelinePicture;
  /** the clip on the picture, if one plays there */
  clip: Clip | null;
  /** null while the clip waits for another animation */
  player: ClipPlayer | null;
  /** whether it is the Graph Editor */
  graph: boolean;
  /** what the pictures of the lesson have in common, or null when it has none */
  layout: Layout | null;
  /** keeps the room without a picture in it */
  hidden: boolean;
}

/** Blender's colors for the three axes in the Graph Editor. */
const AXIS_COLOR: Record<Curve["axis"], string> = { x: "#ff5a72", y: "#8bdc00", z: "#5aa9ff" };
/** Room at both ends, for the number at the playhead. */
const EDGE = "18px";
const across = (part: number | string) => `calc(${EDGE} + (100% - 2 * ${EDGE}) * ${part})`;
const RING = "rounded-full ring-2 ring-accent-text";

type Place = (frame: number) => number;

/** The diamonds of one line, with a bar where nothing moves from one to the next. */
function Line({ row: { keys = [], selected = [], holds = [] }, top, part, point = [] }: { row: Diamonds; top: number; part: Place; point?: TimelinePicture["point"] }) {
  return (
    <div className="absolute inset-x-0" style={{ top, height: LINE }}>
      {holds.map(([from, to]) => (
        <span key={from} className={`absolute inset-y-[5px] ${selected.includes(from) || selected.includes(to) ? "bg-select/60" : "bg-white/15"}`} style={{ left: across(part(from)), right: `calc(100% - ${across(part(to))})` }} />
      ))}
      {keys.map((frame) => (
        <span key={frame} className={`absolute top-1/2 grid size-[18px] -translate-1/2 place-items-center ${point.includes(frame) ? RING : ""}`} style={{ left: across(part(frame)) }}>
          <span data-key={frame} className={`size-2.5 rotate-45 border border-black ${selected.includes(frame) ? "bg-select" : "bg-[#bfbfbf]"}`} />
        </span>
      ))}
    </div>
  );
}

/** The curves of a clip as the Graph Editor draws them: frames to the right, the value upward. */
function Graph({ curves, part, selected = [], point = [] }: { curves: Curve[]; part: Place; selected?: number[]; point?: TimelinePicture["point"] }) {
  const range = valueRange(curves);
  const x = (frame: number) => part(frame) * 100;
  const y = (value: number) => (1 - (value - range[0]) / (range[1] - range[0])) * 100;
  const line = (places: [number, number][]) => places.map(([frame, value]) => `${x(frame).toFixed(2)},${y(value).toFixed(2)}`).join(" ");
  const marks = curves.flatMap(({ keys }, curve) => keys.map((key, i) => ({ ...key, id: `${curve}-${i}` })));
  return (
    <>
      {valueNumbers(range).map((value) => (
        <div key={value} className="absolute inset-x-0 border-t border-white/10" style={{ top: `${y(value)}%` }}>
          {/* A number at the very edge would be cut in half. */}
          {y(value) > 8 && y(value) < 92 && <span className="absolute left-1 -translate-y-1/2 bg-head pr-1 text-muted tabular-nums">{value}</span>}
        </div>
      ))}
      <div className="absolute inset-y-0" style={{ left: EDGE, right: EDGE }}>
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible" fill="none" aria-hidden>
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
                <span key={`${id}-${i}`} className={`absolute grid size-4 -translate-1/2 place-items-center ${i === 2 && point.includes(at[0]) ? RING : ""}`} style={{ left: `${x(place[0])}%`, top: `${y(place[1])}%` }}>
                  <span className={`rounded-full ${i < 2 ? "size-1.5 border border-fg/80" : selected.includes(at[0]) ? "size-2 bg-select" : "size-2 border border-fg/50 bg-black"}`} />
                </span>
              ),
          ),
        )}
      </div>
    </>
  );
}

/** One line of the list at the left. */
function Channel({ row, height, eye }: { row: ChannelRow; height: number; eye: boolean }) {
  return (
    <li className={`flex items-center gap-1 pr-1 ${row.lit ? "bg-white/20" : ""} ${row.hidden ? "text-muted" : ""}`} style={{ height, paddingLeft: 4 + row.depth * 8 }}>
      {row.axis ? (
        <span className="h-3/4 w-1 shrink-0" style={{ background: AXIS_COLOR[row.axis], opacity: row.hidden ? 0.3 : 1 }} />
      ) : (
        <span className={ring(row.point === "arrow")}>
          <Mark className={row.open ? "rotate-90" : ""}>
            <path d="M6 4.5L9.5 8 6 11.5" />
          </Mark>
        </span>
      )}
      {eye && row.axis && <Mark>{row.hidden ? CLOSED_EYE : EYE}</Mark>}
      <span className={`truncate px-0.5 leading-none ${ring(row.point === "name")}`}>{row.name}</span>
    </li>
  );
}

/**
 * Blender's Timeline or Graph Editor under the 3D viewport. It is also what plays the clip: the playhead moves with it,
 * and the learner can drag that.
 */
export default function TimeStrip({ picture, clip, player, graph, layout, hidden }: TimeStripProps) {
  const [first, last] = spanOf(layout, picture, clip);
  const shown = picture ?? (clip && pictureOf(clip));
  const height = layout?.height ?? LINE + 8;
  const strip = useRef<HTMLDivElement>(null);
  const number = useRef<HTMLSpanElement>(null);
  const field = useRef<HTMLSpanElement>(null);
  const slider = useRef<HTMLInputElement>(null);
  /** the frame on show, which the slider does not follow while it plays */
  const now = useRef(0);
  const subscribe = player?.subscribe;
  const playing = player?.playing ?? false;
  const end = clip ? endFrame(clip) : last;
  const part = (frame: number) => (frame - first) / (last - first);
  const point = picture?.point ?? [];
  const at = picture?.frame ?? first;

  const hiddenCurves = picture?.rows?.filter((row) => row.hidden).map((row) => row.name) ?? [];
  const curves = (graph && clip?.curves?.filter(({ label }) => !hiddenCurves.includes(label))) || [];
  const rows = picture?.rows ?? (graph ? curves.map(({ label, axis }): ChannelRow => ({ name: label, depth: 0, axis })) : []);
  const line = graph ? GRAPH_LINE : LINE;

  // Without React, because this happens at every frame.
  useLayoutEffect(() => {
    const show = (frame: number) => {
      const whole = Math.min(end, Math.floor(frame));
      strip.current!.style.setProperty("--at", String((Math.min(last, frame) - first) / (last - first)));
      for (const place of [number.current, field.current]) if (place) place.textContent = String(whole);
      now.current = whole;
      if (!slider.current) return;
      // A screen reader would read out every frame while it plays. It speaks at each new value, also with the same words.
      if (!playing) slider.current.value = String(whole);
      slider.current.setAttribute("aria-valuetext", playing ? "Playing" : `Frame ${whole} of ${end}`);
    };
    if (subscribe) return subscribe(show);
    show(at);
  }, [subscribe, playing, first, last, end, at]);

  const box = "rounded-[3px] bg-field px-1.5 leading-5 tabular-nums";
  return (
    <div className={`shrink-0 border-t border-gap bg-panel text-xs whitespace-nowrap select-none ${hidden ? "invisible" : ""}`}>
      <div className="grid h-[30px] grid-cols-[1fr_auto_1fr] items-center gap-3 px-2">
        <p aria-hidden className="flex min-w-0 items-center gap-2.5 overflow-hidden py-1 pl-0.5">
          {picture && (
            <>
              <span className="font-semibold">{graph ? "Graph Editor" : "Timeline"}</span>
              {(graph ? ["View", "Select", "Marker", "Channel", "Key"] : ["View", "Marker"]).map((menu) => (
                <span key={menu} className={`px-0.5 text-muted ${ring((menu === "View" && point.includes("view")) || (menu === "Marker" && point.includes("marker")))}`}>
                  {menu}
                </span>
              ))}
            </>
          )}
        </p>
        {player ? (
          <button type="button" onClick={player.playing ? player.pause : player.play} aria-label={player.playing ? "Pause the animation" : "Play the animation"} className="grid h-7 w-12 place-items-center rounded-sm text-fg hover:bg-field focus-visible:-outline-offset-2">
            {player.playing ? <Icon.Pause aria-hidden /> : <Icon.Play aria-hidden />}
          </button>
        ) : (
          <span className="grid h-7 w-12 place-items-center text-fg/30">{shown && <Icon.Play aria-hidden />}</span>
        )}
        {picture && !graph && (
          <p aria-hidden className="flex items-center justify-end gap-2">
            <span ref={field} className={`min-w-9 text-center ${box} ${ring(point.includes("frame"))}`}>
              {first}
            </span>
            <span className={`${box} ${ring(point.includes("start"))}`}>Start {picture.start}</span>
            <span className={`${box} ${ring(point.includes("end"))}`}>End {picture.end}</span>
          </p>
        )}
      </div>
      <div className="flex" style={{ height: NUMBERS + height }}>
        {rows.length > 0 && (
          <ul aria-hidden className="w-44 shrink-0 overflow-hidden border-r border-gap bg-card" style={{ paddingTop: graph ? 4 : NUMBERS + 4 }}>
            {rows.map((row) => (
              <Channel key={row.name} row={row} height={line} eye={graph} />
            ))}
          </ul>
        )}
        <div ref={strip} className="relative min-w-0 flex-1 overflow-clip bg-head has-focus-visible:outline-2 has-focus-visible:-outline-offset-2 has-focus-visible:outline-accent-text">
          {shown && <p className="sr-only">{timelineInWords(shown, graph)}</p>}
          <div className="absolute inset-x-0 top-0 bg-card" style={{ height: NUMBERS }} />
          {shown &&
            frameNumbers(first, last).map((frame) => (
              <span key={frame} aria-hidden className="absolute inset-y-0 w-px bg-white/10" style={{ left: across(part(frame)) }}>
                <span className="absolute top-1 -translate-x-1/2 bg-card px-0.5 leading-none text-muted tabular-nums">{frame}</span>
              </span>
            ))}
          {!graph && shown && shown.end! < last && <span className="absolute inset-y-0 right-0 border-l border-black/60 bg-black/35" style={{ left: across(part(shown.end!)) }} />}
          <div aria-hidden className="absolute inset-x-0 bottom-0" style={{ top: NUMBERS }}>
            {graph ? (
              curves.length > 0 && <Graph curves={curves} part={part} selected={picture?.selected} point={point} />
            ) : rows.length > 0 ? (
              rows.map((row, i) => <Line key={row.name} row={row} top={4 + i * LINE} part={part} />)
            ) : (
              shown && <Line row={shown} top={4} part={part} point={point} />
            )}
            {picture?.markers?.map(({ frame, name }) => (
              <span key={name} data-marker={frame} className="absolute bottom-0 flex items-center gap-1 leading-none" style={{ left: across(part(frame)), height: MARKERS }}>
                <span className="-ml-[5px] border-x-[5px] border-b-[8px] border-x-transparent border-b-fg" />
                {name}
              </span>
            ))}
          </div>
          {shown && (!graph || clip) && (
            <span aria-hidden className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-accent" style={{ left: across("var(--at, 0)") }}>
              <span ref={number} className={`absolute top-0.5 left-1/2 min-w-6 -translate-x-1/2 rounded-[3px] bg-accent px-1 text-center leading-[18px] font-semibold text-white tabular-nums ${ring(point.includes("playhead"))}`}>
                {first}
              </span>
            </span>
          )}
          {/* The browser's own slider lies over the drawing and does the work. Half its thumb is 8 px, so its ends lie on those of the frames. */}
          {player && (
            <input
              ref={slider}
              type="range"
              min={first}
              max={last}
              step={1}
              defaultValue={first}
              aria-label="Frame"
              // A key and a press count from the frame on show.
              onPointerDown={(e) => {
                e.currentTarget.value = String(now.current);
              }}
              onKeyDown={(e) => {
                e.currentTarget.value = String(now.current);
              }}
              onChange={(e) => player.seek(Math.min(end, Number(e.currentTarget.value)))}
              className="absolute inset-y-0 right-2.5 left-2.5 m-0 h-full w-[calc(100%-1.25rem)] cursor-ew-resize opacity-0 [touch-action:pan-y]"
            />
          )}
        </div>
      </div>
    </div>
  );
}
