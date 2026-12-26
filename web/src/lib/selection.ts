import { amountsAt, hasGroup, placeOf, type Build, type Positions, type Surface } from "./build";
import type { Mode, SelectMode } from "./frames";

/** The part of a frame that says what is selected. */
export interface Selecting {
  mode: Mode;
  /** without one a step looks as it did before there were select modes: selected faces, and the dots of vertex select */
  selectMode?: SelectMode;
  /** names of groups of faces, edges or vertices */
  select: string[];
  /** see `Frame` */
  passed?: SelectMode[];
  together?: true;
}

/** Whether the build has the groups, and the look can draw them: without a select mode it knows faces only. */
export function canSelect(build: Build, { mode, selectMode, select }: Pick<Selecting, "mode" | "selectMode" | "select">): boolean {
  const { rig, objects = [] } = build;
  if (mode === "object" && (rig || objects.length > 0)) return select.every((name) => objects.includes(name) || name === rig?.object || name === rig?.body);
  // In the modes of a rig its name stands for all its bones.
  return select.every((name) => (rig && name === rig.object) || (selectMode ? hasGroup(build, name) : Object.hasOwn(build.groups, name)));
}

/** How the drawn parts of a shape hang together. Corners and sides are numbered as in its `Surface`. */
export interface Joints {
  /** the corner each vertex lies on, or undefined when nothing is drawn there */
  cornerOf: (number | undefined)[];
  /** the corners at the two ends of each side */
  ends: [number, number][];
  /** the sides around each drawn face, by face number */
  around: Map<number, number[]>;
}

/** `positions` are the ones `skin` was made from. */
export function jointsOf(build: Build, positions: Positions, skin: Surface): Joints {
  const corners = new Map(skin.corners.map(({ vertex }, i) => [placeOf(positions, vertex), i]));
  const cornerOf = Array.from({ length: positions.length / 3 }, (_, vertex) => corners.get(placeOf(positions, vertex)));
  const around = new Map<number, number[]>();
  skin.sides.forEach(({ faces }, side) => {
    for (const face of faces) around.set(face, [...(around.get(face) ?? []), side]);
  });
  return { cornerOf, ends: skin.sides.map(({ edge: [a, b] }) => [cornerOf[a]!, cornerOf[b]!]), around };
}

/** How much is selected, 0 to 1, in the order of the `Surface`. */
export interface SelectedParts {
  faces: number[];
  /** at the two ends of each side */
  ends: [number, number][];
  corners: number[];
  /** how much of the dots on the corners shows, 0 to 1 */
  dots: number;
}

/** The faces, sides and corners that are clicked, by number. */
interface Picks {
  faces: Map<number, number>;
  sides: Map<number, number>;
  corners: Map<number, number>;
}

/** The drawn parts that the groups name, each as its kind and number. */
function partsNamed(build: Build, joints: Joints, names: string[]): Set<string> {
  const { cornerOf, ends, around } = joints;
  const sideAt = new Map(ends.flatMap(([a, b], side) => [[`${a} ${b}`, side], [`${b} ${a}`, side]]));
  // A folded part may lie where nothing is drawn, or have no size: then there is nothing to select.
  const known = (kind: keyof Picks, numbers: (number | undefined)[]) => numbers.flatMap((number) => (number === undefined ? [] : [`${kind} ${number}`]));
  const partsOf = (name: string): string[] => {
    if (Object.hasOwn(build.groups, name)) return known("faces", build.groups[name].filter((face) => around.has(face)));
    if (build.edgeGroups && Object.hasOwn(build.edgeGroups, name)) {
      return known("sides", build.edgeGroups[name].map(([a, b]) => sideAt.get(`${cornerOf[a]} ${cornerOf[b]}`)));
    }
    if (build.vertexGroups && Object.hasOwn(build.vertexGroups, name)) return known("corners", build.vertexGroups[name].map((vertex) => cornerOf[vertex]));
    throw new Error(`The model has no group named "${name}"`);
  };
  return new Set(names.flatMap(partsOf));
}

/** Sorts parts by kind. */
function picksOf(amounts: Map<string, number>): Picks {
  const picks: Picks = { faces: new Map(), sides: new Map(), corners: new Map() };
  for (const [part, amount] of amounts) {
    const [kind, number] = part.split(" ");
    picks[kind as keyof Picks].set(Number(number), amount);
  }
  return picks;
}

