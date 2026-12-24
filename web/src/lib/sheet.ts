/** The heights the phone's sheet rests at, lowest first. */
const SNAPS = ["peek", "half", "full"] as const;
export type Snap = (typeof SNAPS)[number];

/** The sheet's handle, Back and Next, and the tabs: what a peeking sheet shows. */
const PEEK = 136;
/** What a full sheet leaves for the picture. */
const PICTURE = 176;
/** Letting go faster than this is a flick, in px/ms. */
const FLICK = 0.5;
/** How far back a drag counts for its speed, in ms. */
const LAST_MOMENT = 100;

/** The heights in px, for the height that the picture and the sheet share. */
export function snapHeights(viewportHeight: number): Record<Snap, number> {
  const half = Math.max(PEEK, Math.round(viewportHeight / 2));
  return { peek: PEEK, half, full: Math.max(half, viewportHeight - PICTURE) };
}

export const nextSnap = (snap: Snap, direction: 1 | -1): Snap => SNAPS[SNAPS.indexOf(snap) + direction] ?? snap;

/** Where a sheet that is let go settles. `velocity` is in px/ms, and positive downwards. */
export function nearestSnap(height: number, velocity: number, heights: Record<Snap, number>): Snap {
  const away = (snap: Snap) => Math.abs(heights[snap] - height);
  const nearest = SNAPS.reduce((best, snap) => (away(snap) < away(best) ? snap : best));
  return Math.abs(velocity) > FLICK ? nextSnap(nearest, velocity < 0 ? 1 : -1) : nearest;
}

/** The height at which there is something to read. */
export const raised = (snap: Snap): Snap => (snap === "peek" ? "half" : snap);

/** How fast a finger moves at `now`, in px/ms, and positive downwards. */
export function dragSpeed(points: { y: number; time: number }[], now: number): number {
  const recent = points.filter(({ time }) => now - time <= LAST_MOMENT);
  if (recent.length < 2) return 0;
  const [first, last] = [recent[0], recent[recent.length - 1]];
  return (last.y - first.y) / Math.max(1, last.time - first.time);
}
