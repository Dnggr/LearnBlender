import { describe, expect, it } from "vitest";
import { selectionAt, surface, type Build } from "./build";
import type { SelectMode } from "./frames";
import { canSelect, jointsOf, selectedParts, type Selecting } from "./selection";

/**
 * Two squares side by side, and a third that grows out of the right side. Folded, it lies on that side.
 *
 *     3---2---5---7
 *     | 0 | 1 | 2 |
 *     0---1---4---6
 */
const build: Build = {
  v: 1,
  faces: [[0, 1, 2, 3], [1, 4, 5, 2], [4, 6, 7, 5]],
  groups: { left: [0], right: [1], grown: [2] },
  edgeGroups: { seam: [[2, 1]], ends: [[0, 3], [4, 5]], left_end: [[0, 3]], left_rim: [[0, 1], [1, 2], [2, 3], [3, 0]], grown_end: [[6, 7]] },
  vertexGroups: { corner: [0], seam_ends: [1, 2], left_corners: [0, 1, 2, 3], grown_tip: [6] },
  shapes: {
    folded: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0, 2, 0, 0, 2, 1, 0],
    open: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0, 3, 0, 0, 3, 1, 0],
  },
};

const edit = (selectMode: SelectMode | undefined, ...select: string[]): Selecting => ({ mode: "edit", selectMode, select });

/** What is selected, by name: the amounts that are not 0 of faces, edges (an amount at each end) and corners. */
function selected(from: Selecting, to = from, mix = 1, shape = "open") {
  const positions = build.shapes[shape];
  const skin = surface(build, positions);
  const parts = selectedParts(build, skin, jointsOf(build, positions, skin), from, to, mix);
  // The corner at the bottom left is 0,0.
  const at = (vertex: number) => `${positions[vertex * 3]}${positions[vertex * 3 + 1]}`;
  const entries = [
    ...skin.faces.map((face, i) => [`face ${face}`, parts.faces[i]] as const),
    ...skin.sides.map(({ edge: [a, b] }, i): readonly [string, number | string] => {
      const [[p, x], [q, y]] = [[at(a), parts.ends[i][0]], [at(b), parts.ends[i][1]]].sort(([one], [two]) => (one < two ? -1 : 1));
      return [`edge ${p}-${q}`, x === y ? (x as number) : `${x}-${y}`];
    }),
    ...skin.corners.map(({ vertex }, i) => [`corner ${at(vertex)}`, parts.corners[i]] as const),
  ];
  return { ...Object.fromEntries(entries.filter(([, amount]) => amount !== 0)), dots: parts.dots };
}

