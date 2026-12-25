import { describe, expect, it } from "vitest";
import { parseBuild, type Build } from "./build";
import { facePaints, linearOf, paintNumbers, paintProblem, type Paint } from "./paint";

const iron: Paint = { color: "#7A7D82", metallic: 1, roughness: 0.2 };
const red: Paint = { color: "#FF0000", metallic: 0, roughness: 0.5 };

/** Two squares side by side, in three shapes that only differ in their paints. */
const squares = (paints?: Build["paints"]): Build =>
  parseBuild({
    v: 1,
    faces: [[0, 1, 2, 3], [1, 4, 5, 2]],
    groups: { left: [0], right: [1] },
    shapes: Object.fromEntries(["bare", "one", "two"].map((name) => [name, [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0]])),
    ...(paints && { paints }),
  });

describe("paintProblem", () => {
  it("accepts a color with Metallic and Roughness", () => {
    expect(paintProblem(iron)).toBeNull();
    expect(paintProblem({ color: "#000000", metallic: 0, roughness: 1 })).toBeNull();
  });

  it.each<[string, unknown, RegExp]>([
    ["text", "#7A7D82", /not a paint/],
    ["a list", [iron], /not a paint/],
    ["no color", { metallic: 1, roughness: 0.2 }, /color/],
    ["a color name", { ...iron, color: "grey" }, /color/],
    ["a short Hex code", { ...iron, color: "#777" }, /color/],
    ["small letters", { ...iron, color: "#7a7d82" }, /color/],
    ["no Metallic", { color: "#7A7D82", roughness: 0.2 }, /metallic/],
    ["Metallic above 1", { ...iron, metallic: 1.5 }, /metallic/],
    ["Roughness as text", { ...iron, roughness: "0.2" }, /roughness/],
    ["Roughness that is no number", { ...iron, roughness: NaN }, /roughness/],
    ["something the viewer does not know", { ...iron, glow: 1 }, /glow/],
  ])("says what is wrong with %s", (_name, value, message) => {
    expect(paintProblem(value)).toMatch(message);
  });
});

describe("linearOf", () => {
  it("gives the amounts of light that Blender keeps for a Hex code", () => {
    expect(linearOf("#000000")).toEqual([0, 0, 0]);
    expect(linearOf("#FFFFFF")).toEqual([1, 1, 1]);
    // Blender's own default Base Color, 0.8, shows as E7E7E7.
    expect(linearOf("#E7E7E7")[0]).toBeCloseTo(0.8, 2);
    const [r, g, b] = linearOf("#B5602D");
    expect([r, g, b].map((value) => +value.toFixed(3))).toEqual([0.462, 0.117, 0.026]);
  });
});

describe("facePaints", () => {
  it("is the plain grey everywhere in a build without paints, and in a shape that has none", () => {
    expect(facePaints(squares(), "one")).toEqual([null, null]);
    expect(facePaints(squares({ one: { "*": iron } }), "bare")).toEqual([null, null]);
    // A shape may have the name of something every object has.
    expect(facePaints(squares({ one: { "*": iron } }), "constructor")).toEqual([null, null]);
  });

  it("gives every face the paint of *, and a group its own", () => {
    expect(facePaints(squares({ one: { "*": iron } }), "one")).toEqual([iron, iron]);
    expect(facePaints(squares({ two: { "*": iron, right: red } }), "two")).toEqual([iron, red]);
    expect(facePaints(squares({ two: { right: red } }), "two")).toEqual([null, red]);
  });
});

describe("paintNumbers", () => {
  it("is the color as light, the two numbers, and whether there is a paint", () => {
    expect(paintNumbers(null)).toEqual([0, 0, 0, 0, 0, 0]);
    expect(paintNumbers(red)).toEqual([1, 0, 0, 0, 0.5, 1]);
    expect(paintNumbers(iron).slice(3)).toEqual([1, 0.2, 1]);
  });
});
