import { EVERY_FACE, imageProblem, paintProblem, type Paint, type Picture } from "./paint";
import { clipProblem, type Clip } from "./clip";
import type { Rig } from "./rig";
import { expandMoved } from "./moved";
import { turnsBetween, withTurns } from "./turns";

/**
 * A lesson's mesh, exported from Blender by its solution script as build.json.
 *
 * All shapes share the same vertices and faces, so one can be blended into another. A part that a shape
 * does not have yet is folded flat onto the place it grows from. Positions are Blender coordinates.
 */
export interface Build {
  v: 1;
  /** The vertex numbers around each face. */
  faces: number[][];
  /** Face numbers by group name. */
  groups: Record<string, number[]>;
  /** Edges by group name, each as the vertex numbers of its two ends. A name is used by one kind of group only. */
  edgeGroups?: Record<string, Edge[]>;
  /** Vertex numbers by group name. */
  vertexGroups?: Record<string, number[]>;
  /** The objects, when the model is several: each is a group of faces, or a name of `objectGroups`. See objects.ts. */
  objects?: string[];
  /** The groups of faces of each object that is more than one group, by the name of the object. */
  objectGroups?: Record<string, string[]>;
  /** x, y, z of every vertex in one flat list, by shape name. */
  shapes: Record<string, number[]>;
  /**
   * The groups of faces that a modifier makes, by the name of each shape in which one does. They are no mesh of
   * the learner's: Edit Mode shows them shaded, without lines or points, and nothing of them can be selected.
   */
  byModifier?: Record<string, string[]>;
  /**
   * The groups of faces that are the learner's mesh under a modifier that makes a whole new surface of it, as
   * Subdivision Surface does, by the name of each shape in which that is so. `byModifier` names the surface. The cage
   * is never filled: Edit Mode draws its lines and points over the surface, and Object Mode draws nothing of it.
   */
  cage?: Record<string, string[]>;
  /** Nothing hides the lines and points of the cage in Edit Mode, as with the points and handles of a curve in Blender. */
  cageInFront?: true;
  /** The groups of faces of the objects that show only their lines, as with Display As on Wire, by the name of each shape in which they do. */
  wire?: Record<string, string[]>;
  /** The shapes that are shaded smooth, as after Shade Smooth: the light blends from face to face. */
  smooth?: string[];
  /** The shapes with a dense mesh, as a sculpt has. They have lines only in Edit Mode, and no dashes or arrows lead to them. */
  clay?: string[];
  /** Groups of faces that are clay in every shape, under a light mesh that has its lines. */
  clayGroups?: string[];
  /** The bones, when the model has a rig. See rig.ts. */
  rig?: Rig;
  /** How much each vertex follows the selected bone, from 0 to 1, by the name of each shape that Weight Paint shows. */
  weights?: Record<string, number[]>;
  /**
   * What the faces look like, by the name of each shape that is not all gray, then by group of faces. `*` is
   * every face whose group is not named. A face without a paint is the plain gray. See paint.ts.
   */
  paints?: Record<string, Record<string, Paint>>;
  /** The pictures that a paint can name, all of one size. See paint.ts. */
  images?: Record<string, Picture>;
  /** UV maps by name: for each face U and V of its corners, in the order of `faces`. */
  uvs?: Record<string, number[][]>;
  /** The groups of edges that are marked as a seam, by the name of each shape that has any. Edit Mode shows them in red. */
  seams?: Record<string, string[]>;
  /**
   * The shapes that a blend passes through, in order: `between.closed.flat` on the way from `closed` to `flat`. The way
   * back passes through them too. Each corner goes straight from one shape to the next, so a part that turns needs some.
   */
  between?: Record<string, Record<string, string[]>>;
  /** The animations by name. See clip.ts. */
  clips?: Record<string, Clip>;
  /** Shapes of another scene than the rest, such as what the exercise asks for. The camera gives each of the two scenes its own room. */
  apart?: string[];
}

export type Edge = [number, number];
export type Positions = ArrayLike<number>;
/** A drawn edge and the numbers of the drawn faces that meet there. */
export interface EdgeSides {
  edge: Edge;
  faces: number[];
}

/** A place where drawn faces meet: one of the vertices that lie there, and the numbers of those faces. */
export interface Corner {
  vertex: number;
  faces: number[];
}
/** What there is to draw of a shape. */
export interface Surface {
  faces: number[];
  sides: EdgeSides[];
  corners: Corner[];
}

const MIN_FACE_AREA = 1e-8;
const MIN_EDGE_LENGTH = 1e-5;
const MIN_MOVE = 1e-4;

