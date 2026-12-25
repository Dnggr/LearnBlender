import type { Build } from "./build";

/**
 * What a face looks like: a material of Blender, as far as the viewer can draw one. `paint_of` in
 * solutions/common.py reads it from the node tree, so nobody types these values.
 */
export interface Paint {
  /** Base Color, as the Hex code of Blender's color picker */
  color: string;
  /** 0 to 1, as on Principled BSDF */
  metallic: number;
  roughness: number;
}

/** The name in a shape's paints for every face whose group has no paint of its own. */
export const EVERY_FACE = "*";

const isObject = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
const isShare = (value: unknown) => typeof value === "number" && value >= 0 && value <= 1;
const KEYS = ["color", "metallic", "roughness"];

/** Why a value is no paint the viewer can draw, or null. `validateBuild` in scripts/sync-lessons.mjs has the same rules. */
export function paintProblem(value: unknown): string | null {
  if (!isObject(value)) return "is not a paint";
  const unknown = Object.keys(value).filter((key) => !KEYS.includes(key));
  if (unknown.length > 0) return `has ${unknown.join(", ")}, which the viewer can't draw`;
  if (typeof value.color !== "string" || !/^#[0-9A-F]{6}$/.test(value.color)) return "needs a color such as #7A7D82";
  for (const key of ["metallic", "roughness"]) if (!isShare(value[key])) return `needs ${key} from 0 to 1`;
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

/** How many numbers `paintNumbers` gives. */
export const PAINT_SIZE = 6;
const PLAIN = [0, 0, 0, 0, 0, 0];

/**
 * A paint as the numbers the shader takes for each corner of a face: the color as amounts of light, Metallic,
 * Roughness, and 1 for a paint or 0 for the plain grey.
 */
export const paintNumbers = (paint: Paint | null): number[] => (paint ? [...linearOf(paint.color), paint.metallic, paint.roughness, 1] : PLAIN);
