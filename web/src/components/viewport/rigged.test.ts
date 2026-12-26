import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { parseBuild } from "../../lib/build";
import { canShow } from "../../lib/canShow";
import { splitLook, splitRig, withBalls } from "../../lib/rig";
import type { Mode } from "@/lib/frames";
import type { Look } from "./model";
import { createRigged } from "./rigged";

const square = (y: number, x = 0) => [x, y, 0, x + 1, y, 0, x + 1, y, 1, x, y, 1];
/** A body of two squares, in front of a bone with its ball. */
const raw = () => ({
  v: 1,
  faces: [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9, 10, 11], [12, 13, 14, 15]],
  groups: { shirt: [0], hat: [1], hips: [2], hips_tip: [3] },
  clayGroups: ["hips_tip"],
  paints: { rest: { shirt: { color: "#FF0000", metallic: 0, roughness: 1 } } },
  rig: { object: "rig", body: "fighter", bones: ["hips", "hips_tip"], roots: {} },
  weights: { rest: Array(16).fill(0.5) },
  shapes: { rest: [...square(-1), ...square(-1, 1), ...square(0), ...square(0, 1)], posed: [...square(-1), ...square(-1, 1), ...square(-3), ...square(-3, 1)] },
});
const build = parseBuild(raw());
const look = (mode: Mode, select: string[] = [], model = "rest"): Look => ({ model, mode, select, outline: mode === "object" });
const rigged = (at: Look, to?: Look, mix?: number) => {
  const model = createRigged(1);
  model.setBuild(build);
  model.show(at, to, mix);
  return model;
};
type Rigged = ReturnType<typeof rigged>;
const uniforms = (model: Rigged["body"]) => (model.faces.material as THREE.ShaderMaterial).uniforms;
const selected = (model: Rigged["body"]) => [...model.faces.geometry.getAttribute("selected").array];
const ray = (y = -10) => new THREE.Raycaster(new THREE.Vector3(0.6, y, 0.4), new THREE.Vector3(0, 1, 0));