const isObject = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value);
const isIndex = (value: unknown, count: number) => Number.isInteger(value) && (value as number) >= 0 && (value as number) < count;

/** Checks a parsed build.json. `validateBuild` in scripts/sync-lessons.mjs checks the same rules before it is copied. */
export function parseBuild(file: unknown): Build {
  const fail = (problem: string): never => {
    throw new Error(`The model file is damaged: ${problem}`);
  };
  if (!isObject(file)) return fail("it is not an object");
  const value = expandMoved(file);
  if (typeof value === "string") return fail(value);
  const { v, faces, groups, shapes } = value;
  if (v !== 1) return fail(`its version is ${JSON.stringify(v)}, expected 1`);

  if (!isObject(shapes) || Object.keys(shapes).length === 0) return fail("it has no shapes");
  let length: number | null = null;
  for (const [name, positions] of Object.entries(shapes)) {
    if (!Array.isArray(positions) || positions.length === 0 || positions.length % 3 !== 0 || !positions.every(Number.isFinite)) {
      return fail(`shape "${name}" is not a list of points`);
    }
    length ??= positions.length;
    if (positions.length !== length) {
      return fail(`shape "${name}" has ${positions.length} numbers and another shape has ${length}`);
    }
  }

  const vertexCount = (length ?? 0) / 3;
  if (!Array.isArray(faces) || faces.length === 0) return fail("it has no faces");
  faces.forEach((face, i) => {
    if (!Array.isArray(face) || face.length < 3 || !face.every((vertex) => isIndex(vertex, vertexCount))) {
      fail(`face ${i} does not have 3 or more vertices that exist`);
    }
  });

  if (!isObject(groups)) return fail("it has no groups");
  for (const [name, group] of Object.entries(groups)) {
    if (!Array.isArray(group) || !group.every((face) => isIndex(face, faces.length))) {
      return fail(`group "${name}" is not a list of faces that exist`);
    }
  }

  // Two vertices have an edge when they are next to each other around a face.
  const edgeKey = ([a, b]: number[]) => (a < b ? `${a}-${b}` : `${b}-${a}`);
  const known = new Set((faces as number[][]).flatMap((face) => face.map((vertex, i) => edgeKey([vertex, face[(i + 1) % face.length]]))));
  const isEdge = (edge: unknown) =>
    Array.isArray(edge) && edge.length === 2 && edge.every((end) => isIndex(end, vertexCount)) && known.has(edgeKey(edge));
  const names = new Set(Object.keys(groups));
  for (const [key, isPart, parts] of [
    ["edgeGroups", isEdge, "edges of its faces"],
    ["vertexGroups", (vertex: unknown) => isIndex(vertex, vertexCount), "vertices that exist"],
  ] as const) {
    const named = value[key];
    if (named === undefined) continue;
    if (!isObject(named)) return fail(`its ${key} are not an object`);
    for (const [name, group] of Object.entries(named)) {
      if (!Array.isArray(group) || !group.every(isPart)) return fail(`group "${name}" is not a list of ${parts}`);
      if (key === "edgeGroups" && new Set(group.map(edgeKey)).size !== group.length) return fail(`group "${name}" has an edge more than once`);
      if (names.has(name)) return fail(`group "${name}" names more than one kind of part`);
      names.add(name);
    }
  }

  for (const key of ["byModifier", "cage", "wire"] as const) {
    const made = value[key];
    if (made === undefined) continue;
    if (!isObject(made)) return fail(`its ${key} is not an object`);
    for (const [shape, list] of Object.entries(made)) {
      if (!Object.hasOwn(shapes, shape)) return fail(`${key} names the shape "${shape}", which it does not have`);
      if (!Array.isArray(list) || list.length === 0) return fail(`${key} of "${shape}" is not a list of groups`);
      for (const name of list) {
        if (typeof name !== "string" || !Object.hasOwn(groups, name)) return fail(`${key} of "${shape}" names ${JSON.stringify(name)}, which is not a group of faces`);
      }
      // A cage is the mesh under what a modifier makes, so that shape has both, and no face is both.
      if (key === "cage") {
        const surface = isObject(value.byModifier) && Object.hasOwn(value.byModifier, shape) ? (value.byModifier[shape] as string[]) : [];
        if (surface.length === 0 || list.some((name) => surface.includes(name))) return fail(`cage of "${shape}" needs other groups in byModifier, for what the modifier makes of it`);
      }
    }
  }
  if (value.cageInFront !== undefined && (value.cageInFront !== true || value.cage === undefined)) return fail("its cageInFront is not true, or it has no cage");
  const { clayGroups } = value;
  if (clayGroups !== undefined) {
    if (!Array.isArray(clayGroups) || clayGroups.length === 0) return fail("its clayGroups is not a list of groups");
    for (const name of clayGroups) if (typeof name !== "string" || !Object.hasOwn(groups, name)) return fail(`clayGroups names ${JSON.stringify(name)}, which is not a group of faces`);
  }
  for (const list of ["smooth", "clay"] as const) {
    const named = value[list];
    if (named === undefined) continue;
    if (!Array.isArray(named) || named.length === 0 || new Set(named).size !== named.length) return fail(`its ${list} is not a list of different shapes`);
    for (const shape of named) if (typeof shape !== "string" || !Object.hasOwn(shapes, shape)) return fail(`${list} names the shape ${JSON.stringify(shape)}, which it does not have`);
  }
  const { objects, objectGroups = {} } = value;
  if (!isObject(objectGroups)) return fail("its object groups are not an object");
  if (objects !== undefined) {
    if (!Array.isArray(objects) || objects.length === 0 || new Set(objects).size !== objects.length) return fail("its objects are not a list of different names");
    for (const name of objects) if (typeof name !== "string" || !(Object.hasOwn(groups, name) || Object.hasOwn(objectGroups, name))) return fail(`object ${JSON.stringify(name)} is not a group of faces`);
  }
  if (value.objectGroups !== undefined && value.rig !== undefined) return fail("it has object groups and a rig");
  const taken = new Set((Array.isArray(objects) ? objects : []).filter((name) => Object.hasOwn(groups, name)));
  for (const [name, made] of Object.entries(objectGroups)) {
    if (!Array.isArray(objects) || !objects.includes(name) || Object.hasOwn(groups, name)) return fail(`its object groups name "${name}", which is a group itself or no object`);
    if (!Array.isArray(made) || made.length === 0) return fail(`object "${name}" has no list of groups`);
    for (const group of made) {
      if (typeof group !== "string" || !Object.hasOwn(groups, group)) return fail(`object "${name}" has the group ${JSON.stringify(group)}, which it does not have`);
      if (taken.has(group)) return fail(`the group "${group}" is in more than one object`);
      taken.add(group);
    }
  }
  const { rig, weights } = value;
  if (rig !== undefined) {
    if (!isObject(rig) || rig.object === rig.body || [rig.object, rig.body].some((name) => typeof name !== "string" || Object.hasOwn(groups, name))) return fail("its rig and its body have no names of their own");
    if (!Array.isArray(rig.bones) || rig.bones.length === 0) return fail("its rig has no list of bones");
    for (const name of rig.bones) if (typeof name !== "string" || !Object.hasOwn(groups, name)) return fail(`the bone ${JSON.stringify(name)} is not a group of faces`);
    const { bones, roots, rootsIn = {} } = rig;
    const areBalls = (own: unknown) => isObject(own) && Object.entries(own).every((pair) => [...pair, `${pair[0]}_tip`].every((name) => bones.includes(name)));
    if (!areBalls(roots)) return fail("its rig does not say which ball is at the root of each bone");
    if (!isObject(rootsIn) || !Object.entries(rootsIn).every(([shape, own]) => Object.hasOwn(shapes, shape) && areBalls(own))) return fail("the balls of its rig are not those of its shapes");
  }
  if (weights !== undefined) {
    if (!isObject(weights)) return fail("its weights are not an object");
    for (const [shape, list] of Object.entries(weights)) {
      if (!Object.hasOwn(shapes, shape)) return fail(`weights names the shape "${shape}", which it does not have`);
      if (!Array.isArray(list) || list.length !== vertexCount || !list.every((weight) => typeof weight === "number" && weight >= 0 && weight <= 1)) return fail(`weights of "${shape}" is not a number from 0 to 1 for each vertex`);
    }
  }
  const { images, uvs, paints } = value;
  if (images !== undefined) {
    if (!isObject(images)) return fail("its images are not an object");
    const names = Object.keys(images);
    for (const [name, image] of Object.entries(images)) {
      const problem = imageProblem(image);
      if (problem) return fail(`the image "${name}" ${problem}`);
      const { over } = image as Picture;
      if (over !== undefined && !names.slice(0, names.indexOf(name)).includes(over)) return fail(`the image "${name}" lies over "${over}", which is no earlier image`);
    }
    if (new Set(Object.values(images).map((image) => (image as Picture).size)).size > 1) return fail("its images are not all of the same size");
  }
  if (uvs !== undefined) {
    if (!isObject(uvs)) return fail("its uvs are not an object");
    for (const [name, map] of Object.entries(uvs)) {
      const fits = Array.isArray(map) && map.length === faces.length && map.every((places, i) => Array.isArray(places) && places.length === 2 * faces[i].length && places.every(Number.isFinite));
      if (!fits) return fail(`the UV map "${name}" does not have a U and a V for each corner of each face`);
    }
  }
  if (paints !== undefined) {
    if (!isObject(paints)) return fail("its paints are not an object");
    for (const [shape, coats] of Object.entries(paints)) {
      if (!Object.hasOwn(shapes, shape)) return fail(`paints names the shape "${shape}", which it does not have`);
      if (!isObject(coats) || Object.keys(coats).length === 0) return fail(`paints of "${shape}" is not a paint for each group`);
      for (const [name, paint] of Object.entries(coats)) {
        if (name !== EVERY_FACE && !Object.hasOwn(groups, name)) return fail(`paints of "${shape}" names "${name}", which is not a group of faces`);
        const problem = paintProblem(paint);
        if (problem) return fail(`the paint of "${name}" in "${shape}" ${problem}`);
        for (const [key, known] of [["image", images], ["normals", images], ["uv", uvs]] as const) {
          const named = (paint as Paint)[key];
          if (named !== undefined && !(isObject(known) && Object.hasOwn(known, named))) return fail(`the paint of "${name}" in "${shape}" names the ${key} "${named}", which it does not have`);
        }
      }
    }
  }
  const { seams, between } = value;
  if (seams !== undefined) {
    if (!isObject(seams)) return fail("its seams are not an object");
    for (const [shape, names] of Object.entries(seams)) {
      if (!Object.hasOwn(shapes, shape)) return fail(`seams names the shape "${shape}", which it does not have`);
      if (!Array.isArray(names) || names.length === 0) return fail(`seams of "${shape}" is not a list of groups`);
      for (const name of names) {
        if (typeof name !== "string" || !isObject(value.edgeGroups) || !Object.hasOwn(value.edgeGroups, name)) return fail(`seams of "${shape}" names ${JSON.stringify(name)}, which is not a group of edges`);
      }
    }
  }
  if (between !== undefined) {
    if (!isObject(between)) return fail("its between is not an object");
    for (const [from, ways] of Object.entries(between)) {
      if (!isObject(ways)) return fail(`between of "${from}" is not an object`);
      for (const [to, stops] of Object.entries(ways)) {
        if (!Array.isArray(stops) || stops.length === 0) return fail(`between "${from}" and "${to}" is not a list of shapes`);
        const missing = [from, to, ...stops].find((name) => typeof name !== "string" || !Object.hasOwn(shapes, name));
        if (missing !== undefined) return fail(`between "${from}" and "${to}" names ${JSON.stringify(missing)}, which is not a shape`);
      }
    }
  }
  if (value.apart !== undefined) {
    const { apart } = value;
    if (!Array.isArray(apart) || new Set(apart).size !== apart.length || !apart.every((name) => typeof name === "string" && Object.hasOwn(shapes, name))) return fail("apart is not a list of different shapes");
    if (apart.length === 0 || apart.length === Object.keys(shapes).length) return fail("apart leaves one of the two scenes without a shape");
  }
  if (value.clips !== undefined) {
    if (!isObject(value.clips)) return fail("its clips are not an object");
    for (const [name, clip] of Object.entries(value.clips)) {
      const problem = clipProblem(clip, shapes);
      if (problem) return fail(`the clip "${name}" ${problem}`);
    }
  }
  return value as unknown as Build;
}

