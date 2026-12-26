import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  type Build,
  boxRound,
  blendShapes,
  drawnEdges,
  drawnFaces,
  edgeLines,
  edgeSides,
  faceNormal,
  groupFaces,
  hasGroup,
  mixPositions,
  modifierFaces,
  cageFaces,
  movedEdges,
  movedFaces,
  surfaceFaces,
  parseBuild,
  seamEdges,
  selectionAt,
  shapePositions,
  silhouette,
  surface,
  triangles,
} from "./build";

const file = new URL("../../public/lessons/2-03-extrude/build.json", import.meta.url);
const realJson = () => JSON.parse(readFileSync(file, "utf8"));
const real = parseBuild(realJson());
const slab = shapePositions(real, "slab");
const table = shapePositions(real, "table");
const bench = shapePositions(real, "bench");

const iron = { color: "#7A7D82", metallic: 1, roughness: 0.2 };

/** One black pixel, and a paint and a UV map to put it on `small` with. */
const dots = { size: 1, colors: ["#000000"], pixels: "AA==" };
const dotted = { image: "dots", uv: "flat", metallic: 0, roughness: 0.5 };
const flat = () => [[0, 0, 1, 0, 1, 1, 0, 1], [0, 0, 1, 0, 1, 1, 0, 1]];

/** `small` with a group of each kind. */
const smallGrouped = (): Build => ({ ...small(), edgeGroups: { seam: [[1, 2]], rim: [[0, 1], [4, 1]] }, vertexGroups: { tips: [4, 5] } });

/** `small` whose right square is made by a modifier once it is open. */
const smallMirrored = (): Build => ({ ...small(), byModifier: { open: ["right"] } });

/** A square and a second one that grows out of its right side. Folded, it lies on that side. */
const small = (): Build => ({
  v: 1,
  faces: [[0, 1, 2, 3], [1, 4, 5, 2]],
  groups: { left: [0], right: [1] },
  shapes: {
    folded: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0, 1, 1, 0],
    open: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0],
  },
});

const place = (positions: ArrayLike<number>, vertex: number) =>
  [0, 1, 2].map((axis) => positions[vertex * 3 + axis].toFixed(4)).join();

