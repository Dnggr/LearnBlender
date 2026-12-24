import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type * as THREE from "three";
import { describe, expect, it } from "vitest";
import { parseBuild, type Build } from "../../lib/build";
import { canShow } from "../../lib/canShow";
import { buildUrl, exerciseFrame, frameBefore, frameForStep, type Frame } from "../../lib/frames";
import { getLesson, LESSONS, type Lesson } from "../../lib/lessons";
import { buildTimeline } from "../../lib/timeline";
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

describe("createModel", () => {
  // None of these may throw: the viewer calls them in effects, where an error takes the whole page down.
  it.each(LESSONS.map((lesson) => [lesson.id, lesson] as const))("draws every step and action of %s", (_, lesson) => {
    const build = load(lesson);
    const model = modelOf(build);
    const ghost = lesson.goal.model;
    model.setGhost(ghost);
    for (const id of [null, ...lesson.steps.map((step) => step.id)]) {
      const frame = frameForStep(lesson, id);
      const before = id === null ? null : frameBefore(lesson, id);
      expect(canShow(build, { frame, ghost, before }), `${id}`).toBe(true);
      if (before) model.show(lookOf(before));
      model.show(lookOf(frame));
      model.changes();
      expect(model.outlines().length, `${id}`).toBeGreaterThan(0);
    }
    const exercise = exerciseFrame(lesson);
    if (exercise) model.show(lookOf(exercise));

    for (const part of lesson.hotspots) {
      const timeline = buildTimeline(lesson, part);
      const frame = frameForStep(lesson, null);
      expect(canShow(build, { frame, ghost, timeline, highlight: part.faces, partFaces: part.faces }), part.id).toBe(true);
      model.show({ ...lookOf(frame), highlight: part.faces });
      for (const { from, to } of timeline?.actions ?? []) {
        for (const mix of [0, 0.3, 0.5, 0.8, 1]) {
          model.show(lookOf(from), lookOf(to), mix);
          model.changes();
          expect(model.outlines().length, part.id).toBeGreaterThan(0);
          expect(model.partAt(part.faces, part.at).every(Number.isFinite), part.id).toBe(true);
        }
      }
    }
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

    it("says where selected edges and vertices are, and points at a part meanwhile", () => {
      const model = modelOf(build);
      model.show(look({ selectMode: "edge" }), look({ selectMode: "edge", select: ["loop"] }), 0.5);
      expect(model.changes()).toHaveLength(loop.length);
      model.show(look({ selectMode: "vertex", select: ["tips"] }));
      expect(model.changes()).toHaveLength(2);
      expect(model.partAt(["feet"], [0, 0, 0]).every(Number.isFinite)).toBe(true);
    });

    it("two models don't share what they show, as Compare needs", () => {
      const [one, other] = [modelOf(build), modelOf(build)];
      one.show(look({ selectMode: "edge", select: ["loop"] }));
      const alone = drawn(one);
      other.show(look({ model: "table", selectMode: "vertex", select: ["tips"] }));
      expect(drawn(one)).toEqual(alone);
      expect(drawn(other)).not.toEqual(alone);
    });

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