/** Whether there is a group of faces, edges or vertices with this name. */
export const hasGroup = (build: Build, name: string): boolean =>
  [build.groups, build.edgeGroups, build.vertexGroups].some((groups) => groups !== undefined && Object.hasOwn(groups, name));

/** The positions of a shape's vertices, as a new array. */
export function shapePositions(build: Build, shape: string): Float32Array {
  if (!Object.hasOwn(build.shapes, shape)) throw new Error(`The model has no shape named "${shape}"`);
  return new Float32Array(build.shapes[shape]);
}

/** The corners of the box around some groups of faces in a shape, or without those around every shape of the same scene (`apart`). */
export function boxRound(build: Build, near?: { shape: string; groups: string[] }, apart = false): { min: [number, number, number]; max: [number, number, number] } | null {
  const [min, max]: [number, number, number][] = [[Infinity, Infinity, Infinity], [-Infinity, -Infinity, -Infinity]];
  const include = (positions: Positions, vertex: number) => {
    for (const axis of [0, 1, 2]) {
      const value = positions[3 * vertex + axis];
      min[axis] = Math.min(min[axis], value);
      max[axis] = Math.max(max[axis], value);
    }
  };
  if (near) {
    const positions = shapePositions(build, near.shape);
    for (const face of groupFaces(build, near.groups)) for (const vertex of build.faces[face]) include(positions, vertex);
  } else {
    for (const name of Object.keys(build.shapes).filter((name) => (build.apart?.includes(name) ?? false) === apart)) {
      const positions = shapePositions(build, name);
      for (let vertex = 0; vertex < positions.length / 3; vertex++) include(positions, vertex);
    }
  }
  return min[0] <= max[0] ? { min, max } : null;
}