describe("parseBuild", () => {
  it("returns the build for the real file and for a small one", () => {
    expect(real).toEqual(realJson());
    expect(Object.keys(real.shapes).sort()).toEqual(["bench", "slab", "table"]);
    expect(parseBuild(small())).toEqual(small());
    expect(parseBuild(smallGrouped())).toEqual(smallGrouped());
    expect(parseBuild(smallMirrored())).toEqual(smallMirrored());
    expect(parseBuild({ ...small(), objects: ["right", "left"] }).objects).toEqual(["right", "left"]);
    const whole = { objects: ["table"], objectGroups: { table: ["left", "right"] } };
    expect(parseBuild({ ...small(), ...whole })).toMatchObject(whole);
    expect(parseBuild({ ...small(), paints: { open: { "*": iron, right: iron } } }).paints).toEqual({ open: { "*": iron, right: iron } });
    const pictured = { ...small(), images: { dots }, uvs: { flat: flat() }, paints: { open: { "*": dotted } } };
    expect(parseBuild(pictured)).toEqual(pictured);
    const [one, other] = Object.keys(small().shapes);
    const moving = { ...small(), clips: { hop: { frames: [[1, one], [9, other]], keys: [1, 9] } }, apart: [other] };
    expect(parseBuild(moving)).toEqual(moving);
  });

  it.each<[string, unknown, RegExp]>([
    ["null", null, /not an object/],
    ["a list", [], /not an object/],
    ["another version", { ...small(), v: 2 }, /version/],
    ["no shapes", { ...small(), shapes: undefined }, /shapes/],
    ["empty shapes", { ...small(), shapes: {} }, /shapes/],
    ["shapes of different lengths", { ...small(), shapes: { a: Array(18).fill(0), b: Array(21).fill(0) } }, /"b".*21.*18/],
    ["a shape cut short", { ...small(), shapes: { a: Array(17).fill(0) } }, /"a"/],
    ["a shape with a missing number", { ...small(), shapes: { a: Array(18).fill(null) } }, /"a"/],
    ["no faces", { ...small(), faces: [] }, /faces/],
    ["clips that are a list", { ...small(), clips: [] }, /clips/],
    ["a clip without frames", { ...small(), clips: { hop: {} } }, /"hop" needs frames/],
    ["a second scene with a shape that is not there", { ...small(), apart: ["nothing"] }, /apart/],
    ["a second scene with every shape", { ...small(), apart: Object.keys(small().shapes) }, /apart/],
    ["a face with 2 vertices", { ...small(), faces: [[0, 1]] }, /face 0/],
    ["a face past the last vertex", { ...small(), faces: [[0, 1, 2], [0, 1, 6]] }, /face 1/],
    ["no groups", { ...small(), groups: undefined }, /groups/],
    ["a group past the last face", { ...small(), groups: { left: [2] } }, /"left"/],
    ["edge groups that are a list", { ...small(), edgeGroups: [] }, /edgeGroups/],
    ["an edge group that is not a list", { ...small(), edgeGroups: { seam: 1 } }, /"seam"/],
    ["an edge with 3 ends", { ...small(), edgeGroups: { seam: [[0, 1, 2]] } }, /"seam"/],
    ["an edge past the last vertex", { ...small(), edgeGroups: { seam: [[1, 6]] } }, /"seam"/],
    ["an edge that no face has", { ...small(), edgeGroups: { seam: [[1, 2], [0, 2]] } }, /"seam"/],
    ["an edge with ends that are text", { ...small(), edgeGroups: { seam: [["1", "2"]] } }, /"seam"/],
    ["an edge with ends that are lists", { ...small(), edgeGroups: { seam: [[[1], [2]]] } }, /"seam"/],
    ["an edge that is there twice", { ...small(), edgeGroups: { seam: [[1, 2], [2, 1]] } }, /"seam".*more than once/],
    ["vertex groups that are null", { ...small(), vertexGroups: null }, /vertexGroups/],
    ["a vertex group past the last vertex", { ...small(), vertexGroups: { tips: [6] } }, /"tips"/],
    ["a name for faces and edges", { ...small(), edgeGroups: { left: [[1, 2]] } }, /"left".*more than one/],
    ["a name for edges and vertices", { ...small(), edgeGroups: { a: [[1, 2]] }, vertexGroups: { a: [1] } }, /"a".*more than one/],
    ["modifier parts that are a list", { ...small(), byModifier: [] }, /byModifier/],
    ["modifier parts of a shape it does not have", { ...small(), byModifier: { shut: ["right"] } }, /byModifier.*"shut"/],
    ["modifier parts that are not a list", { ...small(), byModifier: { open: "right" } }, /byModifier.*"open"/],
    ["modifier parts without a group", { ...small(), byModifier: { open: [] } }, /byModifier.*"open"/],
    ["modifier parts in an unknown group", { ...small(), byModifier: { open: ["middle"] } }, /byModifier.*"middle"/],
    ["modifier parts that are edges", { ...smallGrouped(), byModifier: { open: ["seam"] } }, /byModifier.*"seam"/],
    ["modifier parts in a group every object has", { ...small(), byModifier: { open: ["constructor"] } }, /byModifier.*"constructor"/],
    ["a cage that is a list", { ...smallMirrored(), cage: [] }, /cage/],
    ["a cage of a shape it does not have", { ...smallMirrored(), cage: { shut: ["left"] } }, /cage.*"shut"/],
    ["a cage without a group", { ...smallMirrored(), cage: { open: [] } }, /cage.*"open"/],
    ["a cage in an unknown group", { ...smallMirrored(), cage: { open: ["middle"] } }, /cage.*"middle"/],
    ["a cage in a shape where no modifier makes anything", { ...small(), cage: { open: ["left"] } }, /cage.*"open".*byModifier/],
    ["a cage in front that is not true", { ...smallMirrored(), cage: { open: ["left"] }, cageInFront: false }, /cageInFront/],
    ["a cage in front without a cage", { ...smallMirrored(), cageInFront: true }, /cageInFront/],
    ["a cage that the modifier also makes", { ...smallMirrored(), cage: { open: ["right"] } }, /cage.*"open".*byModifier/],
    ["smooth that is an object", { ...small(), smooth: { open: true } }, /smooth/],
    ["no smooth shapes in the list", { ...small(), smooth: [] }, /smooth/],
    ["a smooth shape twice", { ...small(), smooth: ["open", "open"] }, /smooth/],
    ["a smooth shape it does not have", { ...small(), smooth: ["shut"] }, /smooth.*"shut"/],
    ["a group of clay it does not have", { ...small(), clayGroups: ["shut"] }, /clayGroups.*"shut"/],
    ["wire of a shape it does not have", { ...small(), wire: { shut: ["right"] } }, /wire.*"shut"/],
    ["wire in an unknown group", { ...small(), wire: { open: ["middle"] } }, /wire.*"middle"/],
    ["no groups of clay in the list", { ...small(), clayGroups: [] }, /clayGroups/],
    ["no clay shapes in the list", { ...small(), clay: [] }, /clay/],
    ["a clay shape it does not have", { ...small(), clay: ["shut"] }, /clay.*"shut"/],
    ["a smooth shape every object has", { ...small(), smooth: ["constructor"] }, /smooth.*"constructor"/],
    ["seams that are a list", { ...smallGrouped(), seams: [] }, /seams/],
    ["seams of a shape it does not have", { ...smallGrouped(), seams: { shut: ["seam"] } }, /seams.*"shut"/],
    ["seams without a group", { ...smallGrouped(), seams: { open: [] } }, /seams.*"open"/],
    ["seams that are faces", { ...smallGrouped(), seams: { open: ["left"] } }, /seams.*"left"/],
    ["seams in a build without edge groups", { ...small(), seams: { open: ["seam"] } }, /seams.*"seam"/],
    ["a way between shapes that is a list", { ...small(), between: [] }, /between/],
    ["a way from a shape that is a list", { ...small(), between: { folded: ["open"] } }, /between.*"folded"/],
    ["a way without shapes on it", { ...small(), between: { folded: { open: [] } } }, /between "folded" and "open"/],
    ["a way from a shape it does not have", { ...small(), between: { shut: { open: ["folded"] } } }, /between.*"shut"/],
    ["a way to a shape it does not have", { ...small(), between: { folded: { shut: ["open"] } } }, /between.*"shut"/],
    ["a way through a shape it does not have", { ...small(), between: { folded: { open: ["half"] } } }, /between.*"half"/],
    ["objects that are not a list", { ...small(), objects: { left: 1 } }, /objects/],
    ["no objects in the list", { ...small(), objects: [] }, /objects/],
    ["an object twice", { ...small(), objects: ["left", "left"] }, /objects/],
    ["an object that is no group of faces", { ...smallGrouped(), objects: ["left", "seam"] }, /"seam"/],
    ["object groups that are a list", { ...small(), objects: ["left"], objectGroups: ["left"] }, /object groups/],
    ["object groups with a rig", { ...small(), objects: ["table"], objectGroups: { table: ["left"] }, rig: { object: "rig", body: "body", bones: ["right"] } }, /object groups and a rig/],
    ["groups of no object", { ...small(), objects: ["left"], objectGroups: { table: ["right"] } }, /"table"/],
    ["an object of groups with the name of a group", { ...small(), objects: ["left"], objectGroups: { left: ["left", "right"] } }, /"left"/],
    ["an object of an unknown group", { ...small(), objects: ["table"], objectGroups: { table: ["left", "middle"] } }, /"middle"/],
    ["an object of no groups", { ...small(), objects: ["table"], objectGroups: { table: [] } }, /"table"/],
    ["a group in two objects", { ...small(), objects: ["table", "right"], objectGroups: { table: ["left", "right"] } }, /"right"/],
    ["an object that is not a name", { ...small(), objects: [0] }, /object 0/],
    ["images that are a list", { ...small(), images: [] }, /images/],
    ["an image that is an address", { ...small(), images: { dots: "dots.png" } }, /image "dots"/],
    ["images of different sizes", { ...small(), images: { dots, large: { ...dots, size: 2, pixels: "AAAAAA==" } } }, /same size/],
    ["uvs that are a list", { ...small(), uvs: [] }, /uvs/],
    ["a UV map with a face too few", { ...small(), uvs: { flat: flat().slice(1) } }, /UV map "flat"/],
    ["a UV map with a corner too few", { ...small(), uvs: { flat: [flat()[0].slice(2), ...flat().slice(1)] } }, /UV map "flat"/],
    ["a paint with an unknown image", { ...small(), images: { dots }, uvs: { flat: flat() }, paints: { open: { "*": { ...dotted, image: "stripes" } } } }, /"stripes"/],
    ["a paint with an unknown UV map", { ...small(), images: { dots }, uvs: { flat: flat() }, paints: { open: { "*": { ...dotted, uv: "round" } } } }, /"round"/],
    ["a paint with an image in a build without any", { ...small(), paints: { open: { "*": dotted } } }, /"dots"/],
    ["paints that are a list", { ...small(), paints: [] }, /paints/],
    ["paints of a shape it does not have", { ...small(), paints: { shut: { "*": iron } } }, /paints.*"shut"/],
    ["paints of a shape every object has", { ...small(), paints: { constructor: { "*": iron } } }, /paints.*"constructor"/],
    ["paints of a shape without a paint", { ...small(), paints: { open: {} } }, /paints.*"open"/],
    ["paints of a shape that are a paint", { ...small(), paints: { open: iron } }, /paints.*"open"/],
    ["a paint for an unknown group", { ...small(), paints: { open: { middle: iron } } }, /paints.*"middle"/],
    ["a paint for a group of edges", { ...smallGrouped(), paints: { open: { seam: iron } } }, /paints.*"seam"/],
    ["a paint without a color", { ...small(), paints: { open: { "*": { metallic: 1, roughness: 0.2 } } } }, /paint of "\*" in "open".*color/],
    ["a paint with a number that is too large", { ...small(), paints: { open: { left: { ...iron, roughness: 2 } } } }, /paint of "left" in "open".*roughness/],
  ])("throws a readable error for %s", (_name, value, message) => {
    expect(() => parseBuild(value)).toThrow(message);
  });
});

