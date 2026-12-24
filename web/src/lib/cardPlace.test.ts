import { describe, expect, it } from "vitest";
import { placeCard } from "./cardPlace";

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
