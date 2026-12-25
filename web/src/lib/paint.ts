import type { Build } from "./build";

/** A stop of a Color Ramp: where it is on the strip, 0 to 1, and its color as a Hex code. */
export type Stop = [number, string];

/**
 * What a face looks like: a material of Blender, as far as the viewer can draw one. `paint_of` in
 * solutions/common.py reads it from the node tree, so nobody types these values.
 *
 * It has either `color`, which is Base Color, or `pattern`, a texture that is wired to Base Color.
 */
export interface Paint {
  /** Base Color, as the Hex code of Blender's color picker */
  color?: string;
  /** a Noise Texture or a Wave Texture, with every setting that is not named here as on a new node */
  pattern?: "noise" | "wave";
  /** Scale on the texture node */
  scale?: number;
  /** where the pattern lies: the lowest corner of the object's bounding box and its size, in Blender coordinates */
  box?: number[];
  /** the two stops of a Color Ramp between the texture and Base Color. Without it, the colors are the texture's own */
  ramp?: Stop[];
  /** of a wave: Distortion, and the direction of its bands */
  distortion?: number;
  along?: "x" | "y" | "z";
  /** 0 to 1, as on Principled BSDF */
  metallic: number;
  roughness: number;
}

/** The name in a shape's paints for every face whose group has no paint of its own. */
export const EVERY_FACE = "*";

const isObject = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
const isShare = (value: unknown): value is number => typeof value === "number" && value >= 0 && value <= 1;
const isHex = (value: unknown): value is string => typeof value === "string" && /^#[0-9A-F]{6}$/.test(value);
const AXES = ["x", "y", "z"];
const FINISH = ["metallic", "roughness"];
const KEYS: Record<string, string[]> = {
  color: ["color", ...FINISH],
  noise: ["pattern", "scale", "box", "ramp", ...FINISH],
  wave: ["pattern", "scale", "box", "ramp", "distortion", "along", ...FINISH],
};

/** Why a value is no paint the viewer can draw, or null. `paintProblem` in scripts/sync-lessons.mjs has the same rules. */
export function paintProblem(value: unknown): string | null {
  if (!isObject(value)) return "is not a paint";
  const { pattern, ramp, box } = value;
  if (pattern !== undefined && pattern !== "noise" && pattern !== "wave") return `has the pattern ${JSON.stringify(pattern)}, which the viewer can't draw`;
  const unknown = Object.keys(value).filter((key) => !KEYS[pattern ?? "color"].includes(key));
  if (unknown.length > 0) return `has ${unknown.join(", ")}, which the viewer can't draw${pattern ? ` for ${pattern}` : ""}`;
  for (const key of FINISH) if (!isShare(value[key])) return `needs ${key} from 0 to 1`;
  if (pattern === undefined) return isHex(value.color) ? null : "needs a color such as #7A7D82";
  if (!Number.isFinite(value.scale)) return "needs a scale";
  if (!Array.isArray(box) || box.length !== 6 || !box.every(Number.isFinite) || !box.slice(3).every((size) => size > 0)) {
    return "needs a box: the lowest corner and the size of what the pattern lies on";
  }
  if (ramp !== undefined) {
    const isStop = (stop: unknown) => Array.isArray(stop) && stop.length === 2 && isShare(stop[0]) && isHex(stop[1]);
    if (!Array.isArray(ramp) || ramp.length !== 2 || !ramp.every(isStop) || ramp[0][0] > ramp[1][0]) {
      return "needs a ramp of 2 stops from left to right, each a place from 0 to 1 and a color such as #7A7D82";
    }
  }
  if (pattern === "wave") {
    if (!Number.isFinite(value.distortion)) return "needs a distortion";
    if (!AXES.includes(value.along as string)) return "needs along: x, y or z";
  }
  return null;
}

/** A Hex code as the three numbers Blender keeps for it, which are the amounts of light. */
export function linearOf(code: string): [number, number, number] {
  const channel = (start: number) => {
    const value = parseInt(code.slice(start, start + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  };
  return [channel(1), channel(3), channel(5)];
}

/** The paint of every face in a shape. Null is the viewer's plain grey, as for a model without a material. */
export function facePaints(build: Build, shape: string): (Paint | null)[] {
  const paints: (Paint | null)[] = build.faces.map(() => null);
  const coats = build.paints && Object.hasOwn(build.paints, shape) ? build.paints[shape] : null;
  if (!coats) return paints;
  if (Object.hasOwn(coats, EVERY_FACE)) paints.fill(coats[EVERY_FACE]);
  for (const [group, paint] of Object.entries(coats)) {
    if (group !== EVERY_FACE) for (const face of build.groups[group]) paints[face] = paint;
  }
  return paints;
}

/** What the shader does with a paint. The numbers are the ones it compares with. */
export const KIND = { grey: 0, color: 1, noise: 2, noiseRamp: 3, waveRamp: 4 };
/** A wave without a Color Ramp shows its values as they are, from black to white. */
const BLACK_TO_WHITE: Stop[] = [[0, "#000000"], [1, "#FFFFFF"]];

const kindOf = (paint: Paint | null) =>
  !paint ? KIND.grey : paint.pattern === "wave" ? KIND.waveRamp : paint.pattern === "noise" ? (paint.ramp ? KIND.noiseRamp : KIND.noise) : KIND.color;

/** How many numbers `paintNumbers` gives. */
export const PAINT_SIZE = 14;

/**
 * A paint as the numbers the shader takes for each corner of a face:
 * the first color as amounts of light and Metallic, the second color and Roughness,
 * then the kind, Scale and the places of the two stops, then Distortion and the axis of a wave.
 * A paint with one color has it twice.
 */
export function paintNumbers(paint: Paint | null): number[] {
  if (!paint) return Array(PAINT_SIZE).fill(0);
  const [first, second] = paint.color ? [[0, paint.color], [1, paint.color]] as Stop[] : (paint.ramp ?? BLACK_TO_WHITE);
  return [
    ...linearOf(first[1]), paint.metallic,
    ...linearOf(second[1]), paint.roughness,
    kindOf(paint), paint.scale ?? 0, first[0], second[0],
    paint.distortion ?? 0, AXES.indexOf(paint.along ?? "x"),
  ];
}

/**
 * Whether one paint can turn into the other by changing its numbers: the color, a stop that moves, a pattern that
 * gets larger. That is what the learner sees in Blender while dragging a value. Two paints that are not alike
 * can only fade into each other.
 */
export function alike(a: Paint | null, b: Paint | null): boolean {
  if (!a || !b) return a === b;
  return kindOf(a) === kindOf(b) && a.along === b.along && (a.box ?? []).join() === (b.box ?? []).join();
}

/** The numbers part way from one list to another of the same length. */
export const mixNumbers = (a: number[], b: number[], mix: number): number[] => a.map((value, i) => value + (b[i] - value) * mix);

/** Where a point of the model is in a paint's pattern: 0 to 1 across its box, as Blender's Generated coordinates. */
export function placeIn(paint: Paint | null, x: number, y: number, z: number): [number, number, number] {
  const box = paint?.box;
  return box ? [(x - box[0]) / box[3], (y - box[1]) / box[4], (z - box[2]) / box[5]] : [0, 0, 0];
}