describe("blendShapes", () => {
  const { shapes, ...rest } = small();
  // On the way from folded to open, the right square stands up straight.
  const up = [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 1, 0, 1, 1, 1, 1];
  const turning: Build = { ...rest, shapes: { ...shapes, up }, between: { folded: { open: ["up"] } } };
  const tip = (positions: ArrayLike<number>) => [positions[12], positions[14]];

  it("goes straight from one shape to the other", () => {
    expect(tip(blendShapes(small(), "folded", "open", 0.5))).toEqual([1.5, 0]);
    expect([...blendShapes(small(), "folded", "open", 0)]).toEqual(small().shapes.folded);
    expect([...blendShapes(small(), "folded", "open", 1)]).toEqual(small().shapes.open);
    expect([...blendShapes(small(), "open", "open", 0.3)]).toEqual(small().shapes.open);
  });

  it("passes through the shapes in between, there and back", () => {
    const build = parseBuild(turning);
    expect([0, 0.25, 0.5, 0.75, 1].map((mix) => tip(blendShapes(build, "folded", "open", mix)))).toEqual([[1, 0], [1, 0.5], [1, 1], [1.5, 0.5], [2, 0]]);
    expect([0, 0.25, 0.5, 1].map((mix) => tip(blendShapes(build, "open", "folded", mix)))).toEqual([[2, 0], [1.5, 0.5], [1, 1], [1, 0]]);
    expect(tip(blendShapes(build, "up", "open", 0.5))).toEqual([1.5, 0.5]);
  });
});

