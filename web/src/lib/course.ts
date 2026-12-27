import type { Lesson } from "./lessons";

export interface Level {
  number: number;
  name: string;
  /** one line on what the level teaches */
  learn: string;
}

/** The levels of the course in order, from the curriculum in PLAN.md. */
export const LEVELS: Level[] = [
  { number: 1, name: "First steps", learn: "Look around the viewport, add, move, rotate and scale objects, use collections and save." },
  { number: 2, name: "Modeling", learn: "Edit Mode, extrude, inset, loop cut, bevel, mirror, array, subdivision and clean topology." },
  { number: 3, name: "Materials and textures", learn: "Principled BSDF, seams, UV unwrap, image textures, texture painting, baking and normal maps." },
  { number: 4, name: "Light and render", learn: "Three-point lighting, the camera, EEVEE and Cycles." },
  { number: 5, name: "Sculpt and character", learn: "Sculpt brushes, remesh, blockout, retopology, and the basics of hands and faces." },
  { number: 6, name: "Rigging", learn: "Armatures, parenting, weight painting, constraints, IK and Rigify." },
  { number: 7, name: "Animation", learn: "Keyframes, the Graph Editor and timing, then a bouncing ball, an idle, a walk and an attack." },
  { number: 8, name: "Into Unity", learn: "FBX export, scale and axes, animation clips and the Animator." },
  { number: 9, name: "Build a world", learn: "Modular pieces, Boolean, curves, hills, Geometry Nodes, one color picture for all, and light models for far away." },
  { number: 10, name: "Your fighter, finished", learn: "Model from drawings, join a head and hands, unwrap and paint a character, painted materials in Unity, a video, and an attack that hits." },
  { number: 11, name: "More modifiers", learn: "Solidify, Lattice, Simple Deform, Screw, Skin, Displace and Wireframe." },
  { number: 12, name: "Physics", learn: "Falling stones, cloth in the wind, running water, smoke and fire." },
  { number: 13, name: "Grease Pencil", learn: "Draw in Blender with ink and color, let a drawing move, and give a model outlines like a comic." },
];

type Placed = Pick<Lesson, "id" | "level" | "order">;

const inOrder = <T extends Placed>(lessons: T[]): T[] => [...lessons].sort((a, b) => a.level - b.level || a.order - b.order);

/** Every level, also the ones without lessons yet, with its lessons in order. */
export const groupByLevel = <T extends Placed>(lessons: T[]): (Level & { lessons: T[] })[] =>
  LEVELS.map((level) => ({ ...level, lessons: inOrder(lessons.filter((l) => l.level === level.number)) }));

/** The first lesson of the course that is not passed, or undefined when there is none left. */
export const nextLesson = <T extends Placed>(lessons: T[], passed: ReadonlySet<string>): T | undefined =>
  inOrder(lessons).find((l) => !passed.has(l.id));

export const countPassed = (lessons: Placed[], passed: ReadonlySet<string>): number => lessons.filter((l) => passed.has(l.id)).length;
