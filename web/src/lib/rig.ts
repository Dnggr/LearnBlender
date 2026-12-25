import type { Build } from "./build";
import type { Mode } from "./frames";

/**
 * A build with a rig is two models in one file: the faces of the bones, and all others, which are the body.
 * Blender draws bones over the body (In Front), and what a step selects in Edit Mode and Pose Mode is a bone.
 * So the viewer draws the two apart, each as a build of its own.
 */
export interface Rig {
  /** the name of the rig in Object Mode, where a click selects all of it */
  object: string;
  /** the same for the body: every face that is no bone and in no group of `objects` */
  body: string;
  /** the groups of faces that are its bones */
  bones: string[];
}

/** The modes in which bones are selected. A selected bone is blue in two of them, as in Blender. */
export const BONE_MODES: Mode[] = ["edit", "pose", "weight"];
export const isBlue = (mode: Mode) => mode === "pose" || mode === "weight";

/** The faces in `keep` as a build of their own. The vertices stay, so the shapes do too. */
function partOf(build: Build, keep: Set<number>): Build {
  const numbers = new Map([...keep].sort((a, b) => a - b).map((face, i) => [face, i]));
  const some = <Value,>(map: Record<string, Value> | undefined, change: (value: Value) => Value | undefined) => {
    const entries = Object.entries(map ?? {}).flatMap(([name, value]) => {
      const changed = change(value);
      return changed === undefined ? [] : [[name, changed] as const];
    });
    return entries.length > 0 ? Object.fromEntries(entries) : undefined;
  };
  const groups = some(build.groups, (faces) => {
    const own = faces.filter((face) => numbers.has(face)).map((face) => numbers.get(face)!);
    return own.length > 0 ? own : undefined;
  }) ?? {};
  const named = (names: string[] | undefined) => {
    const own = names?.filter((name) => Object.hasOwn(groups, name));
    return own?.length ? own : undefined;
  };
  const part: Build = {
    v: 1,
    faces: [...numbers.keys()].map((face) => build.faces[face]),
    groups,
    shapes: build.shapes,
    objects: named(build.objects),
    clayGroups: named(build.clayGroups),
    smooth: build.smooth,
    between: build.between,
    images: build.images,
    uvs: some(build.uvs, (map) => [...numbers.keys()].map((face) => map[face])),
    paints: some(build.paints, (coats) => some(coats, (paint) => paint)),
  };
  for (const coats of Object.values(part.paints ?? {})) {
    for (const name of Object.keys(coats)) if (name !== "*" && !Object.hasOwn(groups, name)) delete coats[name];
  }
  return part;
}

/** The body and the bones of a build with a rig, or null without one. */
export function splitRig(build: Build): { body: Build; bones: Build } | null {
  const { rig } = build;
  if (!rig) return null;
  const own = new Set(rig.bones.flatMap((name) => build.groups[name]));
  const bones = partOf(build, own);
  const body = partOf(build, new Set(build.faces.keys().filter((face) => !own.has(face))));
  const others = new Set((body.objects ?? []).flatMap((name) => body.groups[name]));
  // Weight Paint colors only the body. A sword keeps its own color, and -1 stands for that.
  const apart = new Set([...others].flatMap((face) => body.faces[face]));
  const weights = build.weights && Object.fromEntries(Object.entries(build.weights).map(([shape, list]) => [shape, list.map((weight, vertex) => (apart.has(vertex) ? -1 : weight))]));
  return {
    // The lines of the body would run through the bones, so it has none, as in Blender.
    body: { ...body, clayGroups: Object.keys(body.groups), groups: { ...body.groups, [rig.body]: [...body.faces.keys()].filter((face) => !others.has(face)) }, objects: [...(body.objects ?? []), rig.body], weights },
    bones: { ...bones, groups: { ...bones.groups, [rig.object]: [...bones.faces.keys()] }, objects: [rig.object], paints: undefined, images: undefined, uvs: undefined, smooth: undefined },
  };
}

/** What a frame looks like on one of the two. `Look` in viewport/model.ts is one. */
interface RigLook {
  mode: Mode;
  select: string[];
  active?: string;
  outline: boolean;
  highlight?: string[];
}

/** The look of the body and that of the bones in a look of the whole build. */
export function splitLook<Look extends RigLook>(parts: { body: Build; bones: Build }, look: Look): { body: Look; bones: Look } {
  const own = (build: Build): Look => ({
    ...look,
    select: look.select.filter((name) => Object.hasOwn(build.groups, name)),
    ...(look.highlight && { highlight: look.highlight.filter((name) => Object.hasOwn(build.groups, name)) }),
  });
  const [body, bones] = [own(parts.body), own(parts.bones)];
  if (!BONE_MODES.includes(look.mode)) return { body, bones };
  return { body: { ...body, mode: look.mode === "weight" ? "weight" : "object", select: [], active: undefined, outline: false }, bones };
}
