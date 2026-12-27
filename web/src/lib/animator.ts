import type { Box } from "./nodes";
import type { AnimatorArrow, AnimatorPicture, Lesson } from "./lessons";
import { USED } from "./spoken";

// The sizes of the drawn Animator window. Where its boxes lie is the page's own: in Unity they are where the learner drops them.
export const LIST_WIDTH = 160;
export const HEAD = 24;
export const LINE = 22;
export const [STATE_WIDTH, STATE_HEIGHT] = [108, 28];
/** The left edges of the four columns: Entry and Exit, the default state, the other states, Any State. */
const COLUMNS = [176, 336, 528, 716];
const [TOP, ROW, EDGE] = [HEAD + 13, 46, 14];
/** How far an arrow lies beside the line between two boxes. So the arrow back is another one, as in Unity. */
const ASIDE = 5;

/** The boxes that every Animator window has from the start. */
export const FIXED = ["Entry", "Any State", "Exit"] as const;

/** The row of a state that is not the default one. After the first they are a little lower, or the arrows to the default state would lie too close. */
const rowOf = (index: number) => (index === 1 ? 0 : index - 0.75);

/** The default state is in the middle, between where the game begins and where it can go. */
export function boxOf({ states }: AnimatorPicture, name: string): Box {
  const index = states.findIndex((state) => state.name === name);
  const [column, row] = name === "Entry" ? [0, 1] : name === "Exit" ? [0, 2] : name === "Any State" ? [3, 1.75] : index === 0 ? [1, 1] : [2, rowOf(index)];
  return { x: COLUMNS[column], y: TOP + row * ROW, width: STATE_WIDTH, height: STATE_HEIGHT };
}

export interface Line {
  from: [number, number];
  to: [number, number];
  /** where its triangle is, and where that points, in degrees */
  middle: [number, number];
  turn: number;
}

/** An arrow goes from the middle of one box to the middle of the other, on the right side of the way there. */
export function lineOf(picture: AnimatorPicture, { from, to }: Pick<AnimatorArrow, "from" | "to">): Line {
  const [a, b] = [from, to].map((name) => boxOf(picture, name));
  const [x, y] = [b.x - a.x, b.y - a.y];
  const long = Math.hypot(x, y);
  const start: [number, number] = [a.x + STATE_WIDTH / 2 - (y / long) * ASIDE, a.y + STATE_HEIGHT / 2 + (x / long) * ASIDE];
  return { from: start, to: [start[0] + x, start[1] + y], middle: [start[0] + x / 2, start[1] + y / 2], turn: (Math.atan2(y, x) * 180) / Math.PI };
}

/** The whole window, as large as the step with the most states needs it. Null for a lesson without one. */
export function animatorBounds(lesson: Lesson): Box | null {
  const pictures = lesson.steps.flatMap((step) => step.animator ?? []);
  if (pictures.length === 0) return null;
  const lowest = Math.max(2, ...pictures.map(({ states }) => rowOf(states.length - 1)));
  return { x: 0, y: 0, width: COLUMNS[3] + STATE_WIDTH + EDGE, height: TOP + lowest * ROW + STATE_HEIGHT + EDGE };
}

/** What the picture shows, in words. */
export function animatorInWords({ states, parameters, arrows = [], point = [] }: AnimatorPicture): string {
  const reason = ({ when, is, exit }: AnimatorArrow) => [exit && "at the end of the clip", when && `when ${when} is ${is ?? "set"}`].filter(Boolean).join(" and ");
  const used = [
    ...point.map((what) => (what === "Any State" ? what : what === "plus" ? "The plus" : `The tab ${what}`)),
    ...[...states, ...(parameters ?? [])].filter((one) => one.point).map(({ name }) => name),
    ...arrows.filter((arrow) => arrow.point).map(({ from, to }) => `The arrow from ${from} to ${to}`),
  ];
  return [
    "The Animator window",
    states.length === 0 ? "No states yet" : `The default state is ${states[0].name}`,
    states.length > 1 && `More states: ${states.slice(1).map(({ name }) => name).join(", ")}`,
    ...arrows.map((arrow) => `An arrow from ${arrow.from} to ${arrow.to}, ${reason(arrow)}`),
    parameters && (parameters.length === 0 ? "No parameters" : `Parameters: ${parameters.map(({ name, kind }) => `${name}, a ${kind}`).join("; ")}`),
    ...used.map((what) => `${what} is ${USED}`),
  ]
    .filter(Boolean)
    .join(". ")
    .concat(".");
}
