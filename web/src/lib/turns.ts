import type { Build, Positions } from "./build";

/** A turn that is smaller looks right when each point goes straight, in degrees. */
const LEAST_TURN = 20;
/** How far a point may be from where the turn brings it, as a part of the size of its part. */
const TRUE_TO = 0.01;
/** Where the line around which a part turns is further away than this, in sizes of the part, the part travels. */
const HINGE = 1.5;

type Vec = [number, number, number];
/** A turn as Hamilton wrote it: w, x, y, z. */
type Quat = [number, number, number, number];

/** Vertices that turn together from one shape to another, as one stiff thing. */
export interface Turn {
  vertices: number[];
  axis: Vec;
  /** in radians */
  angle: number;
  /** how much larger they get */
  scale: number;
  /** the point that goes straight, and where it goes: the same place for a hinge */
  pivot: Vec;
  goal: Vec;
}

const add = (a: Vec, b: Vec, times = 1): Vec => [a[0] + b[0] * times, a[1] + b[1] * times, a[2] + b[2] * times];
const dot = (a: Vec, b: Vec) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: Vec, b: Vec): Vec => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const size = (a: Vec) => Math.hypot(...a);
const pointOf = (positions: Positions, vertex: number): Vec => [positions[vertex * 3], positions[vertex * 3 + 1], positions[vertex * 3 + 2]];
const middleOf = (points: Vec[]): Vec => points.reduce((sum, point) => add(sum, point, 1 / points.length), [0, 0, 0] as Vec);

/** Turns a direction around an axis of length 1. */
function turn(point: Vec, axis: Vec, angle: number): Vec {
  const [sin, cos] = [Math.sin(angle), Math.cos(angle)];
  const [side, along] = [cross(axis, point), dot(axis, point) * (1 - cos)];
  return [0, 1, 2].map((i) => point[i] * cos + side[i] * sin + axis[i] * along) as Vec;
}

/** The eigenvector with the largest eigenvalue of a symmetric matrix of 4 by 4, by Jacobi's method. */
function largest(matrix: number[][]): Quat {
  const m = matrix.map((row) => [...row]);
  const v = m.map((_, i) => m.map((_, j) => Number(i === j)));
  for (let sweep = 0; sweep < 30; sweep++) {
    let off = 0;
    for (let p = 0; p < 3; p++) for (let q = p + 1; q < 4; q++) off += m[p][q] ** 2;
    if (off < 1e-24) break;
    for (let p = 0; p < 3; p++) {
      for (let q = p + 1; q < 4; q++) {
        if (Math.abs(m[p][q]) < 1e-18) continue;
        const theta = (m[q][q] - m[p][p]) / (2 * m[p][q]);
        const t = (theta < 0 ? -1 : 1) / (Math.abs(theta) + Math.sqrt(theta * theta + 1));
        const c = 1 / Math.sqrt(t * t + 1);
        const s = t * c;
        for (let k = 0; k < 4; k++) [m[k][p], m[k][q]] = [c * m[k][p] - s * m[k][q], s * m[k][p] + c * m[k][q]];
        for (let k = 0; k < 4; k++) [m[p][k], m[q][k]] = [c * m[p][k] - s * m[q][k], s * m[p][k] + c * m[q][k]];
        for (let k = 0; k < 4; k++) [v[k][p], v[k][q]] = [c * v[k][p] - s * v[k][q], s * v[k][p] + c * v[k][q]];
      }
    }
  }
  const best = [0, 1, 2, 3].reduce((most, i) => (m[i][i] > m[most][most] ? i : most), 0);
  return v.map((row) => row[best]) as Quat;
}

/** The turn that brings points nearest to others around their middles (Horn, 1987), or null when they do not turn enough. */
function turnOf(from: Vec[], to: Vec[]): Pick<Turn, "axis" | "angle"> | null {
  const s = [0, 1, 2].map((i) => [0, 1, 2].map((j) => from.reduce((sum, point, k) => sum + point[i] * to[k][j], 0)));
  const [w, ...xyz] = largest([
    [s[0][0] + s[1][1] + s[2][2], s[1][2] - s[2][1], s[2][0] - s[0][2], s[0][1] - s[1][0]],
    [s[1][2] - s[2][1], s[0][0] - s[1][1] - s[2][2], s[0][1] + s[1][0], s[2][0] + s[0][2]],
    [s[2][0] - s[0][2], s[0][1] + s[1][0], s[1][1] - s[0][0] - s[2][2], s[1][2] + s[2][1]],
    [s[0][1] - s[1][0], s[2][0] + s[0][2], s[1][2] + s[2][1], s[2][2] - s[0][0] - s[1][1]],
  ]);
  const length = Math.hypot(...xyz);
  const angle = 2 * Math.atan2(length, Math.abs(w));
  if (angle < (LEAST_TURN * Math.PI) / 180) return null;
  return { axis: xyz.map((value) => ((w < 0 ? -1 : 1) * value) / length) as Vec, angle };
}

/** Whether points lie in one plane. Such a part has two turns that fit it, so it takes the one of what is around it. */
function isFlat(points: Vec[], radius: number): boolean {
  const far = points.reduce((best, point) => (size(point) > size(best) ? point : best));
  const normal = points.map((point) => cross(far, point)).reduce((best, each) => (size(each) > size(best) ? each : best));
  const length = size(normal);
  return length < 1e-9 || points.every((point) => Math.abs(dot(point, normal)) / length < TRUE_TO * radius);
}

