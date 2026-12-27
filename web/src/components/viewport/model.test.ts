import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { parseBuild, type Build } from "../../lib/build";
import { canShow } from "../../lib/canShow";
import { buildUrl, exerciseFrame, frameForStep, type Frame } from "../../lib/frames";
import { getLesson, LESSONS } from "../../lib/allLessons";
import type { Lesson } from "../../lib/lessons";
import { threeBoxes } from "../../lib/objects.fixture";
import { buildTimeline, stepChange } from "../../lib/timeline";
import { KIND } from "../../lib/paint";
import { EDGE_WIDTH } from "./drawing";
import { createModel, type Look } from "./model";
import { createRigged } from "./rigged";

const publicDir = fileURLToPath(new URL("../../../public", import.meta.url));
const load = (lesson: Lesson) => parseBuild(JSON.parse(readFileSync(publicDir + buildUrl(lesson), "utf8")));
const lookOf = (frame: Frame): Look => ({ ...frame, outline: frame.mode === "object" });

const modelOf = (build: Build) => {
  const model = createModel(1);
  model.setBuild(build);
  return model;
};

/** What would be drawn: each visible part with its numbers. */
const drawn = (model: ReturnType<typeof createModel>) =>
  (model.group.children as THREE.Mesh[]).map(({ visible, geometry, material }) => {
    if (!visible) return null;
    const { linewidth, uniforms } = material as THREE.ShaderMaterial;
    const numbers = ["position", "selected", "instanceStart", "instanceColorStart"].map((name) => {
      const attribute = geometry.getAttribute(name) as THREE.BufferAttribute | THREE.InterleavedBufferAttribute | undefined;
      return attribute && Array.from("data" in attribute ? attribute.data.array : attribute.array);
    });
    return [(geometry as THREE.InstancedBufferGeometry).instanceCount, linewidth, uniforms?.opacity?.value, uniforms?.growth?.value, ...numbers];
  });

const MIXES = [0, 0.3, 0.5, 0.8, 1];
/** Shows something, and checks that there are faces, or none in an `empty` scene, and that no number got lost on the way. */
const expectDrawn = (model: ReturnType<typeof createModel>, show: () => void, name: string, empty = false) => {
  show();
  const { array } = model.faces.geometry.getAttribute("position");
  expect(array.length > 0, name).toBe(!empty);
  expect(array.every(Number.isFinite), name).toBe(true);
};

