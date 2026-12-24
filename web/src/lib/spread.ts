export interface Point {
  x: number;
  y: number;
}

/** How often the points are pushed. Far more than the numbers of a lesson need. */
const ROUNDS = 200;

/**
 * Moves points apart until every two are `apart` pixels from each other, so round buttons of that size on them don't
 * overlap. Two that are too close move the same way along the line between them, so a small turn of the model moves
 * them only a little. A point in the picture stays in it; one outside is not pulled in.
 */
export function spread(points: Point[], apart: number, room: { width: number; height: number }): Point[] {
  const now = points.map(({ x, y }) => ({ x, y }));
  const keep = (value: number, start: number, size: number) => Math.min(Math.max(value, Math.min(apart / 2, start)), Math.max(size - apart / 2, start));
  for (let round = 0; round < ROUNDS; round++) {
    let moved = false;
    for (let i = 0; i < now.length; i++) {
      for (let j = i + 1; j < now.length; j++) {
        const [a, b] = [now[i], now[j]];
        const distance = Math.hypot(b.x - a.x, b.y - a.y);
        const push = (apart - distance) / 2;
        if (push < 0.01) continue;
        moved = true;
        // Points in the same place have no line between them, so each pair gets a direction of its own.
        const angle = distance > 0.01 ? Math.atan2(b.y - a.y, b.x - a.x) : i + j * 2;
        const [x, y] = [Math.cos(angle) * push, Math.sin(angle) * push];
        now[i] = { x: keep(a.x - x, points[i].x, room.width), y: keep(a.y - y, points[i].y, room.height) };
        now[j] = { x: keep(b.x + x, points[j].x, room.width), y: keep(b.y + y, points[j].y, room.height) };
      }
    }
    if (!moved) break;
  }
  return now;
}