const known = new WeakMap<Build, { parts?: number[][]; turns: Map<string, Turn[]> }>();
const memoryOf = (build: Build) => known.get(build) ?? known.set(build, { turns: new Map() }).get(build)!;

/** The vertices of each part that hangs together. */
function partsOf(build: Build, count: number): number[][] {
  const above = Array.from({ length: count }, (_, i) => i);
  const top = (vertex: number): number => {
    while (above[vertex] !== vertex) vertex = above[vertex] = above[above[vertex]];
    return vertex;
  };
  for (const face of build.faces) for (const vertex of face) above[top(vertex)] = top(face[0]);
  const parts = new Map<number, number[]>();
  for (let vertex = 0; vertex < count; vertex++) {
    const part = parts.get(top(vertex));
    if (part) part.push(vertex);
    else parts.set(top(vertex), [vertex]);
  }
  return [...parts.values()];
}

/**
 * The parts of a build that turn from one shape to another without changing their form. Between two shapes each point
 * goes straight, so a part that turns by 90 degrees would shrink on the way, and one that turns by 180 would vanish.
 * A rig is left out: its body bends and goes straight, and a sword that turned would leave the hand on the way.
 */
export function turnsBetween(build: Build, from: string, to: string): Turn[] {
  if (build.rig || from === to) return [];
  const memory = memoryOf(build);
  const key = `${from}>${to}`;
  const before = memory.turns.get(key);
  if (before) return before;
  const [start, end] = [build.shapes[from], build.shapes[to]];
  memory.parts ??= partsOf(build, start.length / 3);
  const turns: (Turn & { spot: Vec; spotGoal: Vec; radius: number })[] = [];
  const read = (part: number[]) => {
    const [here, there] = [start, end].map((positions) => part.map((vertex) => pointOf(positions, vertex)));
    const [middle, goal] = [middleOf(here), middleOf(there)];
    const [a, b] = [here.map((point) => add(point, middle, -1)), there.map((point) => add(point, goal, -1))];
    return { part, here, there, middle, goal, a, b, radius: Math.max(...a.map(size)), end: Math.max(...b.map(size)) };
  };
  const parts = memory.parts.map(read).filter(({ here, there, radius, end }) => radius > 1e-4 && end > 1e-4 && here.some((point, i) => size(add(point, there[i], -1)) > 1e-4));
  const joins = (one: Pick<Turn, "axis" | "angle" | "scale"> & { spot: Vec; spotGoal: Vec }, { here, there, radius }: ReturnType<typeof read>) =>
    here.every((point, i) => size(add(add(one.spotGoal, turn(add(point, one.spot, -1), one.axis, one.angle), one.scale), there[i], -1)) <= TRUE_TO * Math.max(radius, 0.02) * Math.max(1, one.scale));
  const rest = [];
  for (const each of parts) {
    const own = turns.find((one) => joins(one, each));
    if (own) {
      own.vertices.push(...each.part);
      continue;
    }
    const found = isFlat(each.a, each.radius) ? null : turnOf(each.a, each.b);
    const one = found && { ...found, scale: Math.sqrt(each.b.reduce((sum, point) => sum + dot(point, point), 0) / each.a.reduce((sum, point) => sum + dot(point, point), 0)), spot: each.middle, spotGoal: each.goal };
    if (one && joins(one, each)) turns.push({ ...one, vertices: [...each.part], pivot: each.middle, goal: each.goal, radius: each.radius });
    else rest.push(each);
  }
  for (const each of rest) turns.find((one) => joins(one, each))?.vertices.push(...each.part);
  const done = turns.map(({ vertices, axis, angle, scale, spot, spotGoal }): Turn => {
    const points = vertices.map((vertex) => pointOf(start, vertex));
    const middle = middleOf(points);
    const goal = add(spotGoal, turn(add(middle, spot, -1), axis, angle), scale);
    const radius = Math.max(...points.map((point) => size(add(point, middle, -1))));
    const way = add(goal, middle, -1);
    const along = dot(way, axis);
    const across = add(way, axis, -along);
    // The point of the axis that is nearest to the middle, when the thing turns around a line that stays.
    const hinge = add(add(middle, across, 0.5), cross(axis, across), 1 / (2 * Math.tan(angle / 2)));
    const stays = Math.abs(scale - 1) < TRUE_TO && Math.abs(along) < TRUE_TO * radius && size(add(hinge, middle, -1)) <= HINGE * radius;
    return { vertices, axis, angle, scale, pivot: stays ? hinge : middle, goal: stays ? hinge : goal };
  });
  memory.turns.set(key, done);
  return done;
}

/** Puts the parts that turn where they are part way (`mix`, 0 to 1). `straight` has every point on its straight way. */
export function withTurns(straight: Float32Array, turns: Turn[], start: Positions, mix: number): Float32Array {
  for (const { vertices, axis, angle, scale, pivot, goal } of turns) {
    const place = add(pivot, add(goal, pivot, -1), mix);
    for (const vertex of vertices) {
      const point = add(place, turn(add(pointOf(start, vertex), pivot, -1), axis, angle * mix), 1 + (scale - 1) * mix);
      straight.set(point, vertex * 3);
    }
  }
  return straight;
}
