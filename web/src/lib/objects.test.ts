import { describe, expect, it } from "vitest";
import { edgeSides, parseBuild, shapePositions, silhouette } from "./build";
import { marksParts, objectFaces, objectOutlines, objectSides, picksObjects, type Picking } from "./objects";
import { threeBoxes } from "./objects.fixture";

const pick = (active: string | undefined, ...select: string[]): Picking => ({ mode: "object", select, active });

describe("picksObjects", () => {
  it("is true in Object Mode of a build that names its objects", () => {
    const build = threeBoxes();
    expect(picksObjects(build, { mode: "object" })).toBe(true);
    expect(picksObjects(build, { mode: "edit" })).toBe(false);
    expect(picksObjects({ ...build, objects: undefined }, { mode: "object" })).toBe(false);
  });
});

describe("marksParts", () => {
  it("is true only for a build that names its objects: there orange means that an object is selected", () => {
    const build = threeBoxes();
    expect(marksParts(build)).toBe(true);
    expect(marksParts({ ...build, objects: undefined })).toBe(false);
  });
});

describe("objectOutlines", () => {
  const build = threeBoxes();

  it("gives every object of the build, in its order, with how much it is selected and active", () => {
    expect(objectOutlines(build, pick("blue", "red", "blue"), pick("blue", "red", "blue"), 0)).toEqual([
      { name: "red", amount: 1, active: 0 },
      { name: "blue", amount: 1, active: 1 },
      { name: "yellow", amount: 0, active: 0 },
    ]);
  });

  it("has no active object when the frame names none", () => {
    const all = objectOutlines(build, pick(undefined, "red", "blue", "yellow"), pick(undefined, "red", "blue", "yellow"), 0.5);
    expect(all.map(({ amount, active }) => [amount, active])).toEqual([[1, 0], [1, 0], [1, 0]]);
  });

  it("fades between two selections, and an object that stays selected changes its colour", () => {
    const [red, blue, yellow] = objectOutlines(build, pick("blue", "red", "blue"), pick("red", "red", "yellow"), 0.25);
    expect(red).toEqual({ name: "red", amount: 1, active: 0.25 });
    // What leaves or joins keeps the colour it has while it is there.
    expect(blue).toEqual({ name: "blue", amount: 0.75, active: 1 });
    expect(yellow).toEqual({ name: "yellow", amount: 0.25, active: 0 });
  });

  it("outlines nothing in Edit Mode, where the selection names parts of the mesh", () => {
    const edit: Picking = { mode: "edit", select: ["red"] };
    expect(objectOutlines(build, edit, edit, 0).every(({ amount }) => amount === 0)).toBe(true);
    expect(objectOutlines(build, pick("red", "red"), edit, 0.5)[0]).toEqual({ name: "red", amount: 0.5, active: 1 });
  });

  it("is empty for a build without objects", () => {
    expect(objectOutlines({ ...build, objects: undefined }, pick("red", "red"), pick("red", "red"), 0)).toEqual([]);
  });
});

describe("objectSides", () => {
  it("draws one outline around an object of several groups, and none between them", () => {
    const { red, ...others } = threeBoxes().groups;
    const build = parseBuild({ ...threeBoxes(), groups: { ...others, lid: [red[1]], rest: red.filter((face) => face !== red[1]) }, objects: ["crate", "blue"], objectGroups: { crate: ["lid", "rest"] } });
    expect(objectFaces(build, "crate").toSorted((a, b) => a - b)).toEqual(red);
    expect(objectFaces(build, "blue")).toEqual(others.blue);
    const positions = shapePositions(build, "row");
    const sides = objectSides(build, edgeSides(build, positions), "crate");
    expect(sides).toHaveLength(12);
    expect(sides.every(({ faces }) => faces.length === 2)).toBe(true);
    // From the front only the front is seen, so its upper edge is in the outline. The one behind it is not.
    expect(silhouette(build, positions, sides, [0.5, -50, 0.5])).toHaveLength(4);
  });

  it("keeps the edges of one object, with only its own faces, also where another object touches it", () => {
    const build = parseBuild(threeBoxes());
    for (const shape of ["row", "stacked"]) {
      const positions = shapePositions(build, shape);
      const sides = objectSides(build, edgeSides(build, positions), "blue");
      expect(sides).toHaveLength(12);
      for (const side of sides) {
        expect(side.faces).toHaveLength(2);
        expect(side.faces.every((face) => build.groups.blue.includes(face))).toBe(true);
      }
      // From straight above the outline of a box is the rim of its top.
      const top = shape === "row" ? 1 : 2;
      const seen = silhouette(build, positions, sides, [shape === "row" ? 2.5 : 0.5, 0.5, 50]);
      expect(seen).toHaveLength(4);
      for (const edge of seen) for (const vertex of edge) expect(positions[vertex * 3 + 2]).toBe(top);
    }
  });
});
