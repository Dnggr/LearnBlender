import { describe, expect, it } from "vitest";
import { placeCard, placeClear, type Box } from "./cardPlace";

const viewer = { width: 1000, height: 600 };
const card = { width: 300, height: 400 };
const MARGIN = 8;
const place = (x: number, y: number, stay?: "left" | "right") => placeCard({ x, y }, viewer, card, MARGIN, stay);

describe("placeCard", () => {
  it("puts the card on the side away from the part", () => {
    expect(place(200, 300).left).toBe(1000 - 8 - 300);
    expect(place(800, 300).left).toBe(8);
  });

  it("centres the card on the part, but keeps it inside the viewer", () => {
    expect(place(200, 300).top).toBe(100);
    expect(place(200, 250).top).toBe(50);
    for (const y of [-500, 0, 20, 580, 600, 2000]) {
      const { top } = place(200, y);
      expect(top).toBeGreaterThanOrEqual(MARGIN);
      expect(top + card.height).toBeLessThanOrEqual(viewer.height - MARGIN);
    }
  });

  it("keeps the top in view when the card is taller than the viewer", () => {
    expect(placeCard({ x: 200, y: 300 }, viewer, { width: 300, height: 900 }, MARGIN).top).toBe(MARGIN);
  });

  it("starts the line on the edge that faces the part, level with it where the card is", () => {
    expect(place(200, 300).anchor).toEqual({ x: 692, y: 300 });
    expect(place(800, 300).anchor).toEqual({ x: 308, y: 300 });
    for (const y of [-100, 0, 600, 900]) {
      const { top, anchor } = place(200, y);
      expect(anchor.y).toBeGreaterThan(top);
      expect(anchor.y).toBeLessThan(top + card.height);
    }
  });

  it("does not jump from side to side when the part wobbles round the middle", () => {
    expect(place(496, 300, "left").left).toBe(8);
    expect(place(504, 300, "right").left).toBe(692);
    expect(place(480, 300, "left").left).toBe(692);
    expect(place(520, 300, "right").left).toBe(8);
  });
});

describe("placeClear", () => {
  const small = { width: 240, height: 120 };
  const box = (left: number, top: number, right: number, bottom: number): Box => ({ left, top, right, bottom });
  /** four legs under a slab */
  const legs = [box(200, 300, 240, 480), box(400, 340, 440, 560), box(600, 260, 640, 420), box(760, 300, 800, 500)];
  const slab = [box(200, 200, 800, 340)];
  const part = { x: 220, y: 400 };
  const over = (at: { left: number; top: number }, boxes: Box[]) =>
    boxes.filter((b) => at.left < b.right && at.left + small.width > b.left && at.top < b.bottom && at.top + small.height > b.top);

  it("covers none of what changes, and stays inside", () => {
    for (const [x, y] of [[220, 400], [420, 450], [620, 340], [780, 400]]) {
      const at = placeClear({ x, y }, viewer, small, MARGIN, { change: legs, model: slab });
      expect(over(at, legs)).toEqual([]);
      expect(at.left).toBeGreaterThanOrEqual(MARGIN);
      expect(at.top).toBeGreaterThanOrEqual(MARGIN);
      expect(at.left + small.width).toBeLessThanOrEqual(viewer.width - MARGIN);
      expect(at.top + small.height).toBeLessThanOrEqual(viewer.height - MARGIN);
    }
  });

  it("stays off the rest of the model when there is room for that", () => {
    expect(over(placeClear(part, viewer, small, MARGIN, { change: legs, model: slab }), slab)).toEqual([]);
  });

  it("goes near the part", () => {
    const only = [box(200, 300, 240, 480)];
    const at = placeClear(part, viewer, small, MARGIN, { change: only, model: [] });
    expect(Math.hypot(at.anchor.x - part.x, at.anchor.y - part.y)).toBeLessThan(120);
  });

  it("covers as little as possible when nowhere is clear", () => {
    // Only the bottom right corner has one box, and everywhere else there are more.
    const everywhere = [box(0, 0, 1000, 600), box(0, 0, 1000, 450), box(0, 0, 700, 600)];
    const at = placeClear(part, viewer, small, MARGIN, { change: everywhere, model: [] });
    expect(at.left).toBeGreaterThanOrEqual(700);
    expect(at.top).toBeGreaterThanOrEqual(450);
  });

  it("stays where it is while that covers nothing that changes", () => {
    const stay = { left: 8, top: 8 };
    expect(placeClear(part, viewer, small, MARGIN, { change: legs, model: slab }, stay)).toMatchObject(stay);
    const moved = placeClear(part, viewer, small, MARGIN, { change: [...legs, box(20, 20, 60, 60)], model: slab }, stay);
    expect(over(moved, [box(20, 20, 60, 60)])).toEqual([]);
  });

  it("keeps its place for a new action too, when that is still good", () => {
    const good = placeClear(part, viewer, small, MARGIN, { change: legs, model: slab });
    const next = placeClear({ x: 420, y: 450 }, viewer, small, MARGIN, { change: legs, model: slab }, good, true);
    expect(next).toMatchObject({ left: good.left, top: good.top });
    const onSlab = { left: 380, top: 210 };
    expect(over(placeClear(part, viewer, small, MARGIN, { change: legs.slice(0, 1), model: slab }, onSlab, true), slab)).toEqual([]);
  });

  it("does not swap one covered place for another that is hardly better", () => {
    const all = [box(-100, -100, 1100, 700)];
    expect(placeClear(part, viewer, small, MARGIN, { change: all, model: [] }, { left: 300, top: 200 })).toMatchObject({ left: 300, top: 200 });
  });

  it("starts the line on the card's edge, towards the part", () => {
    const { left, top, anchor } = placeClear(part, viewer, small, MARGIN, { change: legs, model: slab });
    const onEdge = [left, left + small.width].includes(anchor.x) || [top, top + small.height].includes(anchor.y);
    expect(onEdge).toBe(true);
    expect(anchor.x).toBeGreaterThanOrEqual(left);
    expect(anchor.x).toBeLessThanOrEqual(left + small.width);
  });
});
