import * as THREE from "three";
import type { Build } from "../../lib/build";
import { splitLook, splitRig } from "../../lib/rig";
import { createModel, type Look } from "./model";

/** The model of a lesson, as `createModel` makes it. With a rig it is two of them: the body, and the bones in front of it. */
export function createRigged(pixelRatio: number) {
  const [body, bones] = [createModel(pixelRatio), createModel(pixelRatio, true)];
  const group = new THREE.Group();
  group.add(body.group, bones.group);
  let parts: ReturnType<typeof splitRig> = null;
  const hitOn = ({ group, faces }: typeof body, ray: THREE.Raycaster) => (group.visible ? ray.intersectObject(faces, false)[0] : undefined);
  return {
    group,
    body,
    bones,
    hasRig: () => parts !== null,
    setBuild(build: Build | null) {
      parts = build && splitRig(build);
      body.setBuild(parts ? parts.body : build);
      bones.setBuild(parts ? parts.bones : null);
    },
    /** See `Stage.show`. */
    show(look: Look, to?: Look, mix = 0) {
      if (!parts) return body.show(look, to, mix);
      const [from, into] = [splitLook(parts, look), to && splitLook(parts, to)];
      body.show(from.body, into?.body, mix);
      bones.show(from.bones, into?.bones, mix);
    },
    setGhost(shape: string | null) {
      // The dashes of a body in another pose would hide it. Those of its bones say the same.
      body.setGhost(parts ? null : shape);
      if (parts) bones.setGhost(shape);
    },
    updateOutline(camera: THREE.Camera) {
      body.updateOutline(camera);
      bones.updateOutline(camera);
    },
    /** What a ray meets first. Bones are drawn over the body, so that is one even where the body is nearer. */
    hit: (ray: THREE.Raycaster) => hitOn(bones, ray) ?? hitOn(body, ray),
    /** What lies over a point at this distance on the ray. A point on a bone inside the body shows, and so does one on the body with a bone behind it. */
    cover(ray: THREE.Raycaster, distance: number) {
      const bone = hitOn(bones, ray);
      return bone && bone.distance < distance + 0.02 ? bone : hitOn(body, ray);
    },
  };
}