describe("seamEdges", () => {
  it("gives the edges that are a seam in a shape", () => {
    const build = parseBuild({ ...smallGrouped(), seams: { open: ["seam", "rim"] } });
    expect(seamEdges(build, "open")).toEqual([[1, 2], [0, 1], [4, 1]]);
    expect(seamEdges(build, "folded")).toEqual([]);
    expect(seamEdges(small(), "open")).toEqual([]);
  });

  it("gives only those of some faces, when it gets faces", () => {
    const build = parseBuild({ ...smallGrouped(), seams: { open: ["seam", "rim"] } });
    expect(seamEdges(build, "open", build.groups.left)).toEqual([[1, 2], [0, 1]]);
  });
});

describe("shapePositions", () => {
  it("returns x, y, z for every vertex, and throws for an unknown shape", () => {
    expect([...shapePositions(small(), "open")]).toEqual(small().shapes.open);
    expect(() => shapePositions(real, "chair")).toThrow(/"chair"/);
    expect(() => shapePositions(real, "constructor")).toThrow(/"constructor"/);
  });
});

describe("boxRound", () => {
  const rounded = (box: ReturnType<typeof boxRound>) => box && [box.min, box.max].map((corner) => corner.map((value) => Math.round(value * 1000) / 1000));

  it("goes around every shape, or round groups of faces as they are in one", () => {
    expect(rounded(boxRound(real))).toEqual([[-1, -0.6, 0], [1, 0.6, 1.4]]);
    expect(rounded(boxRound(real, { shape: "slab", groups: ["feet"] }))).toEqual([[-1, -0.6, 0.7], [1, 0.6, 0.7]]);
    expect(rounded(boxRound(real, { shape: "table", groups: ["feet", "slab_sides"] }))).toEqual([[-1, -0.6, 0], [1, 0.6, 0.8]]);
  });

  it("is null for groups without faces", () => {
    // A shape of another scene has a box of its own.
    const two = { ...real, shapes: { ...real.shapes, far: Array.from(real.shapes.table, (value) => value * 10) }, apart: ["far"] };
    expect(rounded(boxRound(two))).toEqual([[-1, -0.6, 0], [1, 0.6, 1.4]]);
    expect(rounded(boxRound(two, undefined, true))?.[1]).toEqual([10, 6, 8]);
    expect(boxRound({ ...real, groups: { ...real.groups, none: [] } }, { shape: "slab", groups: ["none"] })).toBeNull();
  });
});

