import { describe, expect, it } from "vitest";
import { layPie, PIE_KEYS } from "./pie";

/** top, right, bottom, left */
const sizes = [
  { width: 140, height: 44 },
  { width: 110, height: 44 },
  { width: 130, height: 44 },
  { width: 64, height: 44 },
];
const boxes = (at: { x: number; y: number }, viewer: { width: number; height: number }) =>
  layPie(at, viewer, sizes, 4).map(({ x, y }, i) => ({ left: x - sizes[i].width / 2, right: x + sizes[i].width / 2, top: y - 22, bottom: y + 22 }));

describe("layPie", () => {
  it("puts the four items above, right, below and left of the point", () => {
    const [top, right, bottom, left] = layPie({ x: 400, y: 300 }, { width: 800, height: 600 }, sizes, 4);
    expect([top.x, bottom.x]).toEqual([400, 400]);
    expect([right.y, left.y]).toEqual([300, 300]);
    expect(top.y).toBeLessThan(300);
    expect(bottom.y).toBeGreaterThan(300);
    expect(right.x).toBeGreaterThan(400);
    expect(left.x).toBeLessThan(400);
  });

  it("leaves the point itself free", () => {
    for (const box of boxes({ x: 400, y: 300 }, { width: 800, height: 600 })) {
      expect(box.left < 418 && box.right > 382 && box.top < 318 && box.bottom > 282).toBe(false);
    }
  });

  // 100 px is what a full sheet and the bar leave of the picture on a phone
  for (const viewer of [{ width: 880, height: 560 }, { width: 360, height: 230 }, { width: 360, height: 144 }, { width: 360, height: 100 }]) {
    it(`stays inside a viewer of ${viewer.width}x${viewer.height}, with no item over another`, () => {
      for (const x of [-20, 0, viewer.width / 2, viewer.width]) {
        for (const y of [-20, 0, viewer.height / 2, viewer.height]) {
          const all = boxes({ x, y }, viewer);
          for (const box of all) {
            expect(box.left).toBeGreaterThanOrEqual(0);
            expect(box.top).toBeGreaterThanOrEqual(0);
            expect(box.right).toBeLessThanOrEqual(viewer.width);
            expect(box.bottom).toBeLessThanOrEqual(viewer.height);
          }
          all.forEach((a, i) =>
            all.slice(i + 1).forEach((b) => expect(a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom).toBe(false)),
          );
        }
      }
    });
  }
});

describe("PIE_KEYS", () => {
  it("sends each arrow key to the item on that side", () => {
    expect(PIE_KEYS).toEqual({ ArrowUp: 0, ArrowRight: 1, ArrowDown: 2, ArrowLeft: 3 });
  });
});
