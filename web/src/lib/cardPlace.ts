interface Point {
  x: number;
  y: number;
}
interface Size {
  width: number;
  height: number;
}

export type Side = "left" | "right";

/** A part this close to the middle does not make the card change sides, in pixels. */
export const SIDE_SLACK = 8;
/** How far the line stays from the card's round corners. */
const CORNER = 12;

const clamp = (value: number, min: number, max: number) => Math.max(min, Math.min(max, value));

/**
 * Where the card of a part goes in the viewer: on the side away from the part and level with it, but always `margin`
 * inside the viewer. `anchor` is the point on the card's near edge where the line to the part starts. `stay` is the
 * side the card is on already.
 */
export function placeCard(part: Point, viewer: Size, card: Size, margin: number, stay?: Side): { left: number; top: number; side: Side; anchor: Point } {
  const past = part.x - viewer.width / 2;
  const side = stay && Math.abs(past) <= SIDE_SLACK ? stay : past < 0 ? "right" : "left";
  const left = side === "right" ? viewer.width - margin - card.width : margin;
  // `margin` is the last word, so a card that is too tall keeps its top.
  const top = Math.max(margin, Math.min(viewer.height - margin - card.height, part.y - card.height / 2));
  return {
    left,
    top,
    side,
    anchor: { x: side === "right" ? left : left + card.width, y: clamp(part.y, top + CORNER, top + card.height - CORNER) },
  };
}