/**
 * What Blender selects in a select mode when these parts are clicked. In vertex mode an edge or a face is selected
 * when all its corners are, in edge mode a face when all its edges are, and in face mode only faces can be.
 */
function selectedIn(selectMode: SelectMode, skin: Surface, joints: Joints, picks: Picks): Omit<SelectedParts, "dots"> {
  const { ends, around } = joints;
  const corners = skin.corners.map((_, corner) => picks.corners.get(corner) ?? 0);
  const raise = (corner: number, amount: number) => {
    corners[corner] = Math.max(corners[corner], amount);
  };
  if (selectMode === "vertex") {
    for (const [side, amount] of picks.sides) for (const corner of ends[side]) raise(corner, amount);
    for (const [face, amount] of picks.faces) for (const side of around.get(face)!) for (const corner of ends[side]) raise(corner, amount);
  }
  const mostOfFaces = (faces: number[], amounts: Map<number, number>) => Math.max(...faces.map((face) => amounts.get(face) ?? 0));
  // In face mode the edges of a selected face count for nothing: a face between selected ones is not selected.
  const ofFaces = (side: number) => (selectMode === "face" ? 0 : mostOfFaces(skin.sides[side].faces, picks.faces));
  const sides = ends.map(([a, b], side) => Math.max(Math.min(corners[a], corners[b]), picks.sides.get(side) ?? 0, ofFaces(side)));
  const faces = new Map(
    skin.faces.map((face) => [face, Math.max(picks.faces.get(face) ?? 0, Math.min(...around.get(face)!.map((side) => sides[side])))]),
  );
  const faceAmounts = [...faces.values()];
  if (selectMode === "vertex") return { faces: faceAmounts, ends: ends.map(([a, b]) => [corners[a], corners[b]]), corners };

  const kept = selectMode === "edge" ? sides : skin.sides.map((side) => mostOfFaces(side.faces, faces));
  corners.fill(0);
  ends.forEach(([a, b], side) => {
    raise(a, kept[side]);
    raise(b, kept[side]);
  });
  return { faces: faceAmounts, ends: kept.map((amount) => [amount, amount]), corners };
}

/** The parts that are still clicked after the select modes the selection has been through, as Blender keeps them. */
function partsKept(build: Build, skin: Surface, joints: Joints, { select, passed = [] }: Selecting): Set<string> {
  let parts = partsNamed(build, joints, select);
  for (const mode of passed) {
    const { faces, ends, corners } = selectedIn(mode, skin, joints, picksOf(new Map([...parts].map((part) => [part, 1]))));
    const kept = {
      vertex: () => corners.flatMap((amount, i) => (amount === 1 ? [`corners ${i}`] : [])),
      edge: () => ends.flatMap(([amount], i) => (amount === 1 ? [`sides ${i}`] : [])),
      face: () => skin.faces.flatMap((face, i) => (faces[i] === 1 ? [`faces ${face}`] : [])),
    };
    parts = new Set(kept[mode]());
  }
  return parts;
}

/**
 * What is selected part way (`mix`) between two looks that have a select mode, the way Blender shows it: dots only in
 * vertex mode, and there an edge fades from a selected end to one that is not.
 */
export function selectedParts(build: Build, skin: Surface, joints: Joints, from: Selecting, to: Selecting, mix: number): SelectedParts {
  const after = partsKept(build, skin, joints, to);
  // The same list means that nothing was clicked in between, so nothing is new and at most the mode is another one.
  const before = from.select === to.select ? after : partsKept(build, skin, joints, from);
  const picks = picksOf(amountsAt(before, after, mix, to.together));
  const shares = ([[from, 1 - mix], [to, mix]] as const).map(([{ mode, selectMode }, share]) => ({ selectMode, share: mode === "edit" ? share : 0 }));
  const seen = shares.map(({ selectMode, share }) => ({ share, parts: selectedIn(selectMode ?? "face", skin, joints, picks) }));
  const blend = (amount: (parts: Omit<SelectedParts, "dots">) => number) => seen.reduce((sum, { share, parts }) => sum + share * amount(parts), 0);
  return {
    faces: skin.faces.map((_, i) => blend((parts) => parts.faces[i])),
    ends: skin.sides.map((_, i) => [blend((parts) => parts.ends[i][0]), blend((parts) => parts.ends[i][1])]),
    corners: skin.corners.map((_, i) => blend((parts) => parts.corners[i])),
    dots: shares.reduce((sum, { selectMode, share }) => sum + (selectMode === undefined || selectMode === "vertex" ? share : 0), 0),
  };
}