/** Writes the blend from `a` (t = 0) to `b` (t = 1) into `out` and returns it. */
export function mixPositions(a: Positions, b: Positions, t: number, out: Float32Array): Float32Array {
  for (let i = 0; i < out.length; i++) out[i] = a[i] * (1 - t) + b[i] * t;
  return out;
}

/** The shapes that `between` names on the way from one shape to another, in either direction. */
function stopsBetween(build: Build, from: string, to: string): string[] | undefined {
  const stopsOf = (a: string, b: string) => {
    const ways = build.between && Object.hasOwn(build.between, a) ? build.between[a] : {};
    return Object.hasOwn(ways, b) ? ways[b] : undefined;
  };
  return stopsOf(from, to) ?? stopsOf(to, from)?.toReversed();
}

/** Whether a blend passes through other shapes, as a part that folds or bends does. */
export const passesThrough = (build: Build, from: string, to: string): boolean => stopsBetween(build, from, to) !== undefined;

/**
 * The positions part way (`mix`, 0 to 1) from one shape to another, through the shapes that `between` names. A part that
 * turns keeps its size on the way, see `turnsBetween`. All other points go straight.
 */
export function blendShapes(build: Build, from: string, to: string, mix: number): Float32Array {
  const stops = [from, ...(stopsBetween(build, from, to) ?? []), to];
  const at = Math.min(1, Math.max(0, mix)) * (stops.length - 1);
  const index = Math.min(stops.length - 2, Math.floor(at));
  const [start, end] = [stops[index], stops[index + 1]].map((name) => shapePositions(build, name));
  const straight = mixPositions(start, end, at - index, start);
  // At a stage itself nothing is part way.
  return at === index ? straight : withTurns(straight, turnsBetween(build, stops[index], stops[index + 1]), build.shapes[stops[index]], at - index);
}

