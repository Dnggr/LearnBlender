import { describe, expect, it } from "vitest";
import type { EdgeSides } from "@/lib/build";
import { pickedEdgeLines, setPickedEdges } from "./pickedEdges";

describe("setPickedEdges", () => {
  const sides: EdgeSides[] = [{ edge: [0, 1], faces: [0] }, { edge: [1, 2], faces: [0] }];
  const positions = [0, 0, 0, 1, 0, 0, 1, 1, 0];

  it("leaves out an edge that is hardly selected, which would be a thick dark line", () => {
    const lines = pickedEdgeLines();
    setPickedEdges(lines, sides, [[0.2, 0.2], [0, 0]], positions, 3);
    expect(lines.visible).toBe(false);
    setPickedEdges(lines, sides, [[0.2, 0], [1, 0]], positions, 3);
    expect([lines.visible, lines.geometry.instanceCount]).toEqual([true, 1]);
  });

  it("changes its buffers in place when more edges are selected", () => {
    const lines = pickedEdgeLines();
    setPickedEdges(lines, sides, [[1, 1], [0, 0]], positions, 3);
    const { geometry } = lines;
    setPickedEdges(lines, sides, [[1, 1], [1, 1]], positions, 3);
    expect(lines.geometry).toBe(geometry);
    expect(geometry.instanceCount).toBe(2);
  });
});
