/**
 * Shapes in which only some objects are elsewhere, such as stones that fall or a cape in the wind. In build.json `moved` holds them
 * short: `{ "fall_12": { "from": "rest", "to": { "stone": [x, y, z, w, i, j, k] } } }`. Each object of `to` is that of the
 * shape `from`, turned round its middle by the quaternion w, i, j, k, with its middle at x, y, z. The middle is the mean
 * of its points. A cloth changes its form: three numbers for each of its points, in whole millimeters and in the order of
 * the points in `faces`, say how far each is from the one before it, and the first from zero. Three numbers alone fold the object to one point in meters, which nobody sees.
 * `to` can also name one group of faces of an object, such as the faces that a modifier makes in only some of the shapes.
 * All other objects are as in `from`, and so are the paints. `expandMoved` in scripts/sync-lessons.mjs does the same.
 */
type Move = { from: string; to: Record<string, number[]> };

const isObject = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);

/** The build with these shapes written out as lists of points, or the problem in one of them. */
export function expandMoved(build: Record<string, unknown>): Record<string, unknown> | string {
  const { moved, ...rest } = build;
  if (moved === undefined) return build;
  const { shapes, groups, faces, objects, objectGroups } = rest;
  if (!isObject(moved) || !isObject(shapes) || !isObject(groups) || !Array.isArray(faces) || !Array.isArray(objects)) return "moved needs shapes, groups, faces and objects";
  const all: Record<string, unknown> = { ...shapes };
  const paints = isObject(rest.paints) ? { ...rest.paints } : undefined;
  for (const [name, move] of Object.entries(moved)) {
    const { from, to } = (isObject(move) ? move : {}) as Partial<Move>;
    const start = typeof from === "string" && Object.hasOwn(shapes, from) ? shapes[from] : undefined;
    if (Object.hasOwn(shapes, name) || !Array.isArray(start) || !isObject(to)) return `moved.${name} needs a name of its own, a shape that is there and objects`;
    const points = [...start] as number[];
    for (const [object, place] of Object.entries(to)) {
      if (!(objects.includes(object) || Object.hasOwn(groups, object)) || !Array.isArray(place) || !place.every(Number.isFinite)) return `moved.${name}.${object} is not an object with a list of numbers`;
      const own = isObject(objectGroups) && Array.isArray(objectGroups[object]) ? (objectGroups[object] as string[]) : [object];
      const corners = [...new Set(own.flatMap((group) => (groups[group] as number[]) ?? []).flatMap((face) => faces[face] as number[]))];
      if (place.length === 3 || (place.length === corners.length * 3 && corners.length > 1)) {
        // one point for all corners, or how far each is from the one before it in whole millimeters, in the order of their numbers
        corners.sort((one, other) => one - other);
        const at = [0, 0, 0];
        corners.forEach((corner, index) =>
          at.forEach((_value, axis) => {
            at[axis] += (place as number[])[index * 3 + axis];
            points[corner * 3 + axis] = place.length === 3 ? (place as number[])[axis] : at[axis] / 1000;
          }),
        );
        continue;
      }
      if (place.length !== 7) return `moved.${name}.${object} needs 3 or 7 numbers, or 3 for each of its ${corners.length} points`;
      const middle = [0, 1, 2].map((axis) => corners.reduce((sum, corner) => sum + start[corner * 3 + axis], 0) / corners.length);
      const [x, y, z, w, i, j, k] = place as number[];
      const size = Math.hypot(w, i, j, k);
      if (size < 0.5) return `moved.${name}.${object} has no turn`;
      for (const corner of corners) {
        const [a, b, c] = middle.map((value, axis) => start[corner * 3 + axis] - value);
        // twice the cross product of the axis and the point, then once more
        const [p, q, r] = [2 * (j * c - k * b), 2 * (k * a - i * c), 2 * (i * b - j * a)].map((value) => value / size);
        const [l, m, n, o] = [w, i, j, k].map((value) => value / size);
        points[corner * 3] = x + a + l * p + (n * r - o * q);
        points[corner * 3 + 1] = y + b + l * q + (o * p - m * r);
        points[corner * 3 + 2] = z + c + l * r + (m * q - n * p);
      }
    }
    all[name] = points;
    if (paints && paints[from as string] !== undefined) paints[name] = paints[from as string];
  }
  return { ...rest, shapes: all, ...(paints && { paints }) };
}