/** The edges that are marked as a seam in a shape. With `faces`, only those that lie on these faces. */
export function seamEdges(build: Build, shape: string, faces?: number[]): Edge[] {
  if (!build.seams || !Object.hasOwn(build.seams, shape)) return [];
  const all = build.seams[shape].flatMap((name) => build.edgeGroups![name]);
  if (!faces) return all;
  const own = new Set(faces.flatMap((face) => build.faces[face]));
  return all.filter((edge) => edge.every((vertex) => own.has(vertex)));
}

const difference = (positions: Positions, from: number, to: number) =>
  [0, 1, 2].map((axis) => positions[to * 3 + axis] - positions[from * 3 + axis]);

/** Points out of the front of a face, twice as long as the face's area. */
export function faceNormal(face: number[], positions: Positions): [number, number, number] {
  let [x, y, z] = [0, 0, 0];
  for (let i = 1; i + 1 < face.length; i++) {
    const a = difference(positions, face[0], face[i]);
    const b = difference(positions, face[0], face[i + 1]);
    x += a[1] * b[2] - a[2] * b[1];
    y += a[2] * b[0] - a[0] * b[2];
    z += a[0] * b[1] - a[1] * b[0];
  }
  return [x, y, z];
}

const faceArea = (face: number[], positions: Positions) => Math.hypot(...faceNormal(face, positions)) / 2;

/** The numbers of the faces that have an area. The others are folded and must not be drawn. */
export function drawnFaces(build: Build, positions: Positions): number[] {
  return build.faces.flatMap((face, i) => (faceArea(face, positions) > MIN_FACE_AREA ? [i] : []));
}

/** Where a vertex is, to compare. A folded part has its own vertices on top of others, so their numbers don't say. */
export const placeOf = (positions: Positions, vertex: number) =>
  [0, 1, 2].map((axis) => Math.round(positions[vertex * 3 + axis] / MIN_EDGE_LENGTH)).join();

