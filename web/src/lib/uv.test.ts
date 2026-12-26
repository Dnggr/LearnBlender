import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { parseBuild, type Build } from "./build";
import { frameForStep, looksSame } from "./frames";
import { getLesson, LESSONS } from "./allLessons";
import { buildTimeline, stepChange } from "./timeline";
import { uvBounds, uvDrawing, uvInWords, type UvLook } from "./uv";

/** Two squares side by side. They share the edge in the middle, on the model and on the map `joined`, but not on `loose`. */
const build: Build = {
  v: 1,
  faces: [[0, 1, 2, 3], [1, 4, 5, 2]],
  groups: { left: [0], right: [1] },
  edgeGroups: { middle: [[1, 2]] },
  vertexGroups: { corner: [0] },
  shapes: { pair: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 2, 0, 0, 2, 1, 0] },
  uvs: {
    joined: [[0, 0, 0.4, 0, 0.4, 0.4, 0, 0.4], [0.4, 0, 0.8, 0, 0.8, 0.4, 0.4, 0.4]],
    loose: [[0, 0, 0.4, 0, 0.4, 0.4, 0, 0.4], [0.5, 0.5, 1.5, 0.5, 1.5, 1, 0.5, 1]],
  },
};
const look = (more: Partial<UvLook> = {}): UvLook => ({ model: "pair", mode: "edit", selectMode: "face", select: [], uv: { map: "joined" }, ...more });
const selectedLines = (drawing: ReturnType<typeof uvDrawing>) => drawing.lines.filter(({ amounts }) => Math.min(...amounts) === 1);

describe("the UV Editor", () => {
  it("shows every face, also those that are not selected, and an edge between two joined faces once", () => {
    const { faces, lines, corners, shown, editing } = uvDrawing(build, look({ select: ["left"] }));
    expect(faces.map(({ amount }) => amount)).toEqual([1, 0]);
    expect(faces[1].places).toEqual([[0.4, 0], [0.8, 0], [0.8, 0.4], [0.4, 0.4]]);
    expect([lines.length, corners.length, shown, editing]).toEqual([7, 6, 1, 1]);
  });

  it("has an edge twice where the map is cut, both selected with the one of the model", () => {
    const drawing = uvDrawing(build, look({ selectMode: "edge", select: ["middle"], uv: { map: "loose" } }));
    expect(drawing.lines).toHaveLength(8);
    expect(selectedLines(drawing)).toHaveLength(2);
    expect(selectedLines(uvDrawing(build, look({ selectMode: "edge", select: ["middle"] })))).toHaveLength(1);
  });

  it("has dots on the corners in vertex mode, in the faces in face mode, and none in edge mode", () => {
    const dots = (selectMode: UvLook["selectMode"]) => [uvDrawing(build, look({ selectMode })).dots, uvDrawing(build, look({ selectMode })).faceDots];
    expect([dots("vertex"), dots("edge"), dots("face")]).toEqual([[1, 0], [0, 0], [0, 1]]);
    const { corners, lines } = uvDrawing(build, look({ selectMode: "vertex", select: ["corner"] }));
    expect(corners.filter(({ amount }) => amount === 1).map(({ place }) => place)).toEqual([[0, 0]]);
    // The color of its two edges fades to the other end.
    expect(lines.filter(({ amounts }) => Math.max(...amounts) === 1 && Math.min(...amounts) === 0)).toHaveLength(2);
  });

  it("lights up an open part in place of the selection", () => {
    expect(uvDrawing(build, look({ select: ["left"], highlight: ["right"] })).faces.map(({ amount }) => amount)).toEqual([0, 1]);
  });

  it("draws only the edited object, and in Object Mode the selected ones without a selection on them", () => {
    const two: Build = { ...build, objects: ["left", "right"] };
    expect(uvDrawing(two, look({ active: "right" })).faces.map(({ places }) => places[0])).toEqual([[0.4, 0]]);
    const { faces, editing } = uvDrawing(two, look({ mode: "object", select: ["left"], active: "left" }));
    expect([faces, editing]).toEqual([[{ places: [[0, 0], [0.4, 0], [0.4, 0.4], [0, 0.4]], amount: 0 }], 0]);
  });

  it("leaves out what is folded away in the shape", () => {
    const folded = { ...build, shapes: { pair: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0, 1, 1, 0] } };
    expect(uvDrawing(folded, look()).faces).toHaveLength(1);
  });

  it("fades one map out before the next one fades in, and fades in what was not there", () => {
    const [start, end] = [look(), look({ uv: { map: "loose" } })];
    const at = (mix: number) => [uvDrawing(build, start, end, mix).shown, uvDrawing(build, start, end, mix).faces[1].places[0]];
    expect([0, 0.25, 0.5, 0.75, 1].map(at)).toEqual([[1, [0.4, 0]], [0.5, [0.4, 0]], [0, [0.5, 0.5]], [0.5, [0.5, 0.5]], [1, [0.5, 0.5]]]);
    const { shown, faces } = uvDrawing(build, look({ uv: {} }), end, 0.25);
    expect([shown, faces[1].places[1]]).toEqual([0.25, [1.5, 0.5]]);
    expect(uvDrawing(build, look({ uv: {} })).faces).toEqual([]);
    expect(uvDrawing(build, look({ uv: undefined }), end, 0.25).shown, "an editor that opens").toBe(1);
  });

  it("says in words what it shows", () => {
    expect(uvInWords(build, look({ uv: {} }))).toBe("UV Editor: empty, because the model has no UV map");
    expect(uvInWords(build, look({ select: ["left"] }))).toBe("UV Editor: the UV map with 2 faces, 1 selected");
    expect(uvInWords(build, look({ select: ["left", "right"], uv: { map: "joined", image: "wood", stretch: true } }))).toBe("UV Editor: the UV map with 2 faces, all selected, over a picture, all blue: nothing is stretched");
  });
});

