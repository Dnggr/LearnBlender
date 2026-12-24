interface Point {
  x: number;
  y: number;
}
interface Size {
  width: number;
  height: number;
}

/** The arrow keys of a round menu: each goes to the item on its side. The items are in the order top, right, bottom, left. */
export const PIE_KEYS: Record<string, number> = { ArrowUp: 0, ArrowRight: 1, ArrowDown: 2, ArrowLeft: 3 };

/** Free room round the point, from the middle to an item, in pixels. */
const HOLE = 26;
const GAP = 2;

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

/**
 * The middles of the four items of a round menu at a point: top, right, bottom, left. The whole menu moves to stay
 * `margin` inside the viewer. In a low viewer the top and bottom items come closer, and the ones beside them make room.
 */
export function layPie(at: Point, viewer: Size, sizes: Size[], margin: number): Point[] {
  const [top, right, bottom, left] = sizes;
  const tall = Math.max(top.height, bottom.height);
  const rise = Math.min(HOLE + tall / 2, (viewer.height - tall) / 2 - margin);
  const beside = Math.max(left.height, right.height);
  const low = rise < (tall + beside) / 2 + GAP;
  const reach = low ? Math.max(HOLE, Math.max(top.width, bottom.width) / 2 + GAP) : HOLE;
  const half = Math.max(top.width, bottom.width) / 2;
  const x = clamp(at.x, margin + Math.max(half, reach + left.width), viewer.width - margin - Math.max(half, reach + right.width));
  const y = clamp(at.y, margin + rise + tall / 2, viewer.height - margin - rise - tall / 2);
  return [
    { x, y: y - rise },
    { x: x + reach + right.width / 2, y },
    { x, y: y + rise },
    { x: x - reach - left.width / 2, y },
  ];
}