/** The edges of the drawn faces, each once, with the faces on its sides. `faces` are the drawn ones to look at. */
export function edgeSides(build: Build, positions: Positions, faces = drawnFaces(build, positions)): EdgeSides[] {
  const found = new Map<string, EdgeSides>();
  for (const number of faces) {
    const face = build.faces[number];
    face.forEach((a, i) => {
      const b = face[(i + 1) % face.length];
      if (Math.hypot(...difference(positions, a, b)) <= MIN_EDGE_LENGTH) return;
      const key = [placeOf(positions, a), placeOf(positions, b)].sort().join("|");
      const known = found.get(key);
      if (known) known.faces.push(number);
      else found.set(key, { edge: [a, b], faces: [number] });
    });
  }
  return [...found.values()];
}

/** The drawn faces with their edges and corners, each once. As if the faces in `without` were not there. */
export function surface(build: Build, positions: Positions, without?: Set<number>): Surface {
  const drawn = drawnFaces(build, positions);
  const faces = without?.size ? drawn.filter((face) => !without.has(face)) : drawn;
  const corners = new Map<string, Corner>();
  for (const number of faces) {
    for (const vertex of build.faces[number]) {
      const place = placeOf(positions, vertex);
      const known = corners.get(place);
      if (!known) corners.set(place, { vertex, faces: [number] });
      else if (!known.faces.includes(number)) known.faces.push(number);
    }
  }
  return { faces, sides: edgeSides(build, positions, faces), corners: [...corners.values()] };
}

const NO_FACES: Set<number> = new Set();

/** The numbers of the faces that a modifier makes in a shape. */
export function modifierFaces(build: Build, shape: string): Set<number> {
  const made = build.byModifier;
  return made && Object.hasOwn(made, shape) ? groupFaces(build, made[shape]) : NO_FACES;
}

/** The numbers of the faces that are a cage in a shape: the mesh under a surface that a modifier makes. */
export function cageFaces(build: Build, shape: string): Set<number> {
  const cage = build.cage;
  return cage && Object.hasOwn(cage, shape) ? groupFaces(build, cage[shape]) : NO_FACES;
}

/** The numbers of the faces that show only their lines in a shape. */
export function wireFaces(build: Build, shape: string): Set<number> {
  const wire = build.wire;
  return wire && Object.hasOwn(wire, shape) ? groupFaces(build, wire[shape]) : NO_FACES;
}

const everyFace = new WeakMap<Build, Set<number>>();
const someFaces = new WeakMap<Build, Set<number>>();

/** All faces of a shape that is clay, else those of the groups that are. */
export function clayFaces(build: Build, shape: string): Set<number> {
  if (!build.clay?.includes(shape)) {
    if (!build.clayGroups) return NO_FACES;
    return someFaces.get(build) ?? someFaces.set(build, groupFaces(build, build.clayGroups)).get(build)!;
  }
  return everyFace.get(build) ?? everyFace.set(build, new Set(build.faces.keys())).get(build)!;
}

/** The faces that show no lines outside Edit Mode: clay, and a shape whose paints are all large pictures, because lines would hide the strokes. */
export function linelessFaces(build: Build, shape: string): Set<number> {
  const paints = Object.values(build.paints?.[shape] ?? {});
  if (paints.length === 0 || !paints.every(({ image }) => image !== undefined && build.images?.[image].runs !== undefined)) return clayFaces(build, shape);
  return everyFace.get(build) ?? everyFace.set(build, new Set(build.faces.keys())).get(build)!;
}

/** The faces of a shape that no dashes and no arrows lead to: clay, or the surface a modifier makes of a cage. */
export const surfaceFaces = (build: Build, shape: string): Set<number> => {
  const clay = clayFaces(build, shape);
  return clay.size > 0 ? clay : cageFaces(build, shape).size > 0 ? modifierFaces(build, shape) : NO_FACES;
};

/**
 * Which edges get a dark line on the way from one look to another. A plain face is one that Edit Mode shows
 * without lines, because a modifier makes it. An edge has a line while one of its faces is not plain:
 * `steady` in both looks, `leaving` only in the first and `arriving` only in the second.
 */
export function edgeLines(sides: EdgeSides[], plainFrom: Set<number>, plainTo: Set<number>): { steady: Edge[]; leaving: Edge[]; arriving: Edge[] } {
  const lines = { steady: [] as Edge[], leaving: [] as Edge[], arriving: [] as Edge[] };
  for (const { edge, faces } of sides) {
    const [before, after] = [plainFrom, plainTo].map((plain) => faces.some((face) => !plain.has(face)));
    if (before && after) lines.steady.push(edge);
    else if (before) lines.leaving.push(edge);
    else if (after) lines.arriving.push(edge);
  }
  return lines;
}

/** The edges of the drawn faces, each once, as pairs of vertex numbers. */
export const drawnEdges = (build: Build, positions: Positions): Edge[] => edgeSides(build, positions).map(({ edge }) => edge);

