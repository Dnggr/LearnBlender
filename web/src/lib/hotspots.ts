import type { Hotspot } from "./lessons";

export type Vec3 = [number, number, number];

/** Blender is Z up; the exported .glb files and three.js are Y up. */
export const blenderToThree = ([x, y, z]: Vec3): Vec3 => [x, z, 0 - y];

/** The hotspot with a pick point (`at` or `also`) closest to a point in three.js space, or null if none is within maxDistance. */
export function nearestHotspot(point: Vec3, hotspots: Hotspot[], maxDistance: number): Hotspot | null {
  let nearest: Hotspot | null = null;
  let best = maxDistance;
  for (const h of hotspots) {
    for (const pickPoint of [h.at, ...(h.also ?? [])]) {
      const [x, y, z] = blenderToThree(pickPoint);
      const distance = Math.hypot(point[0] - x, point[1] - y, point[2] - z);
      if (distance <= best) {
        nearest = h;
        best = distance;
      }
    }
  }
  return nearest;
}

/** The hotspots that belong to a step. A null step is the finished model, which shows them all. */
export const hotspotsForStep = (hotspots: Hotspot[], stepId: string | null): Hotspot[] =>
  stepId === null ? hotspots : hotspots.filter((h) => h.step === stepId);
