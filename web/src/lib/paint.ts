import type { Build } from "./build";

/** A stop of a Color Ramp: where it is on the strip, 0 to 1, and its color as a Hex code. */
export type Stop = [number, string];

/**
 * What a face looks like: a material of Blender, as far as the viewer can draw one. `paint_of` in
 * solutions/common.py reads it from the node tree, so nobody types these values.
 *
 * It has either `color`, which is Base Color, or `pattern`, a texture that is wired to Base Color, or `image`, a picture
 * that is wired to it.
 */
export interface Paint {
  /** Base Color, as the Hex code of Blender's color picker */
  color?: string;
  /** a Noise Texture or a Wave Texture, with every setting that is not named here as on a new node */
  pattern?: "noise" | "wave";
  /** an Image Texture: the name of one of the build's `images`, and of the one of its `uvs` that it lies on */
  image?: string;
  uv?: string;
  /** a Normal Map: the name of the picture in `images` that tilts the light, on the same `uv`. Only with a color or an image */
  normals?: string;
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

/**
 * A picture for the faces of a model, small enough to be in the build itself. Square, with a list of at most 256 colors
 * and one byte for each pixel: the number of its color. The rows go from the bottom up, as in Blender and as V does.
 */
export interface Picture {
  /** pixels along each side */
  size: number;
  /** as Hex codes */
  colors: string[];
  /** the bytes in base64 */
  pixels?: string;
  /** in place of `pixels`: two bytes for each run of one color, its number and its length less 1. A drawing is short that way */
  runs?: string;
  /** with `runs`: an earlier picture of the build. The number after the last color says that it shows through */
  over?: string;
}

/** The name in a shape's paints for every face whose group has no paint of its own. */
export const EVERY_FACE = "*";

const isObject = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);
const isShare = (value: unknown): value is number => typeof value === "number" && value >= 0 && value <= 1;
const isHex = (value: unknown): value is string => typeof value === "string" && /^#[0-9A-F]{6}$/.test(value);
const AXES = ["x", "y", "z"];
const FINISH = ["metallic", "roughness"];
const KEYS: Record<string, string[]> = {
  color: ["color", "normals", "uv", ...FINISH],
  noise: ["pattern", "scale", "box", "ramp", ...FINISH],
  wave: ["pattern", "scale", "box", "ramp", "distortion", "along", ...FINISH],
  image: ["image", "uv", "normals", ...FINISH],
};

/** The bytes of base64 text, or null when it is not that. */
function bytesOf(text: unknown): Uint8Array | null {
  if (typeof text !== "string") return null;
  try {
    return Uint8Array.from(atob(text), (letter) => letter.charCodeAt(0));
  } catch {
    return null;
  }
}

/** The number of the color of each pixel, or null when the picture has no such list. */
function pixelsOf({ size, pixels, runs }: Pick<Picture, "size" | "pixels" | "runs">): Uint8Array | null {
  if (runs === undefined) return bytesOf(pixels);
  const pairs = bytesOf(runs);
  if (!pairs || pairs.length % 2 !== 0 || pairs.reduce((sum, byte, i) => sum + (i % 2 ? byte + 1 : 0), 0) !== size ** 2) return null;
  const bytes = new Uint8Array(size ** 2);
  for (let i = 0, at = 0; i < pairs.length; i += 2) bytes.fill(pairs[i], at, (at += pairs[i + 1] + 1));
  return bytes;
}

/** Why a value is no picture the viewer can draw, or null. `imageProblem` in scripts/sync-lessons.mjs has the same rules. */
export function imageProblem(value: unknown): string | null {
  if (!isObject(value)) return "is not a picture";
  const unknown = Object.keys(value).filter((key) => !["size", "colors", "pixels", "runs", ...("runs" in value ? ["over"] : [])].includes(key));
  if (unknown.length > 0) return `has ${unknown.join(", ")}, which the viewer can't draw`;
  const { size, colors, over } = value;
  if (!Number.isInteger(size) || (size as number) < 1) return "needs a size in pixels";
  if (!Array.isArray(colors) || colors.length < 1 || colors.length > 256 || !colors.every(isHex)) return "needs 1 to 256 colors such as #7A7D82";
  if (("pixels" in value) === ("runs" in value)) return "needs either pixels or runs";
  if (over !== undefined && typeof over !== "string") return "needs over: the name of an earlier image";
  const bytes = pixelsOf(value as unknown as Picture);
  const known = colors.length + (over === undefined ? 0 : 1);
  if (!bytes || bytes.length !== (size as number) ** 2 || bytes.some((color) => color >= known)) {
    return "runs" in value ? "needs runs: two bytes in base64 for each one, the number of its color and its length less 1" : "needs pixels: a byte in base64 for each one, with the number of its color";
  }
  return null;
}