describe("selectedParts", () => {
  it("edge mode selects the edges, whichever way round they are written, and shows no dots", () => {
    expect(selected(edit("edge", "seam"))).toMatchObject({ "edge 10-11": 1, dots: 0 });
    expect(Object.keys(selected(edit("edge", "seam"))).filter((name) => /face|edge/.test(name))).toEqual(["edge 10-11"]);
  });

  it("edge mode selects a face when all its edges are selected, not when only its corners are", () => {
    expect(selected(edit("edge", "left_rim"))).toMatchObject({ "face 0": 1, "edge 00-01": 1, "edge 10-11": 1 });
    const ends = selected(edit("edge", "ends")); // both sides of the two squares, so all four corners of neither
    expect(ends).toMatchObject({ "edge 00-01": 1, "edge 20-21": 1 });
    expect(ends).not.toHaveProperty("face 0");
    const seam = selected(edit("edge", "ends", "seam")); // two edges of each square
    expect(Object.keys(seam).filter((name) => /face/.test(name))).toEqual([]);
  });

  it("vertex mode shows the dots, and fades an edge from its selected end to the other", () => {
    expect(selected(edit("vertex", "corner"))).toEqual({ "corner 00": 1, "edge 00-10": "1-0", "edge 00-01": "1-0", dots: 1 });
  });

  it("vertex mode selects an edge with both ends and a face with all corners", () => {
    const parts = selected(edit("vertex", "seam_ends"));
    expect(parts).toMatchObject({ "corner 10": 1, "corner 11": 1, "edge 10-11": 1, "edge 00-10": "0-1" });
    expect(parts).not.toHaveProperty("face 0");
    expect(selected(edit("vertex", "left_corners"))).toMatchObject({ "face 0": 1, "edge 00-01": 1 });
    // Groups of edges and faces select their corners.
    expect(selected(edit("vertex", "seam"))).toEqual(parts);
    expect(selected(edit("vertex", "left"))).toEqual(selected(edit("vertex", "left_corners")));
  });

  it("face mode selects the face and its edges, without dots", () => {
    const parts = selected(edit("face", "left"));
    expect(parts).toMatchObject({ "face 0": 1, "edge 00-10": 1, "edge 10-11": 1, dots: 0 });
    expect(parts).not.toHaveProperty("face 1");
    expect(selected(edit("edge", "left"))).toEqual(parts);
  });

  it("face mode leaves out a face that only has selected neighbours", () => {
    // z is 0 for vertices 0 to 3 and 1 for 4 to 7.
    const cube: Build = {
      v: 1,
      faces: [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]],
      groups: { caps: [0, 1], walls: [2, 3, 4, 5] },
      shapes: { cube: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1] },
    };
    const skin = surface(cube, cube.shapes.cube);
    const joints = jointsOf(cube, cube.shapes.cube, skin);
    const facesIn = (selecting: Selecting) => selectedParts(cube, skin, joints, selecting, selecting, 1).faces;
    expect(facesIn(edit("face", "walls"))).toEqual([0, 0, 1, 1, 1, 1]);
    expect(facesIn({ ...edit("face", "walls"), passed: ["face"] })).toEqual([0, 0, 1, 1, 1, 1]);
    // In the other modes the caps have all their edges and corners selected.
    expect(facesIn(edit("edge", "walls"))).toEqual([1, 1, 1, 1, 1, 1]);
    expect(facesIn(edit("vertex", "walls"))).toEqual([1, 1, 1, 1, 1, 1]);
    // A look without a select mode never had this problem.
    expect([...selectionAt(cube, [], ["walls"], 1).keys()]).toEqual([2, 3, 4, 5]);
  });

  // Blender 5.2 does the same when you press 1, 2 or 3 with something selected.
  it("a smaller selection that is carried into another mode keeps only what that mode can hold", () => {
    expect(selected(edit("face", "seam"))).toEqual({ dots: 0 });
    expect(selected(edit("face", "corner"))).toEqual({ dots: 0 });
    expect(selected(edit("face", "left_corners"))).toEqual(selected(edit("face", "left")));
    expect(selected(edit("face", "left_rim"))).toEqual(selected(edit("face", "left")));
    expect(selected(edit("edge", "corner"))).toEqual({ dots: 0 });
    expect(selected(edit("edge", "seam_ends"))).toEqual(selected(edit("edge", "seam")));
  });

  // Each line is what Blender 5.2 and 5.3 keep, in the same order of modes.
  it("what a mode switch drops does not come back", () => {
    const after = (select: string, ...modes: SelectMode[]) => selected({ ...edit(modes.at(-1), select), passed: modes.slice(0, -1) });
    expect(after("seam", "edge", "face", "edge")).toEqual({ dots: 0 });
    expect(after("seam", "edge", "vertex", "face", "vertex")).toEqual({ dots: 1 });
    expect(after("corner", "vertex", "edge", "vertex")).toEqual({ dots: 1 });
    expect(after("seam", "edge", "vertex", "edge")).toEqual(selected(edit("edge", "seam")));
    expect(after("left", "face", "vertex", "edge", "face")).toEqual(selected(edit("face", "left")));
    // Two opposite edges have all four corners, so vertex mode turns them into the face.
    expect(selected({ ...edit("edge", "seam", "left_end"), passed: ["edge", "vertex"] })).toEqual(selected(edit("edge", "left_rim")));
  });

  it("fades only what a mode switch drops, and keeps the rest still", () => {
    const [left, seam] = [["left"], ["seam"]];
    const change = (select: string[], from: SelectMode, to: SelectMode, passed: SelectMode[] = []) =>
      selected({ mode: "edit", selectMode: from, select, passed }, { mode: "edit", selectMode: to, select, passed: [...passed, from] }, 0.25);
    expect(change(left, "edge", "vertex")).toMatchObject({ "face 0": 1, "edge 00-10": 1, dots: 0.25 });
    expect(change(seam, "edge", "face")).toMatchObject({ "edge 10-11": 0.75 });
    expect(change(seam, "face", "edge", ["edge"])).toEqual({ dots: 0 });
  });

  it("selects new parts all at once when the action says so", () => {
    const at = (mix: number) => selected(edit("edge"), { ...edit("edge", "left_rim"), together: true }, mix);
    expect(at(0.25)).toMatchObject({ "edge 00-10": 0.25, "edge 10-11": 0.25, "edge 01-11": 0.25, "edge 00-01": 0.25 });
    expect(at(1)).toEqual(selected(edit("edge", "left_rim")));
  });

  it("without a select mode a step has the dots of Edit Mode and selected faces, as before", () => {
    expect(selected(edit(undefined, "left"))).toEqual({ ...selected(edit("face", "left")), dots: 1 });
  });

  it("finds a folded part where it lies", () => {
    const at = (selecting: Selecting) => selected(selecting, selecting, 1, "folded");
    expect(at(edit("edge", "grown_end"))).toMatchObject({ "edge 20-21": 1 });
    expect(at(edit("vertex", "grown_tip"))).toMatchObject({ "corner 20": 1, "edge 10-20": "0-1" });
    // The folded face itself is not drawn, so it selects nothing.
    expect(at(edit("vertex", "grown"))).toEqual({ dots: 1 });
  });

  it("adds edges and vertices one after another, and fades what leaves together", () => {
    const rim = (mix: number) => selected(edit("edge"), edit("edge", "left_rim"), mix);
    expect(rim(0)).toEqual({ dots: 0 });
    expect(rim(0.25)).toMatchObject({ "edge 00-10": 1 });
    expect(rim(0.25)).not.toHaveProperty("edge 10-11");
    expect(rim(0.625)).toMatchObject({ "edge 00-10": 1, "edge 10-11": 1, "edge 01-11": 0.5 });
    expect(rim(0.875)).toMatchObject({ "edge 00-01": 0.5, "face 0": 0.5 });
    expect(selected(edit("vertex"), edit("vertex", "seam_ends"), 0.5)).toEqual({
      "corner 10": 1, "edge 00-10": "0-1", "edge 10-20": "1-0", "edge 10-11": "1-0", dots: 1,
    });
    expect(selected(edit("edge", "ends"), edit("edge", "seam"), 0.25)).toMatchObject({ "edge 00-01": 0.75, "edge 20-21": 0.75, "edge 10-11": 0.25 });
  });

  it("fades from one select mode to another, and in from Object Mode", () => {
    expect(selected(edit("vertex"), edit("edge"), 0.25)).toEqual({ dots: 0.75 });
    expect(selected(edit("edge", "seam"), edit("face", "seam"), 0.25)).toMatchObject({ "edge 10-11": 0.75, dots: 0 });
    const object: Selecting = { mode: "object", select: [] };
    expect(selected(object, edit("vertex", "corner"), 0.25)).toMatchObject({ "corner 00": 0.0625, dots: 0.25 });
    expect(selected(edit("face", "left"), { mode: "object", selectMode: "face", select: ["left"] }, 1)).toEqual({ dots: 0 });
  });

  it("canSelect is as strict as the drawing", () => {
    expect(canSelect(build, edit("edge", "seam", "left"))).toBe(true);
    expect(canSelect(build, edit("vertex", "corner"))).toBe(true);
    expect(canSelect(build, edit(undefined, "left"))).toBe(true);
    expect(canSelect(build, edit(undefined, "seam"))).toBe(false);
    expect(canSelect(build, edit("edge", "wheels"))).toBe(false);
  });

  it("throws for an unknown group", () => {
    expect(() => selected(edit("edge", "wheels"))).toThrow(/"wheels"/);
    expect(() => selected(edit("edge", "constructor"))).toThrow(/"constructor"/);
  });
});
