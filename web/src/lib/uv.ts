import { modifierFaces, shapePositions, surface, type Build } from "./build";
import type { Frame } from "./frames";
import type { Lesson } from "./lessons";
import { editedFaces, objectFaces } from "./objects";
import { jointsOf, selectedParts, type Selecting } from "./selection";

/**
 * What the UV Editor draws of a build, worked out from the same frames as the 3D view. No drawing in here.
 *
 * In Edit Mode it is every face of the edited object: UV Sync Selection is on in a new Blender file, and then the faces
 * that are not selected show too. `assert_uv` in solutions/common.py proves that for each step.
 */

/** U and V. */
export type Place = [number, number];

/** What a frame says about the UV Editor. */
export type UvLook = Pick<Frame, "model" | "mode" | "selectMode" | "select" | "active" | "passed" | "together" | "uv"> & {
  /** groups of faces of an open part, shown in place of `select` */
  highlight?: string[];
};

export interface UvDrawing {
  /** how much of the map shows, 0 to 1 */
  shown: number;
  /** 1 in Edit Mode, and 0 in Object Mode, where the map is only grey lines */
  editing: number;
  /** how much of the dots shows, on the corners in vertex mode and in the middle of the faces in face mode */
  dots: number;
  faceDots: number;
  /** each with how much of it is selected, 0 to 1; a line has that at both ends */
  faces: { places: Place[]; amount: number }[];
  lines: { ends: [Place, Place]; amounts: [number, number] }[];
  corners: { place: Place; amount: number }[];
  /** how strong the colors of UV Stretch are, 0 to 1 */
  stretch: number;
  /** the pictures behind the map, each with how strong it is */
  images: { name: string; amount: number }[];
}

const keyOf = ([u, v]: Place) => `${Math.round(u * 1e4)} ${Math.round(v * 1e4)}`;

/** The faces that the UV Editor has in a look: the edited object, and in Object Mode the selected ones. */
function facesIn(build: Build, look: UvLook): Set<number> {
  const made = modifierFaces(build, look.model);
  const own = look.mode === "object" ? (build.objects ? look.select.flatMap((name) => objectFaces(build, name)) : undefined) : editedFaces(build, look);
  return new Set((own ?? [...build.faces.keys()]).filter((face) => !made.has(face)));
}

/** What a look selects, as `selectedParts` takes it. Object Mode selects nothing on the map. */
const selectingOf = ({ mode, selectMode = "vertex", select, passed, together, highlight }: UvLook): Selecting =>
  mode !== "edit" ? { mode, selectMode, select: [] } : highlight ? { mode, selectMode: "face", select: highlight } : { mode, selectMode, select, passed, together };

/**
 * The UV Editor part way (`mix`, 0 to 1) from one look to another. Unwrap makes a new map, so the old one fades out and
 * the new one fades in. Moved from place to place, the islands would slide over each other.
 */
export function uvDrawing(build: Build, before: UvLook, after: UvLook = before, mix = 0): UvDrawing {
  // An editor that opens or closes has the same in it from the start to the end.
  const from = before.uv ? before : { ...before, uv: after.uv };
  const to = after.uv ? after : { ...after, uv: before.uv };
  const share = (is: (look: UvLook) => boolean) => (is(from) ? 1 - mix : 0) + (is(to) ? mix : 0);
  const maps = [from.uv?.map, to.uv?.map];
  const names = [from.uv?.image, to.uv?.image];
  const images = [...new Set(names)].flatMap((name) => (name === undefined ? [] : [{ name, amount: share((look) => look.uv?.image === name) }]));
  const drawing: UvDrawing = {
    shown: maps[0] !== undefined && maps[1] !== undefined && maps[0] !== maps[1] ? Math.abs(1 - 2 * mix) : share((look) => look.uv?.map !== undefined),
    editing: share((look) => look.mode === "edit"),
    dots: share((look) => look.mode === "edit" && selectingOf(look).selectMode === "vertex"),
    faceDots: share((look) => look.mode === "edit" && selectingOf(look).selectMode === "face"),
    stretch: share((look) => look.uv?.stretch === true),
    faces: [],
    lines: [],
    corners: [],
    images,
  };
  const map = mix < 0.5 ? (maps[0] ?? maps[1]) : (maps[1] ?? maps[0]);
  if (map === undefined) return drawing;

  const nearest = mix > 0 ? to : from;
  const positions = shapePositions(build, nearest.model);
  const own = facesIn(build, nearest);
  const mesh = surface(build, positions, new Set([...build.faces.keys()].filter((face) => !own.has(face))));
  const joints = jointsOf(build, positions, mesh);
  const parts = selectedParts(build, mesh, joints, selectingOf(from), selectingOf(to), mix);
  const sideAt = new Map(joints.ends.flatMap(([a, b], side): [string, { side: number; turned: boolean }][] => [[`${a} ${b}`, { side, turned: false }], [`${b} ${a}`, { side, turned: true }]]));
  const [lines, corners] = [new Map<string, UvDrawing["lines"][number]>(), new Map<string, UvDrawing["corners"][number]>()];

  mesh.faces.forEach((face, i) => {
    const vertices = build.faces[face];
    const values = build.uvs![map][face];
    const places = vertices.map((_, corner): Place => [values[corner * 2], values[corner * 2 + 1]]);
    drawing.faces.push({ places, amount: parts.faces[i] });
    vertices.forEach((vertex, corner) => {
      const next = (corner + 1) % vertices.length;
      const [a, b] = [joints.cornerOf[vertex]!, joints.cornerOf[vertices[next]]!];
      corners.set(`${a} ${keyOf(places[corner])}`, { place: places[corner], amount: parts.corners[a] });
      const found = sideAt.get(`${a} ${b}`);
      if (!found) return; // both ends are in one place
      const [start, end] = parts.ends[found.side];
      // Two faces that are joined on the map have this line together. At a seam each has its own.
      const key = `${found.side} ${[keyOf(places[corner]), keyOf(places[next])].sort().join()}`;
      lines.set(key, { ends: [places[corner], places[next]], amounts: found.turned ? [end, start] : [start, end] });
    });
  });
  drawing.lines = [...lines.values()];
  drawing.corners = [...corners.values()];
  return drawing;
}

/** What has to fit in the UV Editor in every step of a lesson, so nothing changes size: the square, and the maps that go outside it. */
export function uvBounds(build: Build, lesson: Lesson): { min: Place; max: Place } {
  const [min, max]: Place[] = [[0, 0], [1, 1]];
  for (const { model, mode, select = [], active, uv } of lesson.steps) {
    if (!uv?.map) continue;
    for (const { places } of uvDrawing(build, { model, mode, select: mode === "object" ? select : [], active, uv }).faces) {
      for (const place of places) {
        for (const axis of [0, 1]) {
          min[axis] = Math.min(min[axis], place[axis]);
          max[axis] = Math.max(max[axis], place[axis]);
        }
      }
    }
  }
  return { min, max };
}

/** The UV Editor for screen readers. */
export function uvInWords(build: Build, look: UvLook): string {
  const { faces, images, stretch } = uvDrawing(build, look);
  const picture = images.length > 0 ? ", over a picture" : "";
  if (faces.length === 0) return `UV Editor: ${images.length > 0 ? "a picture, and no UV map" : "empty, because the model has no UV map"}`;
  const selected = faces.filter(({ amount }) => amount === 1).length;
  const said = look.mode === "object" ? "" : selected === faces.length ? ", all selected" : `, ${selected} selected`;
  return `UV Editor: the UV map with ${faces.length} faces${said}${picture}${stretch > 0 ? ", all blue: nothing is stretched" : ""}`;
}