describe("mixPositions", () => {
  it("gives one shape at 0, the other at 1 and half way at 0.5", () => {
    const out = new Float32Array(slab.length);
    expect(mixPositions(slab, bench, 0, out)).toBe(out);
    expect(out).toEqual(slab);
    expect(mixPositions(slab, bench, 1, out)).toEqual(bench);
    mixPositions(slab, bench, 0.5, out);
    out.forEach((value, i) => expect(value).toBeCloseTo((slab[i] + bench[i]) / 2, 6));
  });
});

describe("drawnFaces", () => {
  it("leaves out folded faces", () => {
    const build = small();
    expect(drawnFaces(build, build.shapes.folded)).toEqual([0]);
    expect(drawnFaces(build, build.shapes.open)).toEqual([0, 1]);
  });

  // The solution script prints the same counts for the meshes Blender builds.
  it("finds as many faces as Blender builds", () => {
    expect(drawnFaces(real, slab)).toHaveLength(30);
    expect(drawnFaces(real, table)).toHaveLength(46);
    expect(drawnFaces(real, bench)).toHaveLength(54);
  });
});

describe("drawnEdges", () => {
  it("draws the side two faces share once", () => {
    const build = small();
    expect(drawnEdges(build, build.shapes.folded)).toHaveLength(4);
    expect(drawnEdges(build, build.shapes.open)).toHaveLength(7);
  });

  // A closed mesh made only of quads has exactly twice as many edges as faces.
  it.each([
    ["slab", slab, 60],
    ["table", table, 92],
    ["bench", bench, 108],
  ])("%s: draws every edge once and none without length", (_name, positions, count) => {
    const edges = drawnEdges(real, positions);
    expect(edges).toHaveLength(count);
    for (const [a, b] of edges) expect(place(positions, a)).not.toBe(place(positions, b));
    const places = edges.map(([a, b]) => [place(positions, a), place(positions, b)].sort().join("|"));
    expect(new Set(places).size).toBe(count);
  });
});

describe("edgeSides", () => {
  it("gives every edge of a closed mesh the two faces that meet there, also beside a folded part", () => {
    for (const positions of [slab, table, bench]) {
      for (const { edge, faces } of edgeSides(real, positions)) expect(faces, edge.join()).toHaveLength(2);
    }
  });
});

describe("silhouette", () => {
  const outline = (positions: Float32Array, eye: [number, number, number]) => silhouette(real, positions, edgeSides(real, positions), eye);
  const heights = (edges: [number, number][]) => new Set(edges.flat().map((vertex) => slab[vertex * 3 + 2].toFixed(1)));

  it("is the rim of the top when seen from straight above, and of the underside from straight below", () => {
    // 3 pieces along each of the 4 sides
    const above = outline(slab, [0, 0, 5]);
    expect(above).toHaveLength(12);
    expect(heights(above)).toEqual(new Set(["0.8"]));
    const below = outline(slab, [0, 0, -5]);
    expect(below).toHaveLength(12);
    expect(heights(below)).toEqual(new Set(["0.7"]));
  });

  it("runs around the far side of the top and the near side of the underside from a corner", () => {
    const edges = outline(slab, [5, -5, 5]);
    expect(edges).toHaveLength(14); // 6 on top, 6 underneath and the 2 corners that join them
    expect(heights(edges)).toEqual(new Set(["0.7", "0.8"]));
  });

  it("has every edge with one face, because a mesh with an open side ends there", () => {
    // The slab without its top: 12 edges around the hole, wherever the eye is.
    const open = drawnFaces(real, slab).filter((face) => faceNormal(real.faces[face], slab)[2] <= 0);
    const sides = edgeSides(real, slab, open);
    const rim = sides.filter(({ faces }) => faces.length === 1).map(({ edge }) => edge);
    expect(rim).toHaveLength(12);
    for (const eye of [[5, -5, 5], [0, 0, 5], [0, 0, -5]] as [number, number, number][]) expect(silhouette(real, slab, sides, eye)).toEqual(expect.arrayContaining(rim));
  });
});

