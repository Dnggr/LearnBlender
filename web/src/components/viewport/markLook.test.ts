import { describe, expect, it } from "vitest";
import { MARK_LOOKS, markLook } from "./markLook";

/** How wide a mark is drawn with its ring, in pixels: on a phone, and from the `md` width on. */
const drawn = (look: string) => {
  const px = (pattern: RegExp) => Number(look.match(pattern)![1]);
  const [phoneRing, wideRing] = [px(/(?:^| )ring-(\d)/), px(/ md:ring-(\d)/)];
  return { phone: px(/(?:^| )size-\[(\d+)px\]/) + phoneRing * 2, wide: px(/ md:size-\[(\d+)px\]/) + wideRing * 2 };
};

describe("markLook", () => {
  it("picks the open part first, then a part of the step on show", () => {
    expect(markLook(true, true)).toBe(MARK_LOOKS.open);
    expect(markLook(true, false)).toBe(MARK_LOOKS.open);
    expect(markLook(false, true)).toBe(MARK_LOOKS.own);
    expect(markLook(false, false)).toBe(MARK_LOOKS.other);
  });

  it("draws small marks on a phone, where the model is small, and each kind in its own size", () => {
    const [open, own, other] = [MARK_LOOKS.open, MARK_LOOKS.own, MARK_LOOKS.other].map(drawn);
    expect(own.phone).toBeLessThanOrEqual(28);
    expect(open.phone).toBeGreaterThan(own.phone);
    expect(own.phone).toBeGreaterThan(other.phone);
    // all inside the tap area of 44 px
    for (const { phone, wide } of [open, own, other]) expect(Math.max(phone, wide)).toBeLessThanOrEqual(44);
    expect(own.wide).toBe(40);
  });

  it("writes the numbers of a phone in pixels, so large text does not push them out of the small marks", () => {
    for (const look of Object.values(MARK_LOOKS)) expect(look).toMatch(/(?:^| )text-\[\d+px\]/);
  });
});
