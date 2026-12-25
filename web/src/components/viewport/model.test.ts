import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { parseBuild, type Build } from "../../lib/build";
import { canShow } from "../../lib/canShow";
import { buildUrl, exerciseFrame, frameForStep, type Frame } from "../../lib/frames";
import { getLesson, LESSONS, type Lesson } from "../../lib/lessons";
import { threeBoxes } from "../../lib/objects.fixture";
import { buildTimeline, stepChange } from "../../lib/timeline";
import { createModel, type Look } from "./model";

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
/** Shows something, and checks that there are faces and that no number got lost on the way. */
const expectDrawn = (model: ReturnType<typeof createModel>, show: () => void, name: string) => {
  show();
  const { array } = model.faces.geometry.getAttribute("position");
  expect(array.length, name).toBeGreaterThan(0);
  expect(array.every(Number.isFinite), name).toBe(true);
};

describe("createModel", () => {
  // None of these may throw: the viewer calls them in effects, where an error takes the whole page down.
  it.each(LESSONS.map((lesson) => [lesson.id, lesson] as const))("draws every step and action of %s", (_, lesson) => {
    const build = load(lesson);
    const model = modelOf(build);
    const ghost = lesson.goal.model;
    model.setGhost(ghost);
    for (const id of [null, ...lesson.steps.map((step) => step.id)]) {
      const frame = frameForStep(lesson, id);
      const timeline = id === null ? null : stepChange(lesson, id);
      expect(canShow(build, { frame, ghost, timeline }), `${id}`).toBe(true);
      for (const { from, to } of timeline?.actions ?? []) for (const mix of MIXES) expectDrawn(model, () => model.show(lookOf(from), lookOf(to), mix), id!);
      expectDrawn(model, () => model.show(lookOf(frame)), `${id}`);
    }
    const exercise = exerciseFrame(lesson);
    if (exercise) model.show(lookOf(exercise));

    for (const part of lesson.hotspots) {
      const timeline = buildTimeline(lesson, part);
      const frame = frameForStep(lesson, null);
      expect(canShow(build, { frame, ghost, timeline, highlight: part.faces }), part.id).toBe(true);
      model.show({ ...lookOf(frame), highlight: part.faces });
      for (const { from, to } of timeline?.actions ?? []) {
        for (const mix of MIXES) expectDrawn(model, () => model.show(lookOf(from), lookOf(to), mix), part.id);
      }
    }
  });

  it("has nothing more to draw for a build without objects", () => {
    expect(modelOf(load(getLesson("2-03-extrude")!)).group.children).toHaveLength(7);
  });

  describe("with objects", () => {
    const build = parseBuild(threeBoxes());
    const look = (more: Partial<Frame> = {}) => lookOf({ model: "row", mode: "object", select: [], view: "above", ...more });
    /** For each object: how wide its line is and its colour, or null when it has none. Seen from in front and above. */
    const rings = (from: Look, to?: Look, mix?: number) => {
      const model = modelOf(build);
      model.show(from, to, mix);
      const camera = new THREE.PerspectiveCamera();
      camera.position.set(2, -20, 20);
      model.updateOutline(camera);
      const [faces, , , , , whole, , ...rest] = model.group.children as THREE.Mesh[];
      expect(whole.visible, "the line round the whole model").toBe(false);
      expect(Array.from(faces.geometry.getAttribute("selected").array).every((amount) => amount === 0), "no face is orange").toBe(true);
      return build.objects!.map((_, i) => {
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

    it("draws a line round each selected object, lighter round the active one", () => {
      // From a corner the rim of a box has six edges.
      expect(rings(look({ select: ["red", "yellow"], active: "yellow" }))).toEqual([[5, "#ed5700", 6], null, [5, "#ff9a2e", 6]]);
      expect(rings(look({ select: ["blue"] }))).toEqual([null, [5, "#ed5700", 6], null]);
    });

    it("draws no line with nothing selected, without the outline, and in Edit Mode", () => {
      expect(rings(look())).toEqual([null, null, null]);
      expect(rings({ ...look({ select: ["red"], active: "red" }), outline: false })).toEqual([null, null, null]);
      const model = modelOf(build);
      model.show(lookOf({ model: "row", mode: "edit", select: ["red"], view: "above" }));
      const [faces, , , , , , , ...rest] = model.group.children as THREE.Mesh[];
      expect(rest.every((part) => !part.visible)).toBe(true);
      // There the name is a group of faces, as in every other build.
      expect(Array.from(faces.geometry.getAttribute("selected").array).filter((amount) => amount === 1)).toHaveLength(36);
    });

    it("fades the line from one object to another while the objects move", () => {
      const [red, blue, yellow] = rings(look({ select: ["red"], active: "red" }), look({ model: "stacked", select: ["blue"], active: "blue" }), 0.25);
      expect(red).toEqual([3.75, "#ff9a2e", 6]);
      expect(blue).toEqual([1.25, "#ff9a2e", 6]);
      expect(yellow).toBeNull();
    });

    it("takes the lines away with the build", () => {
      const model = modelOf(build);
      model.setBuild(null);
      expect(model.group.children).toHaveLength(7);
    });
  });

  describe("with groups of edges and vertices", () => {
    // 2-03 with the edges round one foot, one of them, and two of its corners.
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
});
