import generated from "../generated/lessons.json";
import type { Mode } from "./frames";

export interface Step {
  id: string;
  text: string;
  key?: string;
  menu?: string;
  /** a shape in the lesson's build.json */
  model: string;
  /** the mode Blender is in at the end of the step */
  mode: Mode;
  /** groups of faces that are selected, only in Edit Mode */
  select?: string[];
  /** where the camera starts; left out means from above */
  view?: "below";
}

export interface Hotspot {
  id: string;
  label: string;
  /** a point on every model in `models`, in Blender coordinates (Z up, metres) */
  at: [number, number, number];
  /** more points that select this hotspot when clicked, without a dot of their own */
  also?: [number, number, number][];
  /** the shapes this hotspot is true for; left out means only the goal model */
  models?: string[];
  /** the groups of faces that are this part */
  faces?: string[];
  /** 1 to 5 short actions that make this part, shown before `how` */
  do?: string[];
  /** with `do`, the reason behind it; without, the whole explanation */
  how: string;
  key?: string;
  menu?: string;
  step?: string;
}

/** Every key other than rule, label and hint is an argument for the rule. */
export interface Check {
  rule: string;
  label: string;
  hint?: string;
  [param: string]: unknown;
}

export interface Lesson {
  id: string;
  level: number;
  order: number;
  title: string;
  manual: string;
  why: string;
  goal: { model: string; caption: string };
  steps: Step[];
  hotspots: Hotspot[];
  mistakes: { problem: string; fix: string }[];
  exercise: string;
  /** the shape of what the exercise asks for */
  exerciseModel?: string;
  starter?: string;
  checks: Check[];
  hints: string[];
  cards: { q: string; a: string }[];
}

/** All lessons in course order. The sync script validates and sorts them. */
export const LESSONS = generated as unknown as Lesson[];

export const getLesson = (id: string): Lesson | undefined => LESSONS.find((l) => l.id === id);

/** The thing the exercise asks for, such as "bench": the object its checks look for, in lower case. */
export const exerciseName = (lesson: Lesson): string => {
  const name = lesson.checks.find((c) => c.rule === "object_exists")?.name;
  return typeof name === "string" ? name.toLowerCase() : "model";
};

/** "2-03" */
export const lessonNumber = (lesson: Lesson): string => `${lesson.level}-${String(lesson.order).padStart(2, "0")}`;