describe("a build with a rig", () => {
  it("is read, and a wrong rig is refused", () => {
    expect(build.rig?.bones).toEqual(["hips", "hips_tip"]);
    for (const [change, problem] of [
      [{ rig: { object: "hips", body: "fighter", bones: ["hips"] } }, /names of their own/],
      [{ rig: { object: "one", body: "one", bones: ["hips"] } }, /names of their own/],
      [{ rig: { object: "rig", body: "fighter", bones: [] } }, /no list of bones/],
      [{ rig: { object: "rig", body: "fighter", bones: ["leg"] } }, /"leg" is not a group/],
      [{ rig: { object: "rig", body: "fighter", bones: ["hips"] } }, /which ball is at the root/],
      [{ rig: { object: "rig", body: "fighter", bones: ["hips"], roots: { hips: "leg" } } }, /which ball is at the root/],
      [{ rig: { object: "rig", body: "fighter", bones: ["hips"], roots: {}, rootsIn: { other: {} } } }, /not those of its shapes/],
      [{ weights: { rest: [1] } }, /weights of "rest"/],
      [{ weights: { rest: Array(16).fill(2) } }, /weights of "rest"/],
      [{ weights: { other: [] } }, /shape "other"/],
    ] as const) expect(() => parseBuild({ ...raw(), ...change })).toThrow(problem);
  });

  it("is split into the body and the bones", () => {
    const { body, bones } = splitRig(build)!;
    expect([body.faces, bones.faces]).toEqual([build.faces.slice(0, 2), build.faces.slice(2)]);
    expect(body.groups).toEqual({ shirt: [0], hat: [1], fighter: [0, 1] });
    expect(bones.groups).toEqual({ hips: [0], hips_tip: [1], rig: [0, 1] });
    expect([body.objects, bones.objects]).toEqual([["fighter"], ["rig"]]);
    expect(bones.clayGroups).toEqual(["hips_tip"]);
    expect(bones.paints).toBeUndefined();
    expect(splitRig({ ...build, rig: undefined })).toBeNull();
    // A thing that is an object of its own has no color of a weight.
    const armed = splitRig({ ...build, objects: ["hat"] })!.body;
    expect([armed.objects, armed.weights?.rest.slice(0, 8)]).toEqual([["hat", "fighter"], [0.5, 0.5, 0.5, 0.5, -1, -1, -1, -1]]);
  });

  it("gives a selection to the part that has it", () => {
    const parts = splitRig(build)!;
    const both = splitLook(parts, { ...look("object", ["fighter", "rig"]), active: "rig", highlight: ["shirt"] });
    expect([both.body.select, both.bones.select]).toEqual([["fighter"], ["rig"]]);
    expect([both.body.highlight, both.bones.highlight]).toEqual([["shirt"], []]);
    const pose = splitLook(parts, look("pose", ["hips"]));
    expect(pose.body).toMatchObject({ mode: "object", select: [], outline: false });
    expect(pose.bones).toMatchObject({ mode: "pose", select: ["hips"] });
    expect(splitLook(parts, look("weight", ["hips"])).body.mode).toBe("weight");
  });

  it("colors the balls at the ends of a selected bone, as Blender does", () => {
    // Hips stands alone, the spine is connected to it, and Look is so only while it is being made.
    const rig = { object: "rig", body: "fighter", bones: [], roots: { hips: "hips_root", spine: "hips_tip", look: "look_root" }, rootsIn: { made: { look: "spine_tip" } } };
    const balls = (mode: Mode, select: string[], model = "rest") => withBalls(rig, { model, mode, select });
    expect(balls("pose", ["hips"])).toEqual(["hips", "hips_tip", "hips_root"]);
    // In Edit Mode two connected bones share a ball. In Pose Mode it belongs to the parent.
    expect(balls("edit", ["spine"])).toEqual(["spine", "spine_tip", "hips_tip"]);
    expect(balls("pose", ["spine"])).toEqual(["spine", "spine_tip"]);
    expect([balls("edit", ["look"]), balls("edit", ["look"], "made")]).toEqual([["look", "look_tip", "look_root"], ["look", "look_tip", "spine_tip"]]);
    // A ball that is clicked is selected alone.
    expect(balls("edit", ["hips_tip"])).toEqual(["hips_tip"]);
    expect(balls("pose", ["rig"])).toEqual(["hips", "hips_tip", "hips_root", "spine", "spine_tip", "look", "look_tip", "look_root"]);
  });

  it("takes the balls of a bone along when it draws a selection", () => {
    const withRoots = parseBuild({ ...raw(), rig: { ...raw().rig, roots: { hips: "hips_tip" } } });
    expect(splitLook(splitRig(withRoots)!, look("pose", ["rig"])).bones.select).toEqual(["hips", "hips_tip"]);
    expect(canShow(withRoots, { frame: { ...look("pose", ["rig"]), view: "above" }, ghost: null, timeline: null })).toBe(true);
  });

  it("can show the names of its two objects, and no other", () => {
    const can = (select: string[]) => canShow(build, { frame: { ...look("object", select), view: "above" }, ghost: null, timeline: null });
    expect([can(["rig", "fighter"]), can(["horse"])]).toEqual([true, false]);
  });

  it("makes a selected bone orange in Edit Mode and blue in Pose Mode", () => {
    const [edit, pose] = [rigged(look("edit", ["hips"])), rigged(look("pose", ["hips"]))];
    for (const model of [edit, pose]) {
      expect(selected(model.bones)).toEqual([1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0]);
      expect(Math.max(...selected(model.body))).toBe(0);
    }
    const [orange, blue] = [edit, pose].map((model) => uniforms(model.bones).pick.value as THREE.Color);
    expect(orange.r).toBeGreaterThan(orange.b);
    expect(blue.b).toBeGreaterThan(blue.r);
  });

  it("shows the weights only in Weight Paint, and they come and go", () => {
    const weighted = (...shown: Parameters<typeof rigged>) => uniforms(rigged(...shown).body).weighted.value;
    expect(weighted(look("weight", ["hips"]))).toBe(1);
    expect(weighted(look("pose"))).toBe(0);
    expect(weighted(look("pose"), look("weight"), 0.5)).toBe(0.5);
  });

  it("meets a bone before the body that hides it, but not one behind a point of the body", () => {
    const model = rigged(look("pose"));
    model.group.updateMatrixWorld(true);
    expect(model.hit(ray())?.distance).toBeCloseTo(10);
    expect(model.cover(ray(), 9)?.distance).toBeCloseTo(9);
    expect(model.cover(ray(), 10)?.distance).toBeCloseTo(10);
  });

  it("meets only the body while the bones are hidden", () => {
    const model = rigged(look("object"));
    model.group.updateMatrixWorld(true);
    model.showBones(false);
    expect(model.bones.group.parent!.visible).toBe(false);
    expect([model.hit(ray())?.distance, model.cover(ray(), 10)?.distance].map(Math.round as (value?: number) => number)).toEqual([9, 9]);
    model.showBones(true);
    expect(model.hit(ray())?.distance).toBeCloseTo(10);
  });

  it("has dashes for a bone that is not there yet, and not for one that is turned", () => {
    const folded = parseBuild({ ...raw(), shapes: { ...raw().shapes, none: [...raw().shapes.rest.slice(0, 24), ...Array(8).fill([0.5, 0, 0.5]).flat()] } });
    const dashes = (shape: string) => {
      const model = createRigged(1);
      model.setBuild(folded);
      model.setGhost("posed");
      model.show(look("pose", [], shape));
      return [model.body, model.bones].map((part) => part.group.children[6].visible);
    };
    expect([dashes("none"), dashes("rest")]).toEqual([[false, true], [false, false]]);
    // The same bone, but the goal shows the body in another pose.
    folded.shapes.posed[0] += 0.1;
    expect(dashes("none")).toEqual([false, false]);
  });

  it("is one model without a rig", () => {
    const model = createRigged(1);
    model.setBuild({ ...build, rig: undefined });
    model.show(look("object"));
    expect([model.hasRig(), model.body.group.visible, model.bones.group.visible]).toEqual([false, true, false]);
  });
});
