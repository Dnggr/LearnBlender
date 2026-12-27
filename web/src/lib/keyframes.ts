import { endFrame, firstFrame, lastFrame, type Clip } from "./clip";
import type { ChannelRow, Lesson, TimelinePicture } from "./lessons";
import { USED } from "./spoken";

// The sizes of the drawn Timeline, in pixels.
/** The line with the frame numbers. */
export const NUMBERS = 22;
export const LINE = 18;
/** The line at the bottom with the markers of the scene. */
export const MARKERS = 18;
/** The Graph Editor has more lines, and nothing in them but names. */
export const GRAPH_LINE = 16;
const LEAST_GRAPH = 128;
/** The End of a new file. No step plays that long, so the others would have all their keyframes in one corner. */
const NEW_FILE_END = 250;

/** What all the pictures of a lesson have in common, so that nothing jumps from step to step. */
export interface Layout {
  first: number;
  last: number;
  /** how high the part under the frame numbers is, in pixels */
  height: number;
}

/** Null for a lesson that never shows the Timeline. */
export function layoutOf(lesson: Lesson): Layout | null {
  const steps = lesson.steps.filter((step) => step.timeline);
  if (steps.length === 0) return null;
  const frames = steps.flatMap(({ timeline }) => [timeline!.start ?? [], timeline!.end === NEW_FILE_END ? [] : (timeline!.end ?? []), timeline!.keys].flat());
  const height = Math.max(...steps.map(({ timeline, graph }) => (graph ? Math.max(LEAST_GRAPH, timeline!.rows!.length * GRAPH_LINE - NUMBERS) : (timeline!.rows?.length ?? 1) * LINE) + 8));
  const marked = steps.some(({ timeline }) => timeline!.markers);
  return { first: Math.min(...frames), last: Math.max(...frames), height: height + (marked ? MARKERS : 0) };
}

/** The first and the last frame that a picture has room for: those of the lesson, and more or fewer only where these don't fit. */
export function spanOf(layout: Layout | null, picture: TimelinePicture | undefined, clip: Clip | null): [number, number] {
  if (picture?.end === NEW_FILE_END) return [picture.start!, NEW_FILE_END];
  if (picture && layout) return [layout.first, layout.last];
  return clip ? [firstFrame(clip), lastFrame(clip)] : [layout?.first ?? 1, layout?.last ?? NEW_FILE_END];
}

/** A clip that no step stands for has no more than its keyframes. */
export const pictureOf = (clip: Clip): TimelinePicture => ({ start: firstFrame(clip), end: endFrame(clip), keys: clip.keys });

const POINTED = { start: "The field Start", end: "The field End", frame: "The field of the frame", playhead: "The playhead", view: "The menu View", marker: "The menu Marker" };

/** What the picture shows, in words. */
export function timelineInWords({ frame, start, end, keys, selected = [], holds = [], rows = [], markers = [], point = [] }: TimelinePicture, graph: boolean): string {
  const list = (frames: number[]) => (frames.length === 1 ? `frame ${frames[0]}` : `the frames ${frames.join(", ")}`);
  const line = (row: ChannelRow) => `${row.name}: ${[row.open === false && "closed", row.hidden && "hidden", row.lit && "selected", row.keys && list(row.keys), row.point && `its ${row.point} is ${USED}`].filter(Boolean).join(", ") || "open"}`;
  return [
    graph ? "Graph Editor" : `Timeline from ${start} to ${end}`,
    frame !== undefined && `The playhead is at ${frame}`,
    keys.length > 0 ? `Keyframes at ${list(keys)}` : "No keyframes",
    selected.length > 0 && `Selected: ${list(selected)}`,
    ...holds.map(([from, to]) => `Nothing moves from ${from} to ${to}`),
    ...rows.map(line),
    ...markers.map((marker) => `Marker ${marker.name} at ${marker.frame}`),
    ...point.map((what) => `${typeof what === "number" ? `The keyframe at ${what}` : POINTED[what]} is ${USED}`),
  ]
    .filter(Boolean)
    .join(". ")
    .concat(".");
}
