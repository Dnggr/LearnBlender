/** An animation of a lesson, as Blender plays it: over and over, from its first frame to its last. */
export interface Clip {
  /** The shapes on the way, each with its frame, in order. Between two of them the viewer blends. */
  frames: [number, string][];
  /**
   * The last frame that plays, when it is not the last of `frames`: a clip that ends as it began has the same picture
   * in both, so its End is one frame earlier, as in Blender.
   */
  end?: number;
  /** The frames with a keyframe, for the Timeline. */
  keys: number[];
  /** What the Graph Editor shows, when the lesson needs it. */
  curves?: Curve[];
}

/** One curve of the Graph Editor: a value over the frames. */
export interface Curve {
  /** the name of the channel, such as "Z Location" */
  label: string;
  /** the axis, which gives the color */
  axis: "x" | "y" | "z";
  /** the line, as frame and value, close enough together to look round */
  points: [number, number][];
  /** the keyframes on it. The other two places are the ends of its handles */
  keys: { at: [number, number]; left?: [number, number]; right?: [number, number] }[];
}

/** Frames in a second: what Blender has in a new file. */
export const FPS = 24;

export const firstFrame = (clip: Clip): number => clip.frames[0][0];
export const lastFrame = (clip: Clip): number => clip.frames[clip.frames.length - 1][0];
/** The last frame that plays. */
export const endFrame = (clip: Clip): number => clip.end ?? lastFrame(clip);

/** The frame after playing for some seconds from a frame. The last frame shows as long as any other, and then the first one comes. */
export function frameAfter(clip: Clip, from: number, seconds: number): number {
  const [first, count] = [firstFrame(clip), endFrame(clip) - firstFrame(clip) + 1];
  return first + ((((from - first + seconds * FPS) % count) + count) % count);
}

/** The two shapes that a frame lies between, and how far it is from the first to the second. */
export function shapesAt(clip: Clip, frame: number): { from: string; to: string; mix: number } {
  const { frames } = clip;
  const next = frames.findIndex(([at]) => at > frame);
  if (next < 0) return { from: frames[frames.length - 1][1], to: frames[frames.length - 1][1], mix: 0 };
  if (next === 0) return { from: frames[0][1], to: frames[0][1], mix: 0 };
  const [[start, from], [end, to]] = [frames[next - 1], frames[next]];
  return { from, to, mix: (frame - start) / (end - start) };
}

/** The numbers under a Timeline: every 5, 10, 20 or 50 frames, so that there are not more than `most`. */
export function frameNumbers(clip: Clip, most = 10): number[] {
  const [first, last] = [firstFrame(clip), lastFrame(clip)];
  const step = [1, 2, 5, 10, 20, 50, 100].find((by) => (last - first) / by <= most) ?? 200;
  const numbers = [];
  for (let at = Math.ceil(first / step) * step; at <= last; at += step) numbers.push(at);
  return numbers;
}

/** The lowest and the highest value that the curves and their handles reach, with a little room. */
export function valueRange(curves: Curve[]): [number, number] {
  const values = curves.flatMap(({ points, keys }) => [...points.map(([, value]) => value), ...keys.flatMap(({ at, left, right }) => [at, left, right].flatMap((place) => (place ? [place[1]] : [])))]);
  const [low, high] = [Math.min(...values), Math.max(...values)];
  const room = (high - low || 1) * 0.12;
  return [low - room, high + room];
}

/** The round values to write beside a graph: 4 at most. */
export function valueNumbers([low, high]: [number, number]): number[] {
  const rough = (high - low) / 4;
  const size = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((by) => by * size).find((by) => by >= rough)!;
  const numbers = [];
  for (let at = Math.ceil(low / step); at * step <= high; at++) numbers.push(+(at * step).toFixed(6));
  return numbers;
}

const isPlace = (value: unknown): value is [number, number] => Array.isArray(value) && value.length === 2 && value.every(Number.isFinite);

/** Why a value is no clip that the viewer can play, or null. `clipProblem` in scripts/sync-lessons.mjs has the same rules. */
export function clipProblem(clip: unknown, shapes: object): string | null {
  const { frames, end, keys, curves } = (clip ?? {}) as Partial<Clip>;
  if (!Array.isArray(frames) || frames.length < 2) return "needs frames, with 2 shapes or more";
  let before = -Infinity;
  for (const entry of frames as unknown[]) {
    if (!Array.isArray(entry) || entry.length !== 2 || !Number.isInteger(entry[0]) || entry[0] <= before) return "needs whole frames in order, each with a shape";
    if (typeof entry[1] !== "string" || !Object.hasOwn(shapes, entry[1])) return `names ${JSON.stringify(entry[1])}, which is not a shape`;
    before = entry[0];
  }
  const inside = (frame: unknown) => Number.isFinite(frame) && (frame as number) >= frames[0][0] && (frame as number) <= before;
  if (end !== undefined && !(Number.isInteger(end) && end > frames[0][0] && end < before)) return "needs an end before its last frame, or none";
  if (!Array.isArray(keys) || keys.length === 0 || !keys.every(inside)) return "needs keys, each a frame of the clip";
  if (curves === undefined) return null;
  if (!Array.isArray(curves) || curves.length === 0) return "has curves that are not a list";
  for (const curve of curves as unknown[]) {
    const { label, axis, points, keys: marks } = (curve ?? {}) as Partial<Curve>;
    if (typeof label !== "string" || !label || !["x", "y", "z"].includes(axis as string)) return "has a curve without a label or an axis";
    if (!Array.isArray(points) || points.length < 2 || !points.every(isPlace)) return `has the curve "${label}" without points`;
    if (!Array.isArray(marks) || !marks.every((mark) => [mark?.at, mark?.left ?? [0, 0], mark?.right ?? [0, 0]].every(isPlace))) return `has the curve "${label}" with a keyframe that has no place`;
  }
  return null;
}
