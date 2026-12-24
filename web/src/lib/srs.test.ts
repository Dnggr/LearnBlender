import { describe, expect, it } from "vitest";
import { formatGap, isDue, review } from "./srs";

const DAY = 86_400_000;

describe("spaced repetition", () => {
  it("stretches the gap with each good review", () => {
    const t = 0;
    const a = review(undefined, "good", t);
    expect(a.due).toBe(DAY);
    const b = review(a, "good", a.due);
    expect(b.interval).toBe(4);
    const c = review(b, "good", b.due);
    expect(c.interval).toBe(10);
  });
  it("brings a forgotten card back in 10 minutes and resets it", () => {
    const b = review(review(undefined, "good", 0), "good", DAY);
    const f = review(b, "again", 5 * DAY);
    expect(f.due - 5 * DAY).toBe(10 * 60_000);
    expect(f.reps).toBe(0);
    expect(f.lapses).toBe(1);
    expect(f.ease).toBeLessThan(b.ease);
    expect(review(f, "good", f.due).interval).toBe(1);
  });
  it("knows when a card is due", () => {
    const c = review(undefined, "good", 0);
    expect(isDue(c, DAY - 1)).toBe(false);
    expect(isDue(c, DAY)).toBe(true);
    expect(isDue(undefined)).toBe(false);
  });
  it("formats gaps", () => {
    expect(formatGap(10 * 60_000)).toBe("10 min");
    expect(formatGap(DAY)).toBe("1 day");
    expect(formatGap(4 * DAY)).toBe("4 days");
    expect(formatGap(90 * DAY)).toBe("3 months");
  });
});