describe("triangles", () => {
  it("splits a face into a fan and remembers which face it was", () => {
    expect(triangles(small(), [1])).toEqual({ index: [1, 4, 5, 1, 5, 2], face: [1, 1] });
  });

  it("covers the bench with real vertices", () => {
    const { index, face } = triangles(real, drawnFaces(real, bench));
    expect(index).toHaveLength(54 * 2 * 3);
    expect(face).toHaveLength(index.length / 3);
    expect(Math.min(...index)).toBeGreaterThanOrEqual(0);
    expect(Math.max(...index)).toBeLessThan(bench.length / 3);
  });
});

describe("triangles of a face with a corner that points inwards", () => {
  /** The front of a wall with a gate that starts at the ground: 4 x 4 m, the gate is 2 m wide and 3 m high. */
  const gate = [[0, 0], [1, 0], [1, 3], [3, 3], [3, 0], [4, 0], [4, 4], [0, 4]];
  const wall = (outline: number[][]) => ({ build: { v: 1, faces: [outline.map((_, i) => i)], groups: { front: [0] }, shapes: {} } as Build, at: outline.flatMap(([x, z]) => [x, 0, z]) });
  const middles = ({ index }: { index: number[] }, at: number[]) =>
    Array.from({ length: index.length / 3 }, (_, i) => [0, 2].map((axis) => index.slice(i * 3, i * 3 + 3).reduce((sum, vertex) => sum + at[vertex * 3 + axis], 0) / 3));
  const area = ({ index }: { index: number[] }, at: number[]) =>
    Array.from({ length: index.length / 3 }, (_, i) => index.slice(i * 3, i * 3 + 3).map((vertex) => [at[vertex * 3], at[vertex * 3 + 2]]))
      .reduce((sum, [a, b, c]) => sum + Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2, 0);

  it("leaves the gate open", () => {
    for (const outline of [gate, [...gate].reverse()]) {
      const { build, at } = wall(outline);
      const split = triangles(build, [0], at);
      expect(split.face).toHaveLength(6);
      expect(area(split, at)).toBeCloseTo(4 * 4 - 2 * 3);
      for (const [x, z] of middles(split, at)) expect(x > 1 && x < 3 && z < 3).toBe(false);
    }
  });

  it("keeps the number of triangles when the gate is folded, and ends for a face that crosses itself", () => {
    const folded = wall(gate.map(([x, z], i) => (i > 0 && i < 5 ? [0, 0] : [x, z])));
    expect(triangles(folded.build, [0], folded.at).face).toHaveLength(6);
    expect(area(triangles(folded.build, [0], folded.at), folded.at)).toBeCloseTo(16);
    const crossed = wall([[0, 0], [2, 2], [2, 0], [0, 2], [1, 3]]);
    expect(triangles(crossed.build, [0], crossed.at).index).toHaveLength(9);
  });

  it("splits a face without such a corner into the same fan", () => {
    const { build, at } = wall([[0, 0], [2, 0], [3, 1], [2, 2], [0, 2]]);
    expect(triangles(build, [0], at)).toEqual(triangles(build, [0]));
  });
});

describe("groupFaces", () => {
  it("joins the faces of the groups it is given", () => {
    expect(groupFaces(real, ["feet"]).size).toBe(4);
    expect(groupFaces(real, ["feet", "leg_sides", "feet"]).size).toBe(20);
    expect(groupFaces(real, []).size).toBe(0);
  });

  it("throws for an unknown group", () => {
    expect(() => groupFaces(real, ["feet", "wheels"])).toThrow(/"wheels"/);
    expect(() => groupFaces(real, ["toString"])).toThrow(/"toString"/);
  });

  it("the real groups hold every face exactly once", () => {
    const sizes = Object.fromEntries(Object.entries(real.groups).map(([name, faces]) => [name, faces.length]));
    expect(sizes).toEqual({ top: 6, back_top: 3, under: 5, feet: 4, leg_sides: 16, slab_sides: 12, backrest_sides: 8 });
    expect(groupFaces(real, Object.keys(real.groups)).size).toBe(real.faces.length);
  });
});

