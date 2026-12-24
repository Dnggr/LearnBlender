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

export interface Box {
  left: number;
  top: number;
  right: number;
  bottom: number;
}
export interface Place {
  left: number;
  top: number;
}

/** The space between the places that are tried, in pixels. */
const STEP = 12;
/** How a place is judged once it covers nothing that changes. */
const COST = { model: 100, crossing: 0.5, above: 0.1, move: 0.5 };

/** Whole pixels from `min` to `max`, with both ends. */
const steps = (min: number, max: number) => {
  if (max <= min) return [min];
  const count = Math.ceil((max - min) / STEP);
  return Array.from({ length: count + 1 }, (_, i) => Math.round(min + ((max - min) * i) / count));
};

/** The point on the card's edge that is nearest to the part. */
export const anchorTo = ({ x, y }: Point, { left, top }: Place, card: Size): Point => {
  const near = { x: clamp(x, left + CORNER, left + card.width - CORNER), y: clamp(y, top + CORNER, top + card.height - CORNER) };
  const past = { x: x < left ? left - x : x - left - card.width, y: y < top ? top - y : y - top - card.height };
  return past.x > past.y ? { x: x < left ? left : left + card.width, y: near.y } : { x: near.x, y: y < top ? top : top + card.height };
};

/** Whether a line goes through a box. */
const crosses = (from: Point, to: Point, box: Box) => {
  let [start, end] = [0, 1];
  for (const [at, along, min, max] of [
    [from.x, to.x - from.x, box.left, box.right],
    [from.y, to.y - from.y, box.top, box.bottom],
  ]) {
    if (along === 0) {
      if (at < min || at > max) return false;
      continue;
    }
    const [a, b] = [(min - at) / along, (max - at) / along];
    start = Math.max(start, Math.min(a, b));
    end = Math.min(end, Math.max(a, b));
  }
  return start < end;
};

/**
 * Where a small card goes while the part is being made. It covers nothing in `change`, or as little as there is no
 * way round. After that it stays off the rest of the `model`, near the part, with a line that crosses no other change.
 * `stay` is where the card is: it only moves when it covers a change and there is a much better place. With `fresh`,
 * for a new action, it also moves for a place that is clearly better in another way.
 */
export function placeClear(
  part: Point,
  viewer: Size,
  card: Size,
  margin: number,
  { change, model }: { change: Box[]; model: Box[] },
  stay?: Place,
  fresh = false,
): Place & { anchor: Point } {
  const covered = ({ left, top }: Place, boxes: Box[]) =>
    boxes.reduce((sum, box) => {
      const width = Math.min(box.right, left + card.width) - Math.max(box.left, left);
      const height = Math.min(box.bottom, top + card.height) - Math.max(box.top, top);
      return width > 0 && height > 0 ? sum + width * height : sum;
    }, 0);
  const done = (place: Place) => ({ left: place.left, top: place.top, anchor: anchorTo(part, place, card) });

  const now = stay && covered(stay, change);
  if (stay && !fresh && now === 0) return done(stay);

  const inPart = ({ left, top, right, bottom }: Box) => part.x >= left && part.x <= right && part.y >= top && part.y <= bottom;
  const others = change.filter((box) => !inPart(box));
  const cost = (place: Place) => {
    const anchor = anchorTo(part, place, card);
    return (
      (COST.model * covered(place, model)) / (card.width * card.height) +
      Math.hypot(anchor.x - part.x, anchor.y - part.y) / Math.hypot(viewer.width, viewer.height) +
      (others.some((box) => crosses(part, anchor, box)) ? COST.crossing : 0) +
      (place.top + card.height < part.y ? COST.above : 0) +
      (stay && Math.hypot(place.left - stay.left, place.top - stay.top) > 1 ? COST.move : 0)
    );
  };
  const [right, bottom] = [viewer.width - margin - card.width, viewer.height - margin - card.height];
  const places = steps(margin, right).flatMap((left) => steps(margin, bottom).map((top) => ({ left, top })));
  if (stay) places.push({ left: Math.max(margin, Math.min(right, stay.left)), top: Math.max(margin, Math.min(bottom, stay.top)) });
  const covers = places.map((place) => covered(place, change));
  const least = Math.min(...covers);
  if (stay && !fresh && now! <= least * 2) return done(stay);
  const best = places
    .filter((_, i) => covers[i] === least)
    .map((place) => ({ place, cost: cost(place) }))
    .reduce((a, b) => (b.cost < a.cost ? b : a));
  return done(best.place);
}
