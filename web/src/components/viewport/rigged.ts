import * as THREE from "three";
import { shapePositions, type Build } from "../../lib/build";
import { splitLook, splitRig } from "../../lib/rig";
import { createModel, type Look } from "./model";

/** The model of a lesson, as `createModel` makes it. With a rig it is two of them: the body, and the bones in front of it. */
export function createRigged(pixelRatio: number) {
  const [body, bones] = [createModel(pixelRatio), createModel(pixelRatio, true)];
  const group = new THREE.Group();
  // `createModel` hides and shows its own group, so the switch for the bones is one around it.
  const front = new THREE.Group();
  front.add(bones.group);
  group.add(body.group, front);
  let parts: ReturnType<typeof splitRig> = null;
  let ghost: string | null = null;
  let now: string | null = null;
  /** Dashes of bones for a body that stands in another pose would hang in the air, so they show only in the same pose. */
  const updateGhost = () => {
    if (!parts) return;
    const [from, goal] = [now, ghost].map((shape) => shape !== null && shapePositions(parts!.body, shape));
    const own = parts.body.groups[parts.body.objects!.at(-1)!].flatMap((face) => parts!.body.faces[face]);
    const same = from && goal && own.every((vertex) => [0, 1, 2].every((axis) => Math.abs(from[vertex * 3 + axis] - goal[vertex * 3 + axis]) < 0.002));
    bones.setGhost(same ? ghost : null);
  };
  const hitOn = ({ group, faces }: typeof body, ray: THREE.Raycaster) => (group.visible ? ray.intersectObject(faces, false)[0] : undefined);
  return {
    group,
    body,
    bones,
    hasRig: () => parts !== null,
    showBones(on: boolean) {
      front.visible = on;
    },
    setBuild(build: Build | null) {
      parts = build && splitRig(build);
      ghost = now = null;
      body.setBuild(parts ? parts.body : build);
      bones.setBuild(parts ? parts.bones : null);
    },
    /** See `Stage.show`. */
    show(look: Look, to?: Look, mix = 0) {
      if (!parts) return body.show(look, to, mix);
      const [from, into] = [splitLook(parts, look), to && splitLook(parts, to)];
      body.show(from.body, into?.body, mix);
      bones.show(from.bones, into?.bones, mix);
      const shape = to && mix >= 1 ? to.model : look.model;
      if (shape !== now) {
        now = shape;
        updateGhost();
      }
    },
    setGhost(shape: string | null) {
      body.setGhost(parts ? null : shape); // the body is all there from the start
      ghost = shape;
      if (parts) updateGhost();
      else bones.setGhost(null);
    },
    updateOutline(camera: THREE.Camera) {
      body.updateOutline(camera);
      bones.updateOutline(camera);
    },
    /** What a ray meets first. Bones are drawn over the body, so that is one even where the body is nearer. */
    hit: (ray: THREE.Raycaster) => (front.visible ? hitOn(bones, ray) : undefined) ?? hitOn(body, ray),
    /** What lies over a point at this distance on the ray. A point on a bone inside the body shows, and so does one on the body with a bone behind it. */
    cover(ray: THREE.Raycaster, distance: number) {
      const bone = front.visible ? hitOn(bones, ray) : undefined;
      return bone && bone.distance < distance + 0.02 ? bone : hitOn(body, ray);
    },
  };
}