describe("hasGroup", () => {
  it("finds a group of any kind, also in a build without edge and vertex groups", () => {
    for (const name of ["left", "seam", "tips"]) expect(hasGroup(smallGrouped(), name), name).toBe(true);
    for (const name of ["seam", "tips", "constructor"]) expect(hasGroup(small(), name), name).toBe(false);
  });
});

describe("movedEdges", () => {
  it("finds the leg edges between the slab and the table", () => {
    const edges = movedEdges(real, slab, table);
    expect(edges).toHaveLength(4 * 8); // each leg: 4 upright edges and 4 around the foot
    for (const [a, b] of edges) expect(Math.min(table[a * 3 + 2], table[b * 3 + 2])).toBeLessThan(0.69);
  });

  it("finds nothing when the shapes are the same", () => {
    expect(movedEdges(real, table, table)).toEqual([]);
  });

  it("leaves out an edge that lies on a line of the shape it starts from, where dashes would only cover that line", () => {
    // A square, and the same square cut in two: the cut is folded onto the left side at first.
    const build = parseBuild({
      v: 1,
      faces: [[0, 1, 2, 3], [1, 4, 5, 2]],
      groups: { all: [0, 1] },
      shapes: {
        whole: [0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0],
        cut: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0],
      },
    });
    expect(movedEdges(build, shapePositions(build, "whole"), shapePositions(build, "cut"))).toEqual([[1, 2]]);
  });
});

describe("movedFaces", () => {
  it("finds the four feet between the slab and the table, and where each one goes", () => {
    const moves = movedFaces(real, slab, table);
    expect(moves).toHaveLength(4);
    for (const { from, to } of moves) {
      expect(from[2]).toBeCloseTo(0.7, 4);
      expect(to[2]).toBeCloseTo(0, 4);
      expect([to[0], to[1]]).toEqual([from[0], from[1]]);
      expect(Math.abs(from[0])).toBeCloseTo(0.925, 4);
    }
  });

  it("is empty when nothing moves", () => {
    expect(movedFaces(real, slab, slab)).toEqual([]);
  });

  it("has one arrow for a model of many faces that moves as a whole, and one for each face of a small one", () => {
    const strip = (faces: number, moved: number) => {
      const flat = (up: number) => Array.from({ length: faces + 1 }, (_, i) => [i, 0, up, i, 1, up]).flat();
      const build = parseBuild({
        v: 1,
        faces: Array.from({ length: faces }, (_, i) => [2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1]),
        groups: { all: Array.from({ length: faces }, (_, i) => i) },
        shapes: { before: flat(0), after: flat(moved) },
      });
      return movedFaces(build, shapePositions(build, "before"), shapePositions(build, "after"));
    };
    expect(strip(10, 2)).toHaveLength(10);
    expect(strip(50, 2)).toEqual([{ from: [25, 0.5, 0], to: [25, 0.5, 2] }]);
    expect(strip(50, 0)).toEqual([]);
  });
});

describe("selectionAt", () => {
  const { feet } = real.groups;
  const amounts = (from: string[], to: string[], mix: number) => {
    const selection = selectionAt(real, from, to, mix);
    return feet.map((face) => selection.get(face) ?? 0);
  };

  it("adds the faces one after another", () => {
    expect(amounts([], ["feet"], 0)).toEqual([0, 0, 0, 0]);
    expect(amounts([], ["feet"], 0.25)).toEqual([1, 0, 0, 0]);
    expect(amounts([], ["feet"], 0.625)).toEqual([1, 1, 0.5, 0]);
    expect(amounts([], ["feet"], 1)).toEqual([1, 1, 1, 1]);
  });

  it("keeps what stays selected and fades what does not", () => {
    expect(amounts(["feet"], ["feet"], 0.5)).toEqual([1, 1, 1, 1]);
    expect(amounts(["feet"], [], 0.25)).toEqual([0.75, 0.75, 0.75, 0.75]);
  });
});

