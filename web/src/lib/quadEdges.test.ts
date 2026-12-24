import { readFileSync } from "node:fs";
import type { Mesh } from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { describe, expect, it } from "vitest";
import { quadEdges } from "./quadEdges";

type Segment = [number[], number[]];

function segments(flat: number[]): Segment[] {
  return Array.from({ length: flat.length / 6 }, (_, i) => [flat.slice(i * 6, i * 6 + 3), flat.slice(i * 6 + 3, i * 6 + 6)]);
}

async function edgesOf(file: string): Promise<Segment[]> {
  const bytes = readFileSync(new URL(`../../public/lessons/2-03-extrude/${file}`, import.meta.url));
  const gltf = await new GLTFLoader().parseAsync(new Uint8Array(bytes).buffer, "");
  const out: Segment[] = [];
  gltf.scene.traverse((o) => {
    const mesh = o as Mesh;
    if (mesh.isMesh) out.push(...segments(quadEdges(mesh.geometry.attributes.position.array, mesh.geometry.index!.array)));
  });
  return out;
}

describe("quadEdges", () => {
  it("draws the 4 sides of a quad and not its diagonal", () => {
    const square = [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0];
    const edges = segments(quadEdges(square, [0, 1, 2, 0, 2, 3]));
    expect(edges).toHaveLength(4);
    expect(edges).not.toContainEqual([[0, 0, 0], [1, 1, 0]]);
  });

  it("keeps every side of triangles that do not pair up into a quad", () => {
    const apart = [0, 0, 0, 1, 0, 0, 0, 1, 0, 5, 0, 0, 6, 0, 0, 5, 1, 0];
    expect(quadEdges(apart, [0, 1, 2, 3, 4, 5]).length / 6).toBe(6);
    expect(quadEdges(apart, [0, 1, 2]).length / 6).toBe(3);
  });

  // A closed mesh made only of quads has exactly twice as many edges as faces.
  it.each([
    ["slab.glb", 60],
    ["goal.glb", 92],
    ["bench.glb", 108],
  ])("%s: draws every mesh edge once and no diagonals", async (file, count) => {
    const edges = await edgesOf(file);
    expect(edges).toHaveLength(count);
    for (const [a, b] of edges) {
      expect(a.filter((v, axis) => Math.abs(v - b[axis]) > 1e-4)).toHaveLength(1);
    }
  });

  it("goal.glb: includes the grid lines across the flat table top", async () => {
    const onTop = (await edgesOf("goal.glb")).filter(([a, b]) => a[1] > 0.79 && b[1] > 0.79);
    expect(onTop).toHaveLength(24); // a 3 x 3 grid
  });

  it("bench.glb: has a backrest of three faces, 1.4 m high", async () => {
    const onTop = (await edgesOf("bench.glb")).filter(([a, b]) => a[1] > 1.39 && b[1] > 1.39);
    expect(onTop).toHaveLength(10); // a 3 x 1 strip
  });
});