/** Why a value is no paint the viewer can draw, or null. `paintProblem` in scripts/sync-lessons.mjs has the same rules. */
export function paintProblem(value: unknown): string | null {
  if (!isObject(value)) return "is not a paint";
  const { pattern, ramp, box } = value;
  const kind = "image" in value ? "image" : ((pattern ?? "color") as string);
  if (pattern !== undefined && pattern !== "noise" && pattern !== "wave") return `has the pattern ${JSON.stringify(pattern)}, which the viewer can't draw`;
  const unknown = Object.keys(value).filter((key) => !KEYS[kind].includes(key));
  if (unknown.length > 0) return `has ${unknown.join(", ")}, which the viewer can't draw${kind === "color" ? "" : ` for ${kind}`}`;
  for (const key of FINISH) if (!isShare(value[key])) return `needs ${key} from 0 to 1`;
  if ("normals" in value && (typeof value.normals !== "string" || value.normals === "")) return "needs normals: the name of one of the images";
  if (kind === "color" && "normals" in value !== "uv" in value) return "needs normals and uv together: a picture and the UV map it lies on";
  if (kind === "image") {
    const missing = ["image", "uv"].find((key) => typeof value[key] !== "string" || value[key] === "");
    return missing ? `needs ${missing}: the name of ${missing === "image" ? "one of the images" : "the UV map it lies on"}` : null;
  }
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

/** The paint of every face in a shape. Null is the viewer's plain gray, as for a model without a material. */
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

/** Whether any paint of a build is a noise or a wave. */
export const hasPatterns = (build: Build | null): boolean =>
  Object.values(build?.paints ?? {}).some((paints) => Object.values(paints).some(({ pattern }) => pattern !== undefined));

/** What the shader does with a paint. The numbers are the ones it compares with. */
export const KIND = { gray: 0, color: 1, noise: 2, noiseRamp: 3, waveRamp: 4, image: 5 };
/** A wave without a Color Ramp shows its values as they are, from black to white. */
const BLACK_TO_WHITE: Stop[] = [[0, "#000000"], [1, "#FFFFFF"]];

const kindOf = (paint: Paint | null) =>
  !paint ? KIND.gray : paint.image !== undefined ? KIND.image : paint.pattern === "wave" ? KIND.waveRamp : paint.pattern === "noise" ? (paint.ramp ? KIND.noiseRamp : KIND.noise) : KIND.color;

/** How many numbers `paintNumbers` gives. */
export const PAINT_SIZE = 14;

/**
 * A paint as the numbers the shader takes for each corner of a face:
 * the first color as amounts of light and Metallic, the second color and Roughness,
 * then the kind, Scale and the places of the two stops, then Distortion and the axis of a wave.
 * A paint with a normal map has the place of that picture in `imageLayers`, plus 1, instead of the axis.
 * A paint with one color has it twice. One with an image has no color of its own, and `layer` in place of Scale: the
 * place of its picture in `imageLayers`.
 */
export function paintNumbers(paint: Paint | null, layer = 0, normals = -1): number[] {
  if (!paint) return Array(PAINT_SIZE).fill(0);
  const [first, second] = paint.color ? [[0, paint.color], [1, paint.color]] as Stop[] : (paint.ramp ?? BLACK_TO_WHITE);
  return [
    ...linearOf(first[1]), paint.metallic,
    ...linearOf(second[1]), paint.roughness,
    kindOf(paint), paint.image !== undefined ? layer : (paint.scale ?? 0), first[0], second[0],
    paint.distortion ?? 0, paint.normals !== undefined ? normals + 1 : AXES.indexOf(paint.along ?? "x"),
  ];
}

/**
 * Whether one paint can turn into the other by changing its numbers: the color, a stop that moves, a pattern that
 * gets larger, a picture that lies on another UV map. That is what the learner sees in Blender while dragging a value. Two paints that are not alike
 * can only fade into each other.
 */
export function alike(a: Paint | null, b: Paint | null): boolean {
  if (!a || !b) return a === b;
  return kindOf(a) === kindOf(b) && a.along === b.along && a.image === b.image && a.normals === b.normals && (a.box ?? []).join() === (b.box ?? []).join();
}

/** The numbers part way from one list to another of the same length. */
export const mixNumbers = (a: number[], b: number[], mix: number): number[] => a.map((value, i) => value + (b[i] - value) * mix);

/** Where a point of the model is in a paint's pattern: 0 to 1 across its box, as Blender's Generated coordinates. */
export function placeIn(paint: Paint | null, x: number, y: number, z: number): [number, number, number] {
  const box = paint?.box;
  return box ? [(x - box[0]) / box[3], (y - box[1]) / box[4], (z - box[2]) / box[5]] : [0, 0, 0];
}

/** Where a corner of a face is on the picture of a paint: U and V, and a zero to fill the place of a pattern. */
export function uvAt(build: Build, paint: Paint, face: number, vertex: number): [number, number, number] {
  const corner = build.faces[face].indexOf(vertex);
  const map = build.uvs![paint.uv!][face];
  return [map[2 * corner], map[2 * corner + 1], 0];
}

/** Every picture of a build as red, green, blue and an alpha of 255 for each pixel, one picture after the other. */
export function imageLayers(images: Build["images"]): { size: number; count: number; data: Uint8Array } | null {
  const pictures = Object.values(images ?? {});
  if (pictures.length === 0) return null;
  const { size } = pictures[0];
  const layer = size * size * 4;
  const data = new Uint8Array(pictures.length * layer);
  const names = Object.keys(images!);
  let at = 0;
  for (const picture of pictures) {
    if (picture.over !== undefined) data.copyWithin(at, names.indexOf(picture.over) * layer, (names.indexOf(picture.over) + 1) * layer);
    const channels = picture.colors.map((code) => [1, 3, 5].map((start) => parseInt(code.slice(start, start + 2), 16)));
    for (const color of pixelsOf(picture)!) {
      if (color < channels.length) data.set([...channels[color], 255], at);
      at += 4;
    }
  }
  return { size, count: pictures.length, data };
}