describe("surface", () => {
  it("has every corner once, with the drawn faces that meet there, also beside a folded part", () => {
    // A closed mesh made only of quads has 2 more corners than faces.
    for (const [positions, corners] of [[slab, 32], [table, 48], [bench, 56]] as const) {
      const { faces, corners: found, sides } = surface(real, positions);
      expect(faces).toEqual(drawnFaces(real, positions));
      expect(sides).toEqual(edgeSides(real, positions));
      expect(found).toHaveLength(corners);
      expect(new Set(found.map(({ vertex }) => place(positions, vertex))).size).toBe(corners);
      expect(found.flatMap((corner) => corner.faces)).toHaveLength(faces.length * 4);
    }
  });
});

describe("modifierFaces", () => {
  it("gives the faces a modifier makes in a shape, and none where the build says nothing", () => {
    expect(modifierFaces(smallMirrored(), "open")).toEqual(new Set([1]));
    expect(modifierFaces(smallMirrored(), "folded")).toEqual(new Set());
    expect(modifierFaces(small(), "open")).toEqual(new Set());
    expect(modifierFaces(small(), "constructor")).toEqual(new Set());
  });
});

describe("surface without some faces", () => {
  const build = small();
  const { open } = build.shapes;

  it("leaves out their edges and corners, but not the ones they share with other faces", () => {
    const { faces, sides, corners } = surface(build, open, new Set([1]));
    expect(faces).toEqual([0]);
    expect(sides.map(({ edge }) => edge)).toEqual([[0, 1], [1, 2], [2, 3], [3, 0]]);
    expect(sides.every((side) => side.faces.join() === "0")).toBe(true);
    expect(corners.map(({ vertex }) => vertex)).toEqual([0, 1, 2, 3]);
    expect(corners.every((corner) => corner.faces.join() === "0")).toBe(true);
  });

  it("is the whole surface when nothing is left out", () => {
    expect(surface(build, open, new Set())).toEqual(surface(build, open));
  });
});

describe("edgeLines", () => {
  const build = small();
  const sides = edgeSides(build, build.shapes.open);
  const none = new Set<number>();
  const right = new Set([1]);
  /** the edges that only the right square has */
  const outer = [[1, 4], [4, 5], [5, 2]];
  const all = sides.map(({ edge }) => edge);
  const rest = all.filter(([a, b]) => !outer.some(([c, d]) => a === c && b === d));

  it("draws every edge when no face is plain", () => {
    expect(edgeLines(sides, none, none)).toEqual({ steady: all, leaving: [], arriving: [] });
  });

  it("draws no line that only plain faces have, and keeps the one where they meet another face", () => {
    expect(rest).toHaveLength(4);
    expect(edgeLines(sides, right, right)).toEqual({ steady: rest, leaving: [], arriving: [] });
  });

  it("names the lines that go and the ones that come on the way from one look to another", () => {
    expect(edgeLines(sides, none, right)).toEqual({ steady: rest, leaving: outer, arriving: [] });
    expect(edgeLines(sides, right, none)).toEqual({ steady: rest, leaving: [], arriving: outer });
  });
});

describe("a cage", () => {
  const caged = (): Build => ({ ...smallMirrored(), cage: { open: ["left"] }, smooth: ["open"] });

  it("is read with the surface that the modifier makes of it", () => {
    const build = parseBuild(caged());
    expect([...cageFaces(build, "open")]).toEqual([0]);
    expect([...surfaceFaces(build, "open")]).toEqual([1]);
    expect(cageFaces(build, "folded").size).toBe(0);
    expect(surfaceFaces(build, "folded").size).toBe(0);
    // What a Mirror modifier makes lies beside the mesh, and is no surface over a cage.
    expect(surfaceFaces(smallMirrored(), "open").size).toBe(0);
  });

  it("leaves the surface out of what moved", () => {
    const build = caged();
    const [folded, open] = [build.shapes.folded, build.shapes.open];
    expect(movedEdges(build, folded, open)).toHaveLength(3);
    expect(movedEdges(build, folded, open, surfaceFaces(build, "open"))).toEqual([]);
    const lifted = open.map((value, i) => (i % 3 === 2 ? value + 1 : value));
    expect(movedFaces(build, open, lifted)).toHaveLength(2);
    expect(movedFaces(build, open, lifted, surfaceFaces(build, "open"))).toHaveLength(1);
  });
});