/**
 * The edges between a face that faces the eye and one that does not, and the edges around an opening, which have one
 * face. An edge that is not on the rim of the model in the picture has the model on both sides, and the viewer draws the
 * outline only outside the model. `eye` is in Blender coordinates.
 */
export function silhouette(build: Build, positions: Positions, sides: EdgeSides[], eye: [number, number, number]): Edge[] {
  const faces = new Map<number, boolean>();
  const facesEye = (number: number): boolean => {
    let facing = faces.get(number);
    if (facing === undefined) {
      const face = build.faces[number];
      const normal = faceNormal(face, positions);
      facing = normal.reduce((sum, value, axis) => sum + value * (eye[axis] - positions[face[0] * 3 + axis]), 0) > 0;
      faces.set(number, facing);
    }
    return facing;
  };
  return sides.filter((side) => side.faces.length === 1 || (side.faces.some(facesEye) && !side.faces.every(facesEye))).map(({ edge }) => edge);
}

/** Twice the area of the triangle of three vertices as seen along `normal`: above 0 when they turn to the left. */
function turn(positions: Positions, a: number, b: number, c: number, normal: number[]): number {
  const [one, other] = [difference(positions, a, b), difference(positions, a, c)];
  return (one[1] * other[2] - one[2] * other[1]) * normal[0] + (one[2] * other[0] - one[0] * other[2]) * normal[1] + (one[0] * other[1] - one[1] * other[0]) * normal[2];
}

/**
 * The triangles of a face with a corner that points inwards, such as the front of a wall around a gate. A fan from one
 * corner would cover the gate. It takes away one corner after another whose triangle has no other corner in it.
 * Null for a face that a fan covers well.
 */
function cutConcave(face: number[], positions: Positions): number[] | null {
  const whole = faceNormal(face, positions);
  const length = Math.hypot(...whole);
  if (length === 0) return null;
  const normal = whole.map((value) => value / length);
  const least = 1e-9;
  if (!face.some((corner, i) => turn(positions, face.at(i - 1)!, corner, face[(i + 1) % face.length], normal) < -least)) return null;
  const left = [...face];
  const index: number[] = [];
  while (left.length > 3) {
    const isEar = (i: number) => {
      const [a, b, c] = [left.at(i - 1)!, left[i], left[(i + 1) % left.length]];
      const area = turn(positions, a, b, c, normal);
      if (area < -least) return false;
      // Three corners in a line, or two in one place: nothing is lost with the middle one.
      if (area <= least) return true;
      const places = [a, b, c].map((vertex) => placeOf(positions, vertex));
      return left.every((vertex) => places.includes(placeOf(positions, vertex))
        || ![[a, b], [b, c], [c, a]].every(([from, to]) => turn(positions, from, to, vertex, normal) >= -least));
    };
    // A face that crosses itself may have no ear. Then any corner goes, so that this always ends.
    const at = Math.max(0, left.findIndex((_, i) => isEar(i)));
    index.push(left.at(at - 1)!, left[at], left[(at + 1) % left.length]);
    left.splice(at, 1);
  }
  return [...index, ...left];
}

/**
 * Splits faces into triangles. `face` holds, for each triangle, the number of the face it came from. With `positions` a
 * face with more than 4 corners may also have some that point inwards.
 */
export function triangles(build: Build, faces: number[], positions?: Positions): { index: number[]; face: number[] } {
  const index: number[] = [];
  const from: number[] = [];
  for (const number of faces) {
    const face = build.faces[number];
    const cut = positions && face.length > 4 ? cutConcave(face, positions) : null;
    if (cut) for (const vertex of cut) index.push(vertex);
    for (let i = 1; i + 1 < face.length; i++) {
      if (!cut) index.push(face[0], face[i], face[i + 1]);
      from.push(number);
    }
  }
  return { index, face: from };
}

/** The numbers of every face in the named groups. */
export function groupFaces(build: Build, groups: string[]): Set<number> {
  return new Set(
    groups.flatMap((name) => {
      if (!Object.hasOwn(build.groups, name)) throw new Error(`The model has no group named "${name}"`);
      return build.groups[name];
    }),
  );
}

/** How far a vertex of one shape is from the line between two vertices of another. */
function distanceToEdge(at: Positions, vertex: number, positions: Positions, [a, b]: Edge): number {
  const point = [0, 1, 2].map((axis) => at[vertex * 3 + axis] - positions[a * 3 + axis]);
  const along = difference(positions, a, b);
  const dot = (one: number[], other: number[]) => one.reduce((sum, value, axis) => sum + value * other[axis], 0);
  const share = Math.min(1, Math.max(0, dot(point, along) / dot(along, along)));
  return Math.hypot(...point.map((value, axis) => value - along[axis] * share));
}

