import type { Build, EdgeSides } from "./build";
import type { Mode } from "./frames";

/**
 * The objects of a build that has several: `objects` in build.json names them. Each is
 * a group of faces, or several groups that `objectGroups` lists. In Object Mode a frame's `select` then names the selected objects, and `active` the active one.
 */

/** The part of a frame that says which objects are selected. */
export interface Picking {
  mode: Mode;
  /** in Object Mode: the names of the selected objects */
  select: string[];
  /** the selected object that is the active one, if there is one */
  active?: string;
}

/** Whether a frame's `select` names objects here, not parts of a mesh. */
export const picksObjects = (build: Build, { mode }: Pick<Picking, "mode">): boolean => mode === "object" && build.objects !== undefined;

/**
 * Whether the faces of an open part (`highlight`) are made lighter, not orange. Where a build names its objects,
 * orange says which of them are selected, and a part that is only looked at is not.
 */
export const marksParts = (build: Build): boolean => build.objects !== undefined;

export interface ObjectOutline {
  name: string;
  /** how much of its outline shows, 0 to 1 */
  amount: number;
  /** 1 for the lighter orange of the active object, 0 for the darker one of the other selected objects */
  active: number;
}

/**
 * The outline of every object of the build, part way from one frame to another. An object that is selected in both
 * goes from one colour to the other. One that joins or leaves has the colour it has while it is selected.
 */
export function objectOutlines(build: Build, from: Picking, to: Picking, mix: number): ObjectOutline[] {
  const state = (frame: Picking, name: string) => {
    const selected = picksObjects(build, frame) && frame.select.includes(name);
    return { selected, active: selected && frame.active === name ? 1 : 0 };
  };
  return (build.objects ?? []).map((name) => {
    const [a, b] = [state(from, name), state(to, name)];
    const amount = (a.selected ? 1 - mix : 0) + (b.selected ? mix : 0);
    const active = a.selected && b.selected ? a.active * (1 - mix) + b.active * mix : a.selected ? a.active : b.active;
    return { name, amount, active };
  });
}

/** The faces of an object. */
export const objectFaces = (build: Build, name: string): number[] =>
  build.objectGroups && Object.hasOwn(build.objectGroups, name) ? build.objectGroups[name].flatMap((group) => build.groups[group]) : build.groups[name];

/** The faces of the one object that is edited in Edit Mode, or undefined when that is the whole mesh. */
export const editedFaces = (build: Build, { active }: Pick<Picking, "active">): number[] | undefined =>
  active && build.objects?.includes(active) ? objectFaces(build, active) : undefined;

/** The drawn edges of one object, each with only the faces of that object. Another object may lie against it. */
export function objectSides(build: Build, sides: EdgeSides[], name: string): EdgeSides[] {
  const own = new Set(objectFaces(build, name));
  return sides.flatMap(({ edge, faces }) => {
    const kept = faces.filter((face) => own.has(face));
    return kept.length > 0 ? [{ edge, faces: kept }] : [];
  });
}
