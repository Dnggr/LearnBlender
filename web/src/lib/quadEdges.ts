/**
 * The edges Blender would draw, as pairs of points for THREE.LineSegments.
 *
 * glTF stores triangles only. Blender writes the two triangles of a quad next to
 * each other, so the side they share is the diagonal, which is left out here.
 * THREE.EdgesGeometry can't do this: it also drops the grid lines across flat faces.
 */
export function quadEdges(positions: ArrayLike<number>, index: ArrayLike<number>): number[] {
  const point = (i: number) => [positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2]];
  const sides = (t: number) => [0, 1, 2].map((k): [number, number] => [index[t + k], index[t + ((k + 1) % 3)]]);
  const same = (a: [number, number], b: [number, number]) => (a[0] === b[0] && a[1] === b[1]) || (a[0] === b[1] && a[1] === b[0]);

  const seen = new Set<string>();
  const out: number[] = [];
  const draw = (edges: [number, number][]) => {
    for (const [i, j] of edges) {
      const a = point(i);
      const b = point(j);
      // Neighbouring faces have their own copies of a corner, so compare places, not indices.
      const key = [a, b].map((p) => p.map((v) => Math.round(v * 1e4)).join()).sort().join("|");
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(...a, ...b);
    }
  };

  for (let t = 0; t + 2 < index.length; ) {
    const first = sides(t);
    const second = t + 5 < index.length ? sides(t + 3) : [];
    const shared = first.filter((a) => second.some((b) => same(a, b)));
    if (shared.length === 1) {
      draw([...first, ...second].filter((edge) => !same(edge, shared[0])));
      t += 6;
    } else {
      draw(first);
      t += 3;
    }
  }
  return out;
}
