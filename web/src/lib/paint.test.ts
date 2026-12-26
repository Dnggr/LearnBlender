import { describe, expect, it } from "vitest";
import { parseBuild, type Build } from "./build";
import { alike, facePaints, imageLayers, imageProblem, KIND, linearOf, mixNumbers, paintNumbers, paintProblem, placeIn, uvAt, type Paint, type Picture } from "./paint";

const iron: Paint = { color: "#7A7D82", metallic: 1, roughness: 0.2 };
const red: Paint = { color: "#FF0000", metallic: 0, roughness: 0.5 };
const box = [-0.5, -0.5, 0, 1, 1, 2];
const clouds: Paint = { pattern: "noise", scale: 5, box, metallic: 1, roughness: 0.2 };
const rust: Paint = { ...clouds, scale: 3, ramp: [[0.45, "#000000"], [0.55, "#FF0000"]] };
const wood: Paint = { pattern: "wave", scale: 5, box, distortion: 5, along: "z", ramp: [[0, "#FF0000"], [1, "#FFFFFF"]], metallic: 0, roughness: 0.8 };

const bricks: Paint = { image: "bricks", uv: "whole", metallic: 0, roughness: 0.8 };
/** Two pixels each way: red and black at the bottom, black and red above. */
const picture: Picture = { size: 2, colors: ["#FF0000", "#000000"], pixels: btoa(String.fromCharCode(0, 1, 1, 0)) };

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

  it("accepts a pattern, with a Color Ramp or without", () => {
    for (const paint of [clouds, rust, wood, { ...wood, ramp: undefined }, { ...rust, ramp: [[0.5, "#000000"], [0.5, "#FFFFFF"]] }]) {
      expect(paintProblem(JSON.parse(JSON.stringify(paint)))).toBeNull();
    }
  });

  it("accepts an image with the UV map it lies on", () => {
    expect(paintProblem(bricks)).toBeNull();
  });

  it("accepts a normal map on a color and on an image", () => {
    expect(paintProblem({ ...iron, normals: "bricks", uv: "whole" })).toBeNull();
    expect(paintProblem({ ...bricks, normals: "bricks" })).toBeNull();
  });

  it.each<[string, unknown, RegExp]>([
    ["an image without a UV map", { image: "bricks", metallic: 0, roughness: 1 }, /uv/],
    ["an image without a name", { ...bricks, image: "" }, /image/],
    ["an image and a color", { ...bricks, color: "#7A7D82" }, /color/],
    ["an image and a pattern", { ...clouds, image: "bricks", uv: "whole" }, /image/],
    ["a color with a UV map", { ...iron, uv: "whole" }, /uv/],
    ["a normal map without a UV map", { ...iron, normals: "bricks" }, /normals and uv together/],
    ["a normal map without a name", { ...bricks, normals: "" }, /normals/],
    ["a pattern with a normal map", { ...clouds, normals: "bricks" }, /normals/],
    ["text", "#7A7D82", /not a paint/],
    ["a list", [iron], /not a paint/],
    ["no color", { metallic: 1, roughness: 0.2 }, /color/],
    ["a color name", { ...iron, color: "gray" }, /color/],
    ["a short Hex code", { ...iron, color: "#777" }, /color/],
    ["small letters", { ...iron, color: "#7a7d82" }, /color/],
    ["no Metallic", { color: "#7A7D82", roughness: 0.2 }, /metallic/],
    ["Metallic above 1", { ...iron, metallic: 1.5 }, /metallic/],
    ["Roughness as text", { ...iron, roughness: "0.2" }, /roughness/],
    ["Roughness that is no number", { ...iron, roughness: NaN }, /roughness/],
    ["something the viewer does not know", { ...iron, glow: 1 }, /glow/],
    ["an unknown pattern", { ...clouds, pattern: "voronoi" }, /voronoi/],
    ["a pattern and a color", { ...clouds, color: "#7A7D82" }, /color/],
    ["a pattern without a scale", { ...clouds, scale: undefined }, /scale/],
    ["a pattern without a box", { pattern: "noise", scale: 5, metallic: 1, roughness: 0.2 }, /box/],
    ["a box with 5 numbers", { ...clouds, box: [0, 0, 0, 1, 1] }, /box/],
    ["a box without a size", { ...clouds, box: [0, 0, 0, 1, 0, 1] }, /box/],
    ["a pattern without Roughness", { pattern: "noise", scale: 5, box, metallic: 1 }, /roughness/],
    ["a ramp with one stop", { ...rust, ramp: [[0.45, "#000000"]] }, /ramp/],
    ["a ramp with three stops", { ...rust, ramp: [[0, "#000000"], [0.5, "#000000"], [1, "#FFFFFF"]] }, /ramp/],
    ["a ramp from right to left", { ...rust, ramp: [[0.55, "#000000"], [0.45, "#FF0000"]] }, /ramp/],
    ["a stop past the end", { ...rust, ramp: [[0, "#000000"], [1.5, "#FF0000"]] }, /ramp/],
    ["a stop with a color name", { ...rust, ramp: [[0, "black"], [1, "#FF0000"]] }, /ramp/],
    ["a stop that is a number", { ...rust, ramp: [0.45, 0.55] }, /ramp/],
    ["noise with a distortion", { ...clouds, distortion: 5 }, /distortion/],
    ["a wave without a distortion", { ...wood, distortion: undefined }, /distortion/],
    ["a wave across", { ...wood, along: "diagonal" }, /along/],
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
  it("is the plain gray everywhere in a build without paints, and in a shape that has none", () => {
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
  it("is nothing but zeros for the plain gray", () => {
    expect(paintNumbers(null)).toEqual(Array(14).fill(0));
  });

  it("has one color twice, with Metallic and Roughness", () => {
    expect(paintNumbers(red)).toEqual([1, 0, 0, 0, 1, 0, 0, 0.5, KIND.color, 0, 0, 1, 0, 0]);
    expect([3, 7].map((at) => paintNumbers(iron)[at])).toEqual([1, 0.2]);
  });

  it("has the pattern with its scale, and the stops of its ramp", () => {
    expect(paintNumbers(clouds).slice(8)).toEqual([KIND.noise, 5, 0, 1, 0, 0]);
    expect(paintNumbers(rust)).toEqual([0, 0, 0, 1, 1, 0, 0, 0.2, KIND.noiseRamp, 3, 0.45, 0.55, 0, 0]);
    expect(paintNumbers(wood)).toEqual([1, 0, 0, 0, 1, 1, 1, 0.8, KIND.waveRamp, 5, 0, 1, 5, 2]);
    // A wave without a ramp shows its values from black to white.
    expect(paintNumbers({ ...wood, ramp: undefined })).toEqual([0, 0, 0, 0, 1, 1, 1, 0.8, KIND.waveRamp, 5, 0, 1, 5, 2]);
  });
});

describe("imageProblem", () => {
  it("accepts a square picture", () => {
    expect(imageProblem(picture)).toBeNull();
    expect(imageProblem({ size: 2, colors: picture.colors, runs: btoa("\0\x03") })).toBeNull();
  });

  it.each<[string, unknown, RegExp]>([
    ["text", "bricks.png", /not a picture/],
    ["no size", { ...picture, size: 0 }, /size/],
    ["no colors", { ...picture, colors: [] }, /colors/],
    ["a color name", { ...picture, colors: ["red", "#000000"] }, /colors/],
    ["more colors than a byte can name", { ...picture, colors: Array(257).fill("#000000") }, /colors/],
    ["pixels that are no base64", { ...picture, pixels: "*" }, /pixels/],
    ["a pixel too few", { ...picture, pixels: btoa(String.fromCharCode(0, 1, 1)) }, /pixels/],
    ["a pixel of a color it does not have", { ...picture, pixels: btoa(String.fromCharCode(0, 1, 1, 2)) }, /pixels/],
    ["both pixels and runs", { ...picture, runs: btoa("\0\x03") }, /either/],
    ["no pixels", { size: 2, colors: picture.colors }, /either/],
    ["runs that are too short", { size: 2, colors: picture.colors, runs: btoa("\0\x02") }, /runs/],
    ["half a run", { size: 2, colors: picture.colors, runs: btoa("\0\x03\0") }, /runs/],
    ["a run of a color it does not have", { size: 2, colors: picture.colors, runs: btoa("\x02\x03") }, /runs/],
    ["something else", { ...picture, url: "bricks.png" }, /url/],
  ])("says what is wrong with %s", (_name, value, message) => {
    expect(imageProblem(value)).toMatch(message);
  });
});

describe("imageLayers", () => {
  it("puts the colors of every pixel in one list, picture after picture, from the bottom row up", () => {
    const green: Picture = { size: 2, colors: ["#00FF00"], pixels: btoa(String.fromCharCode(0, 0, 0, 0)) };
    const { size, count, data } = imageLayers({ red: picture, green })!;
    expect([size, count]).toEqual([2, 2]);
    expect([...data.slice(0, 16)]).toEqual([255, 0, 0, 255, 0, 0, 0, 255, 0, 0, 0, 255, 255, 0, 0, 255]);
    expect([...data.slice(16, 20)]).toEqual([0, 255, 0, 255]);
  });

  it("reads runs of one color as the pixels they stand for", () => {
    const runs: Picture = { size: 2, colors: picture.colors, runs: btoa(String.fromCharCode(0, 0, 1, 1, 0, 0)) };
    expect(imageLayers({ runs })).toEqual(imageLayers({ picture }));
  });

  it("lays a picture over an earlier one, which shows through where nothing was painted", () => {
    const over: Picture = { size: 2, colors: ["#0000FF"], runs: btoa("\0\0\x01\x02"), over: "picture" };
    expect(imageProblem(over)).toBeNull();
    const { data } = imageLayers({ picture, over })!;
    expect([...data.slice(16, 20)]).toEqual([0, 0, 255, 255]);
    expect([...data.slice(20)]).toEqual([...data.slice(4, 16)]);
    expect(imageProblem({ ...over, over: undefined })).toMatch(/runs/);
    expect(imageProblem({ ...picture, over: "red" })).toMatch(/over/);
  });

  it("is nothing for a build without pictures", () => {
    expect(imageLayers(undefined)).toBeNull();
  });
});

describe("a paint with an image", () => {
  const painted = (more: Partial<Build> = {}) =>
    parseBuild({
      ...squares(),
      paints: { one: { "*": bricks } },
      images: { bricks: picture },
      uvs: { whole: [[0, 0, 1, 0, 1, 1, 0, 1], [0, 0, 2, 0, 2, 1, 0, 1]] },
      ...more,
    });

  it("has the place of its picture among the others in its numbers", () => {
    expect(paintNumbers(bricks, 3).slice(8, 10)).toEqual([KIND.image, 3]);
    expect([3, 7].map((at) => paintNumbers(bricks)[at])).toEqual([0, 0.8]);
  });

  it("lies where the UV map puts each corner of a face", () => {
    expect(uvAt(painted(), bricks, 0, 2)).toEqual([1, 1, 0]);
    // The same corner is somewhere else on the face beside it.
    expect(uvAt(painted(), bricks, 1, 2)).toEqual([0, 1, 0]);
    expect(uvAt(painted(), bricks, 1, 4)).toEqual([2, 0, 0]);
  });

  it("slides to another UV map, and fades into another picture", () => {
    expect(alike(bricks, { ...bricks, uv: "other" })).toBe(true);
    expect(alike(bricks, { ...bricks, image: "planks" })).toBe(false);
    expect(alike(bricks, iron)).toBe(false);
  });
});

describe("alike", () => {
  it("is true for paints that turn into each other by their numbers", () => {
    expect(alike(iron, red)).toBe(true);
    expect(alike(rust, { ...rust, scale: 5, ramp: [[0, "#000000"], [1, "#FFFFFF"]] })).toBe(true);
    expect(alike(wood, { ...wood, distortion: 0 })).toBe(true);
    expect(alike(null, null)).toBe(true);
  });

  it("is false for paints that can only fade into each other", () => {
    expect(alike(null, iron)).toBe(false);
    expect(alike(iron, clouds)).toBe(false);
    expect(alike(clouds, rust)).toBe(false);
    expect(alike(rust, wood)).toBe(false);
    expect(alike(wood, { ...wood, along: "x" })).toBe(false);
    expect(alike(rust, { ...rust, box: [0, 0, 0, 1, 1, 1] })).toBe(false);
  });
});

describe("mixNumbers", () => {
  it("goes from one list to the other", () => {
    expect(mixNumbers([0, 10, 1], [1, 20, 1], 0.25)).toEqual([0.25, 12.5, 1]);
    expect(mixNumbers(paintNumbers(rust), paintNumbers(rust), 0.3)).toEqual(paintNumbers(rust));
  });
});

describe("placeIn", () => {
  it("is 0 to 1 across the box of a pattern, and nothing without one", () => {
    expect(placeIn(rust, -0.5, -0.5, 0)).toEqual([0, 0, 0]);
    expect(placeIn(rust, 0.5, 0, 1.5)).toEqual([1, 0.5, 0.75]);
    expect(placeIn(iron, 3, 4, 5)).toEqual([0, 0, 0]);
    expect(placeIn(null, 3, 4, 5)).toEqual([0, 0, 0]);
  });
});
