import * as THREE from "three";
import { shapePositions, type Build } from "../../lib/build";
import type { Vec3 } from "../../lib/hotspots";

/** A place on the surface of a model: three corners of a face, and where the place is as seen from them. */
export interface Anchor {
  corners: [number, number, number];
  /** along the two sides from the first corner, and out of the face in metres */
  at: Vec3;
}

const corner = (positions: ArrayLike<number>, vertex: number) => new THREE.Vector3(positions[vertex * 3], positions[vertex * 3 + 1], positions[vertex * 3 + 2]);

/** Fixes a point to the face it is nearest to in a shape, so that it can go with that face when the model moves. */
export function anchorOf(build: Build, shape: string, point: Vec3): Anchor | null {
  const positions = shapePositions(build, shape);
  const [place, near] = [new THREE.Vector3(...point), new THREE.Vector3()];
  let best: { distance: number; corners: Anchor["corners"]; sides: [THREE.Vector3, THREE.Vector3, THREE.Vector3] } | null = null;
  for (const face of build.faces) {
    for (let i = 2; i < face.length; i++) {
      const corners: Anchor["corners"] = [face[0], face[i - 1], face[i]];
      const [a, b, c] = corners.map((vertex) => corner(positions, vertex));
      const triangle = new THREE.Triangle(a, b, c);
      if (triangle.getArea() < 1e-7) continue; // folded away
      const distance = triangle.closestPointToPoint(place, near).distanceTo(place);
      if (!best || distance < best.distance) best = { distance, corners, sides: [a, b, c] };
    }
  }
  if (!best) return null;
  const [a, b, c] = best.sides;
  const [one, two] = [b.sub(a), c.sub(a)];
  const out = new THREE.Vector3().crossVectors(one, two).normalize();
  const at = place.sub(a).applyMatrix3(new THREE.Matrix3().set(one.x, two.x, out.x, one.y, two.y, out.y, one.z, two.z, out.z).invert());
  return { corners: best.corners, at: [at.x, at.y, at.z] };
}

/** Where the place of an anchor is in a model that has moved: part of the way (`mix`) from one list of positions to another. */
export function placeOfAnchor({ corners, at }: Anchor, from: ArrayLike<number>, to: ArrayLike<number>, mix: number): Vec3 {
  const [a, b, c] = corners.map((vertex) => corner(from, vertex).lerp(corner(to, vertex), mix));
  const [one, two] = [b.sub(a), c.sub(a)];
  const out = new THREE.Vector3().crossVectors(one, two).normalize();
  const place = a.addScaledVector(one, at[0]).addScaledVector(two, at[1]).addScaledVector(out, at[2]);
  return [place.x, place.y, place.z];
}
