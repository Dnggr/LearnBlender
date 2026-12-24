import type { Hotspot, Lesson } from "./lessons";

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

/** The model file shown for a step. A null step is the finished model. */
export const modelForStep = (lesson: Lesson, stepId: string | null): string =>
  lesson.steps.find((s) => s.id === stepId)?.model ?? lesson.goal.model;

/** The hotspots that are true for a model file. */
export const hotspotsForModel = (lesson: Lesson, model: string): Hotspot[] =>
  lesson.hotspots.filter((h) => (h.models ?? [lesson.goal.model]).includes(model));

/**
 * Where to show a part: on the model on screen if it is there, else on the learner's own step, the finished
 * model or the part's step. `shown` is what is on screen when that is not the learner's step. Null is the finished model.
 */
export function stepShowing(lesson: Lesson, hotspot: Hotspot, stepId: string | null, shown = stepId): string | null {
  const shows = (id: string | null) => hotspotsForModel(lesson, modelForStep(lesson, id)).includes(hotspot);
  return [shown, stepId, null, hotspot.step ?? null, ...lesson.steps.map((s) => s.id)].find(shows) ?? null;
}