/**
 * The edges drawn in `to` that have an end somewhere else in `from`. Not those that only the faces in `without` have, and
 * not those that lie on a line of `from`: dashes there would only cover that line. The faces in `lineless` have none.
 */
export function movedEdges(build: Build, from: Positions, to: Positions, without?: Set<number>, lineless?: Set<number>): Edge[] {
  if (without?.size === build.faces.length) return [];
  const moved = (vertex: number) =>
    Math.hypot(...[0, 1, 2].map((axis) => to[vertex * 3 + axis] - from[vertex * 3 + axis])) > MIN_MOVE;
  const lines = surface(build, from, lineless).sides.map(({ edge }) => edge);
  // The box around each line, a little larger. Most lines are far from an edge, and a sculpt has thousands of both.
  const boxes = new Float64Array(lines.length * 6);
  lines.forEach(([a, b], i) => {
    for (let axis = 0; axis < 3; axis++) {
      const [one, other] = [from[a * 3 + axis], from[b * 3 + axis]];
      boxes[i * 6 + axis] = Math.min(one, other) - MIN_MOVE;
      boxes[i * 6 + axis + 3] = Math.max(one, other) + MIN_MOVE;
    }
  });
  const near = (vertex: number, line: number) => {
    for (let axis = 0; axis < 3; axis++) {
      const value = to[vertex * 3 + axis];
      if (value < boxes[line * 6 + axis] || value > boxes[line * 6 + axis + 3]) return false;
    }
    return true;
  };
  const covered = ([a, b]: Edge) =>
    lines.some((line, i) => near(a, i) && near(b, i) && [a, b].every((vertex) => distanceToEdge(to, vertex, from, line) < MIN_MOVE));
  return surface(build, to, without).sides.map(({ edge }) => edge).filter((edge) => edge.some(moved) && !covered(edge));
}

const faceCenter = (face: number[], positions: Positions): [number, number, number] => {
  const mean = (axis: number) => face.reduce((sum, vertex) => sum + positions[vertex * 3 + axis], 0) / face.length;
  return [mean(0), mean(1), mean(2)];
};

type Move = { from: [number, number, number]; to: [number, number, number] };

/** With more faces than this that go the same way, as in a whole model that moves, one arrow says it, and many would hide the model. */
const MOST_ARROWS = 24;

/** The faces drawn in `from` that are somewhere else in `to`, as the middle of each before and after. Not those in `without`. */
export function movedFaces(build: Build, from: Positions, to: Positions, without?: Set<number>): Move[] {
  const moves: Move[] = drawnFaces(build, from)
    .filter((number) => !without?.has(number))
    .map((number) => ({ from: faceCenter(build.faces[number], from), to: faceCenter(build.faces[number], to) }))
    .filter((move) => Math.hypot(...move.from.map((value, axis) => move.to[axis] - value)) > MIN_MOVE);
  const same = new Map<string, Move[]>();
  for (const move of moves) {
    const way = move.from.map((value, axis) => Math.round((move.to[axis] - value) * 20)).join();
    same.set(way, [...(same.get(way) ?? []), move]);
  }
  const middle = (points: [number, number, number][]) => [0, 1, 2].map((axis) => points.reduce((sum, point) => sum + point[axis], 0) / points.length) as [number, number, number];
  return [...same.values()].flatMap((group) => (group.length > MOST_ARROWS ? [{ from: middle(group.map((move) => move.from)), to: middle(group.map((move) => move.to)) }] : group));
}

/**
 * How much each item is selected, 0 to 1, part way from `before` to `after`. New ones join one after another,
 * or all at once with `together`. The ones that leave fade together.
 */
export function amountsAt<T>(before: Set<T>, after: Set<T>, mix: number, together = false): Map<T, number> {
  const amounts = new Map([...before].map((item) => [item, after.has(item) ? 1 : 1 - mix]));
  const added = [...after].filter((item) => !before.has(item));
  added.forEach((item, i) => amounts.set(item, together ? mix : Math.min(1, Math.max(0, mix * added.length - i))));
  return amounts;
}

/**
 * How much each face is selected, 0 to 1, part way from one selection to another. New faces join one after
 * another, as if they were clicked. The ones that leave fade together.
 */
export function selectionAt(build: Build, from: string[], to: string[], mix: number): Map<number, number> {
  return amountsAt(groupFaces(build, from), groupFaces(build, to), mix);
}
