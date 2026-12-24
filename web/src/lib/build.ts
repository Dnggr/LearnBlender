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
  /** x, y, z of every vertex in one flat list, by shape name. */
  shapes: Record<string, number[]>;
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
export function parseBuild(value: unknown): Build {
  const fail = (problem: string): never => {
    throw new Error(`The model file is damaged: ${problem}`);
  };
  if (!isObject(value)) return fail("it is not an object");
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

  // Two vertices have an edge when they are next to each other round a face.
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

/** Writes the blend from `a` (t = 0) to `b` (t = 1) into `out` and returns it. */
export function mixPositions(a: Positions, b: Positions, t: number, out: Float32Array): Float32Array {
  for (let i = 0; i < out.length; i++) out[i] = a[i] * (1 - t) + b[i] * t;
  return out;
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

/** The edges of the drawn faces, each once, with the faces on its sides. */
export function edgeSides(build: Build, positions: Positions): EdgeSides[] {
  const found = new Map<string, EdgeSides>();
  for (const number of drawnFaces(build, positions)) {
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

/** The drawn faces with their edges and corners, each once. */
export function surface(build: Build, positions: Positions): Surface {
  const faces = drawnFaces(build, positions);
  const corners = new Map<string, Corner>();
  for (const number of faces) {
    for (const vertex of build.faces[number]) {
      const place = placeOf(positions, vertex);
      const known = corners.get(place);
      if (!known) corners.set(place, { vertex, faces: [number] });
      else if (!known.faces.includes(number)) known.faces.push(number);
    }
  }
  return { faces, sides: edgeSides(build, positions), corners: [...corners.values()] };
}

/** The edges of the drawn faces, each once, as pairs of vertex numbers. */
export const drawnEdges = (build: Build, positions: Positions): Edge[] => edgeSides(build, positions).map(({ edge }) => edge);

/** The edges between a face that faces the eye and one that does not. `eye` is in Blender coordinates. */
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
  return sides.filter((side) => side.faces.some(facesEye) && !side.faces.every(facesEye)).map(({ edge }) => edge);
}

/** Splits faces into triangles. `face` holds, for each triangle, the number of the face it came from. */
export function triangles(build: Build, faces: number[]): { index: number[]; face: number[] } {
  const index: number[] = [];
  const from: number[] = [];
  for (const number of faces) {
    const face = build.faces[number];
    for (let i = 1; i + 1 < face.length; i++) {
      index.push(face[0], face[i], face[i + 1]);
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

/** The edges drawn in `to` that have an end somewhere else in `from`. */
export function movedEdges(build: Build, from: Positions, to: Positions): Edge[] {
  const moved = (vertex: number) =>
    Math.hypot(...[0, 1, 2].map((axis) => to[vertex * 3 + axis] - from[vertex * 3 + axis])) > MIN_MOVE;
  return drawnEdges(build, to).filter(([a, b]) => moved(a) || moved(b));
}

const faceCenter = (face: number[], positions: Positions): [number, number, number] => {
  const mean = (axis: number) => face.reduce((sum, vertex) => sum + positions[vertex * 3 + axis], 0) / face.length;
  return [mean(0), mean(1), mean(2)];
};

/** The faces drawn in `from` that are somewhere else in `to`, as the middle of each before and after. */
export function movedFaces(build: Build, from: Positions, to: Positions): { from: [number, number, number]; to: [number, number, number] }[] {
  return drawnFaces(build, from)
    .map((number) => ({ from: faceCenter(build.faces[number], from), to: faceCenter(build.faces[number], to) }))
    .filter((move) => Math.hypot(...move.from.map((value, axis) => move.to[axis] - value)) > MIN_MOVE);
}

/** The vertices of every part in the named groups: round each face, at the two ends of each edge, or a vertex alone. */
function groupParts(build: Build, groups: string[]): number[][] {
  return groups.flatMap((name): number[][] => {
    if (Object.hasOwn(build.groups, name)) return build.groups[name].map((face) => build.faces[face]);
    if (build.edgeGroups && Object.hasOwn(build.edgeGroups, name)) return build.edgeGroups[name];
    if (build.vertexGroups && Object.hasOwn(build.vertexGroups, name)) return build.vertexGroups[name].map((vertex) => [vertex]);
    throw new Error(`The model has no group named "${name}"`);
  });
}

/**
 * The areas where something changes between two shapes, each as a flat list of points (x, y, z) round it: every
 * selected face, edge and vertex, and every edge that moves, over the whole way from its place in `from` to that in `to`.
 */
export function changedAreas(build: Build, from: Positions, to: Positions, selected: string[]): number[][] {
  const way = (vertices: number[]) =>
    [from, to].flatMap((positions) => vertices.flatMap((vertex) => [0, 1, 2].map((axis) => positions[vertex * 3 + axis])));
  return [...groupParts(build, selected), ...movedEdges(build, from, to)].map(way);
}

/** Where to point for a part: the middle of its drawn face that is nearest to `at`. Null when none of them is drawn yet. */
export function partPoint(build: Build, positions: Positions, groups: string[], at: [number, number, number]): [number, number, number] | null {
  const part = groupFaces(build, groups);
  const away = (point: number[]) => Math.hypot(...point.map((value, axis) => value - at[axis]));
  return drawnFaces(build, positions)
    .filter((face) => part.has(face))
    .map((face) => faceCenter(build.faces[face], positions))
    .reduce<[number, number, number] | null>((best, point) => (best && away(best) <= away(point) ? best : point), null);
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
