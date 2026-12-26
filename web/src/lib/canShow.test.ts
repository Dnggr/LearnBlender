import { describe, expect, it } from "vitest";
import type { Build } from "./build";
import { canShow, type Asked } from "./canShow";
import type { Frame } from "./frames";
import { getLesson } from "./allLessons";
import type { Hotspot } from "./lessons";
import { buildTimeline } from "./timeline";

const build: Build = {
  v: 1,
  faces: [[0, 1, 2, 3]],
  groups: { feet: [0] },
  edgeGroups: { rim: [[0, 1]] },
  vertexGroups: { tip: [0] },
  shapes: { slab: [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0], table: [0, 0, 1, 1, 0, 1, 1, 1, 1, 0, 1, 1] },
};
const frame: Frame = { model: "slab", mode: "object", select: [], view: "above" };
const asks = (more: Partial<Asked>): boolean => canShow(build, { frame, ghost: null, ...more });

/** The animation of a part of 2-03, whose steps start from the shape `slab`. */
const lesson = getLesson("2-03-extrude")!;
const made = (...make: NonNullable<Hotspot["make"]>) => buildTimeline(lesson, { ...lesson.hotspots[0], make });
const [tab, extrude] = [
  { text: "Tab", mode: "edit" as const },
  { text: "E", model: "table", main: true as const },
];

describe("canShow", () => {
  it("is true when the build has all of it", () => {
    expect(asks({})).toBe(true);
    const select = { text: "Click", select: ["feet"] };
    expect(asks({ ghost: "table", highlight: ["feet"], timeline: made(tab, select, extrude) })).toBe(true);
    const loop = { text: "Alt + Click", selectMode: "edge" as const, select: ["rim"] };
    expect(asks({ timeline: made(tab, loop, extrude) })).toBe(true);
  });

  it("is false for a frame, a ghost or a highlight that the build can't draw", () => {
    expect(asks({ frame: { ...frame, model: "bench" } })).toBe(false);
    expect(asks({ frame: { ...frame, select: ["wheels"] } })).toBe(false);
    expect(asks({ ghost: "bench" })).toBe(false);
    expect(asks({ frame: { ...frame, clip: "hop" } })).toBe(false);
    const moving = { ...build, clips: { hop: { frames: [[1, "slab"], [9, "table"]] as [number, string][], keys: [1] } } };
    expect(canShow(moving, { frame: { ...frame, clip: "hop" }, ghost: null })).toBe(true);
    expect(asks({ highlight: ["rim"] })).toBe(false);
    expect(asks({ frame: { ...frame, select: ["rim"] } })).toBe(false);
  });

  it("is false for an action with a shape or a group the build does not have", () => {
    expect(asks({ timeline: made(tab, { ...extrude, model: "bench" }) })).toBe(false);
    expect(asks({ timeline: made(tab, { text: "Click", select: ["wheels"] }, extrude) })).toBe(false);
    expect(asks({ timeline: made(tab, { text: "Click", selectMode: "edge", select: ["wheels"] }, extrude) })).toBe(false);
  });

  it("asks for the objects in Object Mode of a build that names them, also after a select mode", () => {
    const whole = { ...build, objects: ["table"], objectGroups: { table: ["feet"] } };
    const can = (more: Partial<Frame>) => canShow(whole, { frame: { ...frame, ...more }, ghost: null });
    expect([can({ select: ["table"] }), can({ select: ["table"], selectMode: "face" }), can({ select: ["feet"] })]).toEqual([true, true, false]);
    expect([can({ mode: "edit", select: ["table"] }), can({ mode: "edit", select: ["feet"] })]).toEqual([false, true]);
  });

  it("is false for the shape an animation starts from, which no action names", () => {
    expect(canShow({ ...build, shapes: { table: build.shapes.table } }, { frame: { ...frame, model: "table" }, ghost: null, timeline: made(tab, extrude) })).toBe(false);
  });

  it("is false for an action that selects an edge group without a select mode", () => {
    expect(asks({ timeline: made(tab, { text: "Click", select: ["rim"] }, extrude) })).toBe(false);
  });

  it("is false for a closeup of something that is not a group of faces the build has", () => {
    expect(asks({ frame: { ...frame, closeup: ["feet"] } })).toBe(true);
    for (const name of ["rim", "tip", "wheels"]) expect(asks({ frame: { ...frame, closeup: [name] } }), name).toBe(false);
    expect(asks({ timeline: made({ ...tab, closeup: ["wheels"] }, extrude) })).toBe(false);
  });

  it("is false for a UV map or a picture in the UV Editor that the build does not have", () => {
    const whole: Build = { ...build, uvs: { map: [] }, images: { wood: { size: 1, colors: [], pixels: "" } } };
    const can = (uv: Frame["uv"]) => canShow(whole, { frame: { ...frame, uv }, ghost: null });
    expect([can({}), can({ map: "map", image: "wood" }), can({ map: "cross" }), can({ image: "bricks" })]).toEqual([true, true, false, false]);
  });

  it("is false for red faces that the build does not have", () => {
    expect(asks({ frame: { ...frame, inwards: ["feet"] } })).toBe(true);
    for (const name of ["rim", "wheels"]) expect(asks({ frame: { ...frame, inwards: [name] } }), name).toBe(false);
  });

  it("is false for a highlight whose faces are a group of edges or of vertices, or missing", () => {
    for (const name of ["rim", "tip", "wheels", "constructor"]) expect(asks({ highlight: [name] }), name).toBe(false);
  });
});