describe("the UV Editor in the lessons", () => {
  const buildOf = (id: string) => parseBuild(JSON.parse(readFileSync(fileURLToPath(new URL(`../../../lessons/assets/${id}/build.json`, import.meta.url)), "utf8")));

  it("fits the whole map, also what lies outside the square, and is 0 to 1 otherwise", () => {
    expect(uvBounds(buildOf("3-03-uv-unwrap"), getLesson("3-03-uv-unwrap")!)).toEqual({ min: [0, 0], max: [1, 1] });
    const { min, max } = uvBounds(buildOf("3-04-image-textures"), getLesson("3-04-image-textures")!);
    expect([min[0], max[0], min[1] <= 0, max[1] >= 1]).toEqual([expect.closeTo(-0.5), expect.closeTo(1.5), true, true]);
  });

  it("is there with as many faces as the model has, in every step in the UV Editing workspace", () => {
    const counts = LESSONS.flatMap((lesson) => {
      const steps = lesson.steps.filter(({ uv }) => uv);
      if (steps.length === 0) return [];
      const own = buildOf(lesson.id);
      return [[lesson.id, steps.map(({ id }) => uvDrawing(own, frameForStep(lesson, id)).faces.length)]];
    });
    expect(Object.fromEntries(counts)).toEqual({
      "3-03-uv-unwrap": [...Array(11).fill(0), ...Array(17).fill(6)],
      "3-04-image-textures": [6, 6],
      "3-06-baking": [98, 98],
      "3-07-normal-maps": [6, 6],
      "3-08-textured-props": [...Array(14).fill(0), 70, 70, ...Array(5).fill(0), 54, 54, 54],
      "9-06-color-palette": Array(12).fill(63),
      "10-03-unwrap-character": [...Array(14).fill(0), ...Array(4).fill(272), 348, 348],
      "10-08-finished-fighter": [1272],
    });
  });

  it("goes along with a step and with a part, and a step can take longer", () => {
    const lesson = getLesson("3-03-uv-unwrap")!;
    const [s14, s15] = ["s14", "s15"].map((id) => frameForStep(lesson, id));
    expect([looksSame(s14, { ...s14, uv: { map: "cross" } }), looksSame(s14, { ...s14, uv: undefined })]).toEqual([false, true]);
    const { actions, duration } = stepChange(lesson, "s15")!;
    expect([actions[0].from.uv, actions[0].to.uv, duration]).toEqual([{}, { map: "cross" }, 6]);
    expect(s15.uv).toEqual({ map: "cross" });
    const part = buildTimeline(lesson, lesson.hotspots.find(({ id }) => id === "cross")!)!;
    // What an action leaves out carries over.
    expect(part.actions.map(({ to }) => to.uv)).toEqual([{}, {}, {}, { map: "cross" }]);
  });
});