describe("createModel", () => {
  // None of these may throw: the viewer calls them in effects, where an error takes the whole page down.
  it.each(LESSONS.map((lesson) => [lesson.id, lesson] as const))("draws every step and action of %s", (_, lesson) => {
    const build = load(lesson);
    const model = createRigged(1);
    model.setBuild(build);
    const ghost = lesson.goal.model;
    model.setGhost(ghost);
    // Only these have a step in which the scene is empty.
    const isEmpty = (shape: string) => ["1-01-look-around", "10-01-reference"].includes(lesson.id) && shape === "empty";
    for (const id of [null, ...lesson.steps.map((step) => step.id)]) {
      const frame = frameForStep(lesson, id);
      const timeline = id === null ? null : stepChange(lesson, id);
      expect(canShow(build, { frame, ghost, timeline }), `${id}`).toBe(true);
      for (const { from, to } of timeline?.actions ?? []) {
        for (const mix of MIXES) expectDrawn(model.body, () => model.show(lookOf(from), lookOf(to), mix), id!, (mix === 0 && isEmpty(from.model)) || (mix === 1 && isEmpty(to.model)));
      }
      expectDrawn(model.body, () => model.show(lookOf(frame)), `${id}`, isEmpty(frame.model));
    }
    const exercise = exerciseFrame(lesson);
    if (exercise) model.show(lookOf(exercise));

    for (const part of lesson.hotspots) {
      const timeline = buildTimeline(lesson, part);
      const frame = frameForStep(lesson, null);
      expect(canShow(build, { frame, ghost, timeline, highlight: part.faces }), part.id).toBe(true);
      model.show({ ...lookOf(frame), highlight: part.faces });
      for (const { from, to } of timeline?.actions ?? []) {
        for (const mix of MIXES) expectDrawn(model.body, () => model.show(lookOf(from), lookOf(to), mix), part.id);
      }
    }
  }, 20_000);

  it("has nothing more to draw for a build without objects", () => {
    expect(modelOf(load(getLesson("2-03-extrude")!)).group.children).toHaveLength(10);
  });

  describe("with objects", () => {
    const build = parseBuild(threeBoxes());
    const look = (more: Partial<Frame> = {}) => lookOf({ model: "row", mode: "object", select: [], view: "above", ...more });
    /** For each object: how wide its line is and its colour, or null when it has none. Seen from in front and above. */
    const rings = (from: Look, to?: Look, mix?: number, of: Build = build) => {
      const model = modelOf(of);
      model.show(from, to, mix);
      const camera = new THREE.PerspectiveCamera();
      camera.position.set(2, -20, 20);
      model.updateOutline(camera);
      const [faces, , , , , whole, , , , , ...rest] = model.group.children as THREE.Mesh[];
      expect(whole.visible, "the line around the whole model").toBe(false);
      expect(Array.from(faces.geometry.getAttribute("selected").array).every((amount) => amount === 0), "no face is orange").toBe(true);
      return of.objects!.map((_, i) => {
        const [mask, line, behind] = rest.slice(i * 3, i * 3 + 3);
        const { linewidth, color } = line.material as unknown as { linewidth: number; color: THREE.Color };
        expect(behind.visible, "the fainter line").toBe(line.visible);
        expect(behind.geometry, "the fainter line").toBe(line.geometry);
        expect(mask.visible, "the mask").toBe(line.visible);
        if (!line.visible) return null;
        expect(mask.geometry.getAttribute("position").count, "a box is 12 triangles").toBe(36);
        return [linewidth, "#" + color.getHexString(), (line.geometry as THREE.InstancedBufferGeometry).instanceCount];
      });
    };

    it("draws a line around each selected object, lighter around the active one", () => {
      // From a corner the rim of a box has six edges.
      expect(rings(look({ select: ["red", "yellow"], active: "yellow" }))).toEqual([[5, "#ed5700", 6], null, [5, "#ff9a2e", 6]]);
      expect(rings(look({ select: ["blue"] }))).toEqual([null, [5, "#ed5700", 6], null]);
    });

    it("covers all of an object of several groups, so that only its rim gets a line", () => {
      const { red, ...others } = build.groups;
      const parts: Build = { ...build, groups: { ...others, lid: red.slice(0, 2), rest: red.slice(2) }, objects: ["crate", "blue"], objectGroups: { crate: ["lid", "rest"] } };
      expect(rings(look({ select: ["crate"], active: "crate" }), undefined, undefined, parts)).toEqual([[5, "#ff9a2e", 6], null]);
    });

    it("draws no line with nothing selected, without the outline, and in Edit Mode", () => {
      expect(rings(look())).toEqual([null, null, null]);
      expect(rings({ ...look({ select: ["red"], active: "red" }), outline: false })).toEqual([null, null, null]);
      const model = modelOf(build);
      model.show(lookOf({ model: "row", mode: "edit", select: ["red"], view: "above" }));
      const [faces, , , , , , , , , ...rest] = model.group.children as THREE.Mesh[];
      expect(rest.every((part) => !part.visible)).toBe(true);
      // There the name is a group of faces, as in every other build.
      expect(Array.from(faces.geometry.getAttribute("selected").array).filter((amount) => amount === 1)).toHaveLength(36);
    });

    it("draws lines and points in Edit Mode only on the object that is edited", () => {
      const model = modelOf(build);
      const [, points, edges] = model.group.children as THREE.Mesh[];
      const linesOf = (more: Partial<Frame>) => {
        model.show(look({ mode: "edit", selectMode: "vertex", ...more }));
        return [(edges.geometry as THREE.InstancedBufferGeometry).instanceCount, points.geometry.getAttribute("position").count];
      };
      expect(linesOf({})).toEqual([36, 24]);
      expect(linesOf({ active: "blue" })).toEqual([12, 8]);
      expect(linesOf({ mode: "object", select: ["blue"], active: "blue" })[0]).toBe(36);
    });

    it("fades the line from one object to another while the objects move", () => {
      const [red, blue, yellow] = rings(look({ select: ["red"], active: "red" }), look({ model: "stacked", select: ["blue"], active: "blue" }), 0.25);
      expect(red).toEqual([3.75, "#ff9a2e", 6]);
      expect(blue).toEqual([1.25, "#ff9a2e", 6]);
      expect(yellow).toBeNull();
    });

    it("makes an open part lighter, because orange is for the selected objects", () => {
      const model = modelOf(build);
      const [faces] = model.group.children as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>[];
      model.show({ ...look({ select: ["red"], active: "red" }), highlight: ["blue"] });
      expect(faces.material.uniforms.mark.value).toBe(1);
      // The part is filled, and the line stays around the selected object.
      expect(Array.from(faces.geometry.getAttribute("selected").array).filter((amount) => amount === 1)).toHaveLength(36);
      model.show(look({ select: ["red"], active: "red" }));
      expect(faces.material.uniforms.mark.value).toBe(0);
    });

    it("takes the lines away with the build", () => {
      const model = modelOf(build);
      model.setBuild(null);
      expect(model.group.children).toHaveLength(10);
    });
  });

  it("keeps an open part orange in a build without objects, where that is how Edit Mode shows faces", () => {
    const lesson = getLesson("2-03-extrude")!;
    const model = modelOf(load(lesson));
    model.show({ ...lookOf(frameForStep(lesson, lesson.steps[0].id)), highlight: ["feet"] });
    const [faces] = model.group.children as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>[];
    expect(faces.material.uniforms.mark.value).toBe(0);
    expect(Array.from(faces.geometry.getAttribute("selected").array).some((amount) => amount === 1)).toBe(true);
  });

  it("lays red over the faces that look inwards, and takes it away part by part", () => {
    const lesson = getLesson("2-03-extrude")!;
    const model = modelOf(load(lesson));
    const plain = { ...lookOf(frameForStep(lesson, lesson.steps[0].id)), select: [] };
    const [faces] = model.group.children as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>[];
    const reds = () => new Set(faces.geometry.getAttribute("inward").array);
    model.show(plain);
    expect(reds()).toEqual(new Set([0]));
    model.show({ ...plain, inwards: ["feet"] });
    expect(reds()).toEqual(new Set([0, 1]));
    model.show({ ...plain, inwards: ["feet"] }, plain, 0.5);
    expect(reds()).toEqual(new Set([0, 0.5]));
  });

  describe("with groups of edges and vertices", () => {
    // 2-03 with the edges around one foot, one of them, and two of its corners.
    const plain = load(getLesson("2-03-extrude")!);
    const foot = plain.faces[plain.groups.feet[0]];
    const loop = foot.map((vertex, i): [number, number] => [vertex, foot[(i + 1) % foot.length]]);
    const build = parseBuild({ ...plain, edgeGroups: { loop, side: [loop[0]] }, vertexGroups: { tips: foot.slice(0, 2) } });
    const look = (more: Partial<Frame>) => lookOf({ model: "slab", mode: "edit", select: [], view: "above", ...more });
    const show = (from: Look, to?: Look, mix?: number) => {
      const model = modelOf(build);
      model.show(from, to, mix);
      return drawn(model);
    };

    it("draws what a selection has been through, and whether it comes all at once", () => {
      const edge = { selectMode: "edge" as const };
      const dropped = show(look({ ...edge, select: ["side"], passed: ["edge", "face"] }));
      expect(dropped).toEqual(show(look(edge)));
      expect(dropped).not.toEqual(show(look({ ...edge, select: ["side"] })));
      const loopAt = (more: Partial<Frame>) => show(look(edge), look({ ...edge, select: ["loop"], ...more }), 0.6);
      expect(loopAt({ together: true })).not.toEqual(loopAt({}));
    });

    it("edge and face mode look alike with nothing selected, and only then", () => {
      expect(show(look({ selectMode: "edge" }))).toEqual(show(look({ selectMode: "face" })));
      expect(show(look({ selectMode: "edge", select: ["feet"] }))).not.toEqual(show(look({ selectMode: "face", select: ["feet"] })));
      expect(show(look({ selectMode: "vertex" }))).not.toEqual(show(look({ selectMode: "edge" })));
    });
  });

  describe("with paints", () => {
    const iron = { color: "#FF0000", metallic: 1, roughness: 0.2 };
    const wood = { color: "#0000FF", metallic: 0, roughness: 0.8 };
    // Two squares side by side, in shapes that only differ in their paints.
    const corners = [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0];
    const plain = { v: 1, faces: [[0, 1, 2, 3], [1, 4, 5, 2]], groups: { left: [0], right: [1] }, shapes: { bare: corners, iron: corners, both: corners } };
    const noise = { pattern: "noise", scale: 5, box: [-1, -1, -1, 4, 2, 2], metallic: 1, roughness: 0.2 };
    const build = parseBuild({
      ...plain,
      shapes: { ...plain.shapes, fine: corners, coarse: corners },
      paints: {
        iron: { "*": iron },
        both: { left: iron, right: wood },
        fine: { "*": { ...noise, ramp: [[0, "#000000"], [1, "#FFFFFF"]] } },
        coarse: { "*": { ...noise, scale: 3, ramp: [[0.45, "#000000"], [0.55, "#FFFFFF"]] } },
      },
    });
    const look = (model: string): Look => lookOf({ model, mode: "object", select: [], view: "above" });
    /** The numbers of an attribute at the first corner of the left and of the right square. */
    const corner = (model: ReturnType<typeof createModel>, name: string) => {
      const attribute = model.faces.geometry.getAttribute(name);
      return [0, 6].map((at) => Array.from(attribute.array.slice(at * attribute.itemSize, (at + 1) * attribute.itemSize)).map((value) => +value.toFixed(3)));
    };
    const material = (model: ReturnType<typeof createModel>) => model.faces.material as THREE.ShaderMaterial;

    it("gives each corner the paint of its face, or none", () => {
      const model = modelOf(build);
      model.show(look("both"));
      expect(corner(model, "firstA")).toEqual([[1, 0, 0, 1], [0, 0, 1, 0]]);
      expect(corner(model, "secondA")).toEqual([[1, 0, 0, 0.2], [0, 0, 1, 0.8]]);
      expect(corner(model, "patternA")).toEqual([[KIND.color, 0, 0, 1], [KIND.color, 0, 0, 1]]);
      expect(model.faces.geometry.getAttribute("firstA").count).toBe(12);
      model.show(look("bare"));
      expect(corner(model, "patternA")).toEqual([[KIND.gray, 0, 0, 0], [KIND.gray, 0, 0, 0]]);
    });

    it("fades from the gray to a paint, and from a color to a pattern", () => {
      const model = modelOf(build);
      model.show(look("bare"), look("iron"), 0.25);
      expect(corner(model, "patternA")).toEqual([[KIND.gray, 0, 0, 0], [KIND.gray, 0, 0, 0]]);
      expect(corner(model, "firstB")).toEqual([[1, 0, 0, 1], [1, 0, 0, 1]]);
      expect(material(model).uniforms.blend.value).toBe(0.25);
      model.show(look("iron"), look("fine"), 0.5);
      expect(corner(model, "patternA")[0][0]).toBe(KIND.color);
      expect(corner(model, "patternB")[0]).toEqual([KIND.noiseRamp, 5, 0, 1]);
      expect(material(model).uniforms.blend.value).toBe(0.5);
      // At rest both are the shape that is shown, and the shader has nothing to blend.
      model.show(look("iron"));
      expect(corner(model, "firstA")).toEqual(corner(model, "firstB"));
      expect(material(model).uniforms.blend.value).toBe(0);
      model.show(look("bare"), look("iron"), 1);
      expect(material(model).uniforms.blend.value).toBe(1);
    });

    it("moves the numbers of a paint to those of one that is alike, without fading", () => {
      const model = modelOf(build);
      // From a color to another: both squares of `both` are a color, as those of `iron` are.
      model.show(look("iron"), look("both"), 0.5);
      expect(corner(model, "firstA")).toEqual([[1, 0, 0, 1], [0.5, 0, 0.5, 0.5]]);
      expect(corner(model, "firstB")).toEqual(corner(model, "firstA"));
      expect(corner(model, "secondA")[1][3]).toBe(0.5);
      expect(material(model).uniforms.blend.value).toBe(0);
      // A pattern that gets larger while its stops move together.
      model.show(look("fine"), look("coarse"), 0.5);
      expect(corner(model, "patternA")[0]).toEqual([KIND.noiseRamp, 4, 0.225, 0.775]);
      expect(corner(model, "patternB")).toEqual(corner(model, "patternA"));
      expect(material(model).uniforms.blend.value).toBe(0);
      model.show(look("fine"), look("coarse"), 1);
      expect(corner(model, "patternA")[0]).toEqual([KIND.noiseRamp, 3, 0.45, 0.55]);
    });

    it("lays a pattern on the model by the box of its paint", () => {
      const model = modelOf(build);
      model.show(look("fine"));
      // The first corner of the left square is at 0, 0, 0 and that of the right square at 1, 0, 0. The box starts at -1.
      expect(corner(model, "placeA")).toEqual([[0.25, 0.5, 0.5], [0.5, 0.5, 0.5]]);
      expect(corner(model, "placeB")).toEqual(corner(model, "placeA"));
      model.show(look("iron"));
      expect(corner(model, "placeA")).toEqual([[0, 0, 0], [0, 0, 0]]);
    });

    it("lays a picture on each face by its own place in the UV map, and slides it to another map", () => {
      const pixel = (color: string) => ({ size: 1, colors: [color], pixels: "AA==" });
      const image = (name: string, uv = "near") => ({ "*": { image: name, uv, metallic: 0, roughness: 1 } });
      const model = modelOf(
        parseBuild({
          v: 1,
          faces: [[0, 1, 2, 3], [1, 4, 5, 2]],
          groups: { left: [0], right: [1] },
          shapes: Object.fromEntries(["one", "moved", "other"].map((name) => [name, [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0]])),
          images: { black: pixel("#000000"), white: pixel("#FFFFFF") },
          uvs: { near: [[0, 0, 1, 0, 1, 1, 0, 1], [0, 0, 1, 0, 1, 1, 0, 1]], far: [[2, 0, 3, 0, 3, 1, 2, 1], [0, 0, 1, 0, 1, 1, 0, 1]] },
          paints: { one: image("white"), moved: image("white", "far"), other: image("black") },
        }),
      );
      const [faces] = model.group.children as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>[];
      expect(faces.material.uniforms.pictures.value.image).toMatchObject({ width: 1, height: 1, depth: 2 });
      const of = (name: string, corner: number, size: number) => Array.from(faces.geometry.getAttribute(name).array).slice(corner * size, (corner + 1) * size);
      const look = (name: string) => lookOf({ model: name, mode: "object", select: [], view: "above" });
      model.show(look("one"));
      expect(of("patternA", 0, 4).slice(0, 2)).toEqual([KIND.image, 1]);
      // Corner 1 of the left square and corner 0 of the right one are the same vertex.
      expect([of("placeA", 1, 3), of("placeA", 6, 3)]).toEqual([[1, 0, 0], [0, 0, 0]]);
      model.show(look("one"), look("moved"), 0.5);
      expect(faces.material.uniforms.blend.value).toBe(0);
      expect([of("placeA", 1, 3), of("placeA", 6, 3)]).toEqual([[2, 0, 0], [0, 0, 0]]);
      model.show(look("one"), look("other"), 0.5);
      expect(faces.material.uniforms.blend.value).toBe(0.5);
      // A build without pictures has the material without them.
      const { pictures } = faces.material.uniforms;
      let freed = false;
      pictures.value.addEventListener("dispose", () => (freed = true));
      model.setBuild(null);
      expect(faces.material.defines).toEqual({});
      expect(freed).toBe(true);
    });

    it("lays a normal map by the UV map, on a face that has only a color", () => {
      const plain = { color: "#808080", metallic: 1, roughness: 0.4 };
      const model = modelOf(
        parseBuild({
          v: 1,
          faces: [[0, 1, 2, 3]],
          groups: { all: [0] },
          shapes: { flat: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0], carved: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0] },
          images: { other: { size: 1, colors: ["#000000"], pixels: "AA==" }, relief: { size: 1, colors: ["#8080FF"], pixels: "AA==" } },
          uvs: { map: [[0, 0, 0.5, 0, 0.5, 1, 0, 1]] },
          paints: { flat: { "*": plain }, carved: { "*": { ...plain, normals: "relief", uv: "map" } } },
        }),
      );
      const [faces] = model.group.children as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>[];
      const of = (name: string, corner: number, size: number) => Array.from(faces.geometry.getAttribute(name).array).slice(corner * size, (corner + 1) * size);
      const look = (name: string) => lookOf({ model: name, mode: "object", select: [], view: "above" });
      model.show(look("flat"));
      expect(of("bandsA", 0, 2)).toEqual([0, 0]);
      model.show(look("carved"));
      // The second picture, and 1 more because 0 is no normal map.
      expect([of("bandsA", 0, 2), of("placeA", 1, 3)]).toEqual([[0, 2], [0.5, 0, 0]]);
      // The details fade in. The number of a picture can't go through the ones between.
      model.show(look("flat"), look("carved"), 0.5);
      expect(faces.material.uniforms.blend.value).toBe(0.5);
      expect([of("bandsA", 0, 2), of("bandsB", 0, 2)]).toEqual([[0, 0], [0, 2]]);
    });

    it("keeps the selection in orange over a paint", () => {
      const model = modelOf(build);
      model.show({ ...look("both"), highlight: ["right"] });
      expect(corner(model, "selected")).toEqual([[0], [1]]);
    });

    it("compiles the noise and the waves only for a build that has any, because they take long", () => {
      const model = modelOf(build);
      expect(material(model).defines).toHaveProperty("PATTERNS");
      const flat = parseBuild({ ...plain, paints: { iron: { "*": { color: "#808080", metallic: 1, roughness: 0.4 } } } });
      model.setBuild(flat);
      expect(material(model).defines).toEqual({ PAINTED: "" });
      model.setBuild(build);
      expect(material(model).defines).toHaveProperty("PATTERNS");
    });

    it("leaves a build without paints as it was: the old shader, and no numbers for paints", () => {
      const before = modelOf(parseBuild(plain));
      before.show(look("iron"));
      expect(material(before).defines).toEqual({});
      expect(Object.keys(before.faces.geometry.attributes).sort()).toEqual(["inward", "normal", "position", "selected"]);
      expect(material(modelOf(build)).defines).toHaveProperty("PAINTED");
      // The viewer keeps one model for every lesson it shows.
      before.setBuild(build);
      expect(material(before).defines).toHaveProperty("PAINTED");
      before.setBuild(parseBuild(plain));
      expect(material(before).defines).toEqual({});
    });
  });

  describe("with clay", () => {
    const clayBuild = parseBuild({
      v: 1,
      faces: [[0, 1, 2, 3], [3, 2, 4, 5]],
      groups: { low: [0], high: [1] },
      shapes: { flat: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0, 4, 8, 0, 0, 8, 0], bent: [0, 0, 0, 4, 0, 0, 4, 4, 1, 0, 4, 1, 4, 8, 0, 0, 8, 0], clean: [0, 0, 1, 4, 0, 1, 4, 4, 1, 0, 4, 1, 4, 8, 1, 0, 8, 1] },
      clay: ["flat", "bent"],
    });
    const look = (more: Partial<Frame>) => lookOf({ model: "flat", mode: "sculpt", select: [], view: "above", ...more });
    const lines = (ghost: string, from: Look, to?: Look, mix?: number) => {
      const model = modelOf(clayBuild);
      model.setGhost(ghost);
      model.show(from, to, mix);
      const [faces, points, edges, , , , dashes, leaving, arriving] = drawn(model);
      expect(faces![4]).toHaveLength(4 * 9);
      return [points, edges, dashes, leaving, arriving].map((part) => part && part[0]);
    };

    it("has no lines, no points and no dashes to the goal, in Sculpt Mode and in Object Mode", () => {
      for (const mode of ["sculpt", "object"] as const) expect(lines("bent", look({ mode }))).toEqual([null, null, null, null, null]);
      expect(lines("bent", look({}), look({ model: "bent" }), 0.5)).toEqual([null, null, null, null, null]);
    });

    it("has them all in Edit Mode, and they come on the way there", () => {
      const [points, edges] = lines("bent", look({ mode: "edit" }));
      expect(points).not.toBeNull();
      expect(edges).toBe(7);
      expect(lines("bent", look({}), look({ mode: "edit" }), 0.5)[4]).toBe(7);
    });

    it("has the dashes of a clean mesh that is built on top of it", () => {
      expect(lines("clean", look({}))[2]).toBe(7);
      expect(lines("clean", look({ model: "clean", mode: "object" }))[1]).toBe(7);
    });
  });

  it("has lines on a light mesh only, where some groups are clay", () => {
    const build = parseBuild({
      v: 1,
      faces: [[0, 1, 2, 3], [4, 5, 6, 7]],
      groups: { sculpt: [0], light: [1] },
      shapes: { both: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0, 0, 0, 1, 4, 0, 1, 4, 4, 1, 0, 4, 1] },
      clayGroups: ["sculpt"],
    });
    for (const mode of ["object", "edit"] as const) {
      const model = modelOf(build);
      model.show(lookOf({ model: "both", mode, select: [], view: "above" }));
      const [faces, points, edges] = drawn(model);
      expect(faces![4]).toHaveLength(4 * 9);
      expect(edges![0]).toBe(4);
      if (mode === "edit") expect(points![4]).toHaveLength(4 * 3);
    }
  });

  it("has no lines over a large picture, except in Edit Mode", () => {
    const paint = { metallic: 0, roughness: 1 };
    const build = parseBuild({
      v: 1,
      faces: [[0, 1, 2, 3]],
      groups: { cloth: [0] },
      shapes: { plain: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0], small: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0], large: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0] },
      images: { dot: { size: 1, colors: ["#FF0000"], pixels: "AA==" }, strokes: { size: 1, colors: ["#FF0000"], runs: "AAA=" } },
      uvs: { map: [[0, 0, 1, 0, 1, 1, 0, 1]] },
      paints: { plain: { cloth: { color: "#FF0000", ...paint } }, small: { cloth: { image: "dot", uv: "map", ...paint } }, large: { cloth: { image: "strokes", uv: "map", ...paint } } },
    });
    const lines = (model: string, mode: Frame["mode"]) => {
      const shown = modelOf(build);
      shown.show(lookOf({ model, mode, select: [], view: "above" }));
      return drawn(shown)[2]?.[0] ?? 0;
    };
    expect(["plain", "small", "large"].map((model) => lines(model, "paint"))).toEqual([4, 4, 0]);
    expect(lines("large", "edit")).toBe(4);
  });

  it("draws only the lines of an object that shows as wire", () => {
    const build = parseBuild({
      v: 1,
      faces: [[0, 1, 2, 3], [4, 5, 6, 7]],
      groups: { wall: [0], cutter: [1] },
      shapes: { solid: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0, 0, 0, 1, 4, 0, 1, 4, 4, 1, 0, 4, 1], seen: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0, 0, 0, 1, 4, 0, 1, 4, 4, 1, 0, 4, 1] },
      wire: { seen: ["cutter"] },
    });
    for (const [shape, filled] of [["solid", 2], ["seen", 1]] as const) {
      const model = modelOf(build);
      model.show(lookOf({ model: shape, mode: "object", select: [], view: "above" }));
      const [faces, , edges] = drawn(model);
      expect(faces![4], shape).toHaveLength(filled * 2 * 9);
      expect(edges![0], shape).toBe(8);
    }
  });

  describe("with a cage under the surface that a modifier makes of it", () => {
    // A square that is the learner's mesh, and a roof of two faces inside it that a modifier makes of it once it is `soft`.
    const cageBuild = parseBuild({
      v: 1,
      faces: [[0, 1, 2, 3], [4, 5, 6, 7], [5, 8, 9, 6]],
      groups: { mesh: [0], roof: [1, 2] },
      shapes: {
        bare: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0, ...Array(18).fill(2)],
        soft: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0, 1, 1, 0, 2, 1, 1, 2, 3, 1, 1, 3, 0, 3, 1, 0, 3, 3, 0],
        softer: [0, 0, 0, 4, 0, 0, 4, 4, 0, 0, 4, 0, 1, 1, 0, 2, 1, 1, 2, 3, 1, 1, 3, 0, 3, 1, 0, 3, 3, 0],
      },
      byModifier: { soft: ["roof"], softer: ["roof"] },
      cage: { soft: ["mesh"], softer: ["mesh"] },
      smooth: ["softer"],
    });
    const look = (more: Partial<Frame>) => lookOf({ model: "soft", mode: "object", select: [], view: "above", ...more });
    const show = (from: Look, to?: Look, mix?: number) => {
      const model = modelOf(cageBuild);
      model.setGhost("soft");
      model.show(from, to, mix);
      const [faces, points, edges, , , , ghost, leaving, arriving] = drawn(model);
      return { faces, points, edges, ghost, leaving, arriving, normals: Array.from(model.faces.geometry.getAttribute("normal").array), model };
    };
    const count = (part: ReturnType<typeof drawn>[number]) => part && part[0];

    it("shows only the surface in Object Mode, without a line", () => {
      const { faces, points, edges, leaving, arriving } = show(look({}));
      expect(faces![4]).toHaveLength(4 * 9); // the two faces of the roof, as two triangles each
      expect([points, edges, leaving, arriving]).toEqual([null, null, null, null]);
    });

    it("draws the cage as lines and points over the surface in Edit Mode, and never fills it", () => {
      for (const selectMode of ["vertex", "edge", "face"] as const) {
        const { faces, points, edges } = show(look({ mode: "edit", selectMode, select: ["mesh"] }));
        expect(faces![4], selectMode).toHaveLength(4 * 9);
        expect(Math.max(...(faces![5] as number[])), selectMode).toBe(0);
        expect(count(edges), selectMode).toBe(4);
        if (selectMode === "vertex") expect(points![4]).toHaveLength(4 * 3);
      }
    });

    it("draws the cage over everything when the build asks for it, and only in Edit Mode", () => {
      const hides = (build: Build, ...looks: Look[]) => {
        const model = modelOf(build);
        model.show(looks[0], looks[1], 0.5);
        const points = model.group.children.find((child): child is THREE.Points => child instanceof THREE.Points)!;
        return (points.material as THREE.Material).depthTest;
      };
      const front: Build = { ...cageBuild, cageInFront: true };
      const [edit, object] = [look({ mode: "edit", selectMode: "vertex" }), look({})];
      expect(hides(front, edit)).toBe(false);
      expect([hides(front, object), hides(front, edit, object), hides(cageBuild, edit)]).toEqual([true, true, true]);
    });

    it("is an ordinary mesh in a shape without the modifier", () => {
      const { faces, edges } = show(look({ model: "bare" }));
      expect(faces![4]).toHaveLength(2 * 9);
      expect(count(edges)).toBe(4);
    });

    it("opens the cage as soon as the surface starts to grow in it, and lets its lines go", () => {
      const { faces, edges, leaving } = show(look({ model: "bare" }), look({}), 0.5);
      expect(faces![4]).toHaveLength(4 * 9);
      expect(edges).toBeNull();
      expect(leaving![1]).toBe(EDGE_WIDTH * 0.5);
      // On the way into Edit Mode the lines of the cage come, and none on the surface.
      const tab = show(look({}), look({ mode: "edit", selectMode: "vertex" }), 0.25);
      expect([count(tab.edges), count(tab.arriving), tab.arriving![1]]).toEqual([null, 4, EDGE_WIDTH * 0.25]);
    });

    it("shades a smooth shape with one normal for each vertex, and blends to it", () => {
      const direction = (normals: number[], corner: number) => {
        const normal = normals.slice(corner * 3, corner * 3 + 3);
        return normal.map((value) => value / Math.hypot(...normal));
      };
      const [flat, smooth, between] = [show(look({})), show(look({ model: "softer" })), show(look({}), look({ model: "softer" }), 0.5)];
      // Corner 1 is vertex 5, on the ridge where both faces meet. Flat, it leans the way its own face does.
      expect(direction(flat.normals, 1)[0]).toBeCloseTo(-Math.SQRT1_2);
      expect(direction(smooth.normals, 1)).toEqual([0, 0, 1].map((value) => expect.closeTo(value)));
      expect(direction(between.normals, 1)[0]).toBeLessThan(-0.1);
      expect(direction(between.normals, 1)[0]).toBeGreaterThan(-0.6);
      // Vertex 4 belongs to one face only, so it keeps that face's normal.
      expect(direction(smooth.normals, 0)[0]).toBeCloseTo(-Math.SQRT1_2);
    });

    it("has one normal at each place of a smooth shape, also where a folded strip has points of its own", () => {
      const lesson = getLesson("2-09-subdivision")!;
      const log = load(lesson);
      const model = modelOf(log);
      for (const shape of log.smooth!) {
        model.show(lookOf({ model: shape, mode: "object", select: [], view: "above" }));
        const [places, normals] = ["position", "normal"].map((name) => Array.from(model.faces.geometry.getAttribute(name).array));
        const at = (list: number[], corner: number) => list.slice(corner * 3, corner * 3 + 3);
        const seen = new Map<string, number[]>();
        for (let corner = 0; corner < places.length / 3; corner++) {
          const place = at(places, corner).map((value) => value.toFixed(4)).join();
          const normal = at(normals, corner);
          expect(Math.hypot(...normal), `${shape} at ${place}`).toBeCloseTo(1);
          const known = seen.get(place) ?? seen.set(place, normal).get(place)!;
          expect(Math.hypot(...known.map((value, axis) => value - normal[axis])), `${shape} at ${place}`).toBeLessThan(0.001);
        }
      }
    });

    it("has dashes for what is left of the cage, never for the surface, and its outline is that of the surface", () => {
      // From `bare` only the roof moves, and that is the modifier's.
      expect(show(look({ model: "bare" })).ghost).toBeNull();
      const { model } = show(look({}));
      const camera = new THREE.PerspectiveCamera();
      camera.position.set(-50, 2, 0.5);
      model.updateOutline(camera);
      // Seen from the side: the ridge of the roof, where a face that looks at the eye meets one that does not, and the
      // six edges around the roof, which is open below.
      expect(drawn(model)[5]![0]).toBe(7);
    });

    it("shows the dashes of the goal only in Edit Mode, where the cage shows", () => {
      const strength = (from: Look, to?: Look, mix?: number) => {
        const material = (show(from, to, mix).model.group.children[6] as THREE.LineSegments).material as THREE.Material;
        return material.opacity;
      };
      expect(strength(look({ model: "bare" }))).toBe(0);
      expect(strength(look({ model: "bare", mode: "edit" }))).toBeCloseTo(0.4);
      expect(strength(look({ model: "bare" }), look({ model: "bare", mode: "edit" }), 0.5)).toBeCloseTo(0.2);
      // A goal without a cage keeps its dashes in every mode.
      const model = modelOf(cageBuild);
      model.setGhost("bare");
      model.show(look({ model: "bare" }));
      expect(((model.group.children[6] as THREE.LineSegments).material as THREE.Material).opacity).toBeCloseTo(0.4);
    });
  });

  describe("with seams", () => {
    // Two squares that are cut apart in the shape `cut`: the line between them is there twice, in one place.
    const build = parseBuild({
      v: 1,
      faces: [[0, 1, 2, 3], [6, 4, 5, 7]],
      groups: { left: [0], right: [1] },
      edgeGroups: { middle: [[1, 2], [6, 7]] },
      shapes: {
        whole: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0, 1, 0, 0, 1, 1, 0],
        cut: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0, 1, 0, 0, 1, 1, 0],
        apart: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 4, 0, 0, 4, 1, 0, 3, 0, 0, 3, 1, 0],
        up: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 5, 2, 1, 5, 1, 0, 5, 1, 1, 5],
      },
      seams: { cut: ["middle"], apart: ["middle"], up: ["middle"] },
      between: { cut: { apart: ["up"] } },
    });
    const look = (more: Partial<Frame>) => lookOf({ model: "cut", mode: "edit", selectMode: "edge", select: [], view: "above", ...more });
    const show = (from: Look, to?: Look, mix?: number) => {
      const model = modelOf(build);
      model.show(from, to, mix);
      const parts = drawn(model);
      return { edges: parts[2], picked: parts[4], seams: parts.at(-1)! };
    };

    it("draws them in Edit Mode only, and only in the shapes that have them", () => {
      expect(show(look({})).seams).not.toBeNull();
      expect(show(look({ selectMode: "face" })).seams).not.toBeNull();
      expect(show(look({ model: "whole" })).seams).toBeNull();
      expect(show(look({ mode: "object", selectMode: undefined })).seams).toBeNull();
      expect(show({ ...look({}), highlight: ["left"] }).seams).toBeNull();
    });

    it("draws the wire of a line that is there twice only once, and selects it as one", () => {
      const { edges, picked, seams } = show(look({ select: ["middle"] }));
      expect(edges![0]).toBe(7);
      expect(picked![0]).toBe(1);
      expect(seams[1]).toBeGreaterThan(picked![1] as number); // so the red shows beside the orange
      expect(show(look({ model: "apart", select: ["middle"] })).picked![0]).toBe(2);
    });

    it("comes half way when the edges are marked", () => {
      expect(show(look({ model: "whole" }), look({}), 0.4).seams).toBeNull();
      expect(show(look({ model: "whole" }), look({}), 0.6).seams).not.toBeNull();
    });

    it("moves with the pieces, through the shapes in between", () => {
      const places = (mix: number) => show(look({}), look({ model: "apart" }), mix).seams[6] as number[];
      expect(places(0.5).slice(6)).toEqual([1, 0, 5, 1, 1, 5]);
      expect(places(1).slice(6)).toEqual([3, 0, 0, 3, 1, 0]);
    });
  });

  describe("with a part that a modifier makes", () => {
    // Two squares side by side. In the shape `open` a modifier makes the right one.
    const plain = {
      v: 1,
      faces: [[0, 1, 2, 3], [1, 4, 5, 2]],
      groups: { left: [0], right: [1] },
      shapes: {
        folded: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0, 1, 1, 0],
        open: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0],
        real: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0],
      },
    };
    const build = parseBuild({ ...plain, byModifier: { open: ["right"] } });
    const look = (more: Partial<Frame>) => lookOf({ model: "open", mode: "edit", select: [], view: "above", ...more });
    const show = (from: Look, to?: Look, mix?: number, of = build) => {
      const model = modelOf(of);
      model.show(from, to, mix);
      const [faces, points, edges, , , , , leaving, arriving] = drawn(model);
      return { faces, points, edges, leaving, arriving, all: drawn(model) };
    };
    /** how many lines, and how wide they are */
    const lines = (part: ReturnType<typeof drawn>[number]) => part && [part[0], part[1]];
    /** how selected the corners of the left and of the right square are */
    const orange = (faces: ReturnType<typeof drawn>[number]) => {
      const selected = faces![5] as number[];
      return [selected.slice(0, 6), selected.slice(6)].map((corners) => Math.max(...corners));
    };

    it("is shaded in Edit Mode, without lines, dots or orange of its own", () => {
      for (const selectMode of [undefined, "vertex", "edge", "face"] as const) {
        const { faces, points, edges, leaving, arriving } = show(look({ selectMode, select: ["left"] }));
        // Both squares are there, as two triangles each.
        expect(faces![4], selectMode).toHaveLength(36);
        expect(orange(faces), selectMode).toEqual([1, 0]);
        // The line where the two meet is an edge of the left square too.
        expect(lines(edges), selectMode).toEqual([4, EDGE_WIDTH]);
        expect([leaving, arriving], selectMode).toEqual([null, null]);
        if (selectMode === undefined || selectMode === "vertex") expect(points![4], selectMode).toHaveLength(4 * 3);
        else expect(points, selectMode).toBeNull();
      }
    });

    it("stays without lines in Edit Mode while a part is shown in orange, and can be that part", () => {
      const own = show({ ...look({ selectMode: "face" }), highlight: ["left"] });
      expect(lines(own.edges)).toEqual([4, EDGE_WIDTH]);
      expect(orange(own.faces)).toEqual([1, 0]);
      const copy = show({ ...look({ selectMode: "face" }), highlight: ["right"] });
      expect(lines(copy.edges)).toEqual([4, EDGE_WIDTH]);
      expect(orange(copy.faces)).toEqual([0, 1]);
      expect(lines(show({ ...look({ mode: "object" }), highlight: ["right"] }).edges)).toEqual([7, EDGE_WIDTH]);
    });

    it("has its lines in Object Mode, where Blender shows one object", () => {
      const { faces, edges, leaving, arriving } = show(look({ mode: "object" }));
      expect(faces![4]).toHaveLength(36);
      expect(lines(edges)).toEqual([7, EDGE_WIDTH]);
      expect([leaving, arriving]).toEqual([null, null]);
    });

    it("loses its lines on the way into Edit Mode, and gets them back on the way out", () => {
      const [object, edit] = [look({ mode: "object" }), look({ selectMode: "face" })];
      const into = show(object, edit, 0.25);
      expect(lines(into.edges)).toEqual([4, EDGE_WIDTH]);
      expect(lines(into.leaving)).toEqual([3, EDGE_WIDTH * 0.75]);
      expect(into.arriving).toBeNull();
      const out = show(edit, object, 0.25);
      expect(lines(out.edges)).toEqual([4, EDGE_WIDTH]);
      expect(lines(out.arriving)).toEqual([3, EDGE_WIDTH * 0.25]);
      expect(out.leaving).toBeNull();
      // The points come and go on the learner's own half only.
      for (const [from, to] of [[object, look({ selectMode: "vertex" })], [look({ selectMode: "vertex" }), object]]) {
        expect(show(from, to, 0.25).points![4]).toHaveLength(4 * 3);
      }
      // At both ends nothing is on its way.
      expect(show(object, edit, 1).all).toEqual(show(edit).all);
      expect(show(object, edit, 0).all).toEqual(show(object).all);
    });

    it("is real mesh in a shape where the build does not say that a modifier makes it", () => {
      const real = look({ model: "real", select: ["left", "right"], selectMode: "face" });
      const { faces, edges } = show(real);
      expect(orange(faces)).toEqual([1, 1]);
      expect(lines(edges)).toEqual([7, EDGE_WIDTH]);
      // Once the modifier is applied, the lines of the copy come while the shape stays as it is.
      const applying = show(look({ selectMode: "face" }), real, 0.5);
      expect(lines(applying.edges)).toEqual([4, EDGE_WIDTH]);
      expect(lines(applying.arriving)).toEqual([3, EDGE_WIDTH * 0.5]);
    });

    it("changes nothing in a build that says nothing about modifiers", () => {
      const before = parseBuild(plain);
      for (const from of [look({}), look({ mode: "object" }), look({ selectMode: "edge", select: ["right"] })]) {
        const real = { ...from, model: "real" };
        expect(show(from, undefined, 0, before).all).toEqual(show(real).all);
        expect(show(look({ model: "folded", mode: "object" }), from, 0.5, before).all).toEqual(show(look({ model: "folded", mode: "object" }), real, 0.5).all);
      }
    });
  });
});
