import type { Build } from "./build";

/** A small build with objects, for tests. */

/** The six faces of a box that is 1 m wide, with its lowest corner at `x`, 0, `z`. Its vertices start at `first`. */
const box = (first: number, x: number, z: number) => ({
  faces: [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]].map((face) => face.map((vertex) => vertex + first)),
  points: [0, 1].flatMap((up) => [[0, 0], [1, 0], [1, 1], [0, 1]].flatMap(([dx, dy]) => [x + dx, dy, z + up])),
});

/** Three boxes in a row. In `stacked` the second one stands on the first. */
export const threeBoxes = (): Build => {
  const row = [box(0, 0, 0), box(8, 2, 0), box(16, 4, 0)];
  const stacked = [box(0, 0, 0), box(8, 0, 1), box(16, 4, 0)];
  return {
    v: 1,
    faces: row.flatMap(({ faces }) => faces),
    groups: { red: [0, 1, 2, 3, 4, 5], blue: [6, 7, 8, 9, 10, 11], yellow: [12, 13, 14, 15, 16, 17] },
    objects: ["red", "blue", "yellow"],
    shapes: { row: row.flatMap(({ points }) => points), stacked: stacked.flatMap(({ points }) => points) },
  };
};
