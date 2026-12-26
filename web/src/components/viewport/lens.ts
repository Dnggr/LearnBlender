import type { View } from "@/lib/frames";

/**
 * The lens of the camera. The views straight at a side are flat like a drawing, as Blender's are: it draws them
 * orthographic. Here a very long lens from very far away does that. It is less than a pixel off, and the way there from
 * the ordinary lens has no jump, which a change to another kind of camera would have.
 */

/** The angle of the ordinary lens from the top of the picture to the bottom, in degrees. */
export const LENS = 32;
/** How much further away the camera is at its flattest. */
const LONGEST = 120;

/** How flat each view is: 0 for the ordinary lens, 1 for a flat drawing. */
export const FLAT: Record<View, number> = { above: 0, below: 0, front: 1, right: 1, top: 1, bottom: 1 };

/**
 * The lens for `flat`, 0 to 1. The camera has to stand `away` times as far off as with the ordinary lens. Then what it
 * looks at keeps its size, and only the difference between near and far things goes.
 */
export function lensAt(flat: number): { fov: number; away: number } {
  const away = 1 / (1 - flat * (1 - 1 / LONGEST));
  const half = Math.tan((LENS * Math.PI) / 360) / away;
  return { fov: (Math.atan(half) * 360) / Math.PI, away };
}
