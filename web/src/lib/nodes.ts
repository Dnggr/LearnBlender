import type { Lesson, MaterialNode, NodePicture, NodeRow } from "./lessons";

// The sizes of a drawn node, in the units that `at` counts in.
export const NODE_WIDTH = 150;
export const HEADER = 22;
export const ROW = 19;
/** The strip of a Color Ramp, with its two rows of fields under it. */
export const STRIP = 26;
const EDGE = 14;

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const heightOf = (row: NodeRow) => (row.stops ? STRIP + 2 * ROW : ROW);
export const nodeHeight = (node: MaterialNode) => HEADER + node.rows.reduce((sum, row) => sum + heightOf(row), 0) + (node.more ? ROW - 4 : 0) + 5;

/** How far down in its node a row starts. */
export const topOf = (node: MaterialNode, row: NodeRow) => HEADER + 2 + node.rows.slice(0, node.rows.indexOf(row)).reduce((sum, before) => sum + heightOf(before), 0);

const find = (picture: NodePicture, name: string) => picture.nodes.find((node) => node.name === name)!;

/** Where the dot of a row is: outputs are on the right edge and inputs on the left. */
export function dotAt(picture: NodePicture, name: string, row: string, side: "in" | "out") {
  const node = find(picture, name);
  const found = node.rows.find((one) => one.name === row && one.side === side)!;
  return { x: node.at[0] + (side === "out" ? NODE_WIDTH : 0), y: node.at[1] + topOf(node, found) + ROW / 2 };
}

/** The part of the drawing that all the node pictures of a lesson need, so that nothing jumps from step to step. */
export function boundsOf(lesson: Lesson): Box | null {
  const nodes = lesson.steps.flatMap((step) => step.nodes?.nodes ?? []);
  if (nodes.length === 0) return null;
  const x = Math.min(...nodes.map(({ at }) => at[0])) - EDGE;
  const y = Math.min(...nodes.map(({ at }) => at[1])) - EDGE;
  return {
    x,
    y,
    width: Math.max(...nodes.map(({ at }) => at[0] + NODE_WIDTH)) + EDGE - x,
    height: Math.max(...nodes.map((node) => node.at[1] + nodeHeight(node))) + EDGE - y,
  };
}

/** Where the ring lies round what the learner uses. Without a row it is the title of the node. */
export function ringAt(picture: NodePicture, [name, what]: [string, string?]): Box {
  const node = find(picture, name);
  const [left, top] = node.at;
  if (what === undefined) return { x: left + 2, y: top + 2, width: NODE_WIDTH - 4, height: HEADER - 4 };
  const strip = node.rows.find((row) => row.stops);
  if (strip) {
    const under = top + topOf(node, strip) + STRIP;
    if (what === "Pos") return { x: left + 36, y: under, width: NODE_WIDTH - 44, height: ROW - 1 };
    if (what === "Stop color") return { x: left + 6, y: under + ROW, width: NODE_WIDTH - 12, height: ROW - 1 };
    const stop = /^Stop (\d+)$/.exec(what);
    if (stop) return { x: stopX(strip.stops![Number(stop[1])][0], left) - 7, y: under - 16, width: 14, height: 15 };
  }
  const row = node.rows.find((one) => one.name === what)!;
  return { x: left - 6, y: top + topOf(node, row), width: NODE_WIDTH + 12, height: ROW };
}

export const stopX = (position: number, left: number) => left + 8 + position * (NODE_WIDTH - 16);

/** What the picture shows, in words. */
export function nodesInWords({ nodes, wires }: NodePicture): string {
  const loose = nodes.filter(({ name }) => !wires.some(([from, , to]) => from === name || to === name)).map(({ name }) => `${name} without a wire`);
  return ["The nodes in the Shader Editor", ...wires.map(([from, output, to, input]) => `${output} of ${from} to ${input} of ${to}`), ...loose].join(". ") + ".";
}
