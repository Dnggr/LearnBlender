import { describe, expect, it } from "vitest";
import { dragSpeed, nearestSnap, nextSnap, raised, snapHeights } from "./sheet";

const heights = snapHeights(640);

describe("snapHeights", () => {
  it("gives the three heights of the sheet", () => {
    expect(heights).toEqual({ peek: 136, half: 320, full: 464 });
  });

  it("never goes below peek, and never gets lower on the way up", () => {
    expect(snapHeights(300).full).toBeGreaterThanOrEqual(136);
    for (const height of [0, 200, 300, 340, 400]) {
      const { peek, half, full } = snapHeights(height);
      expect(half).toBeGreaterThanOrEqual(peek);
      expect(full).toBeGreaterThanOrEqual(half);
    }
  });
});

describe("nearestSnap", () => {
  it("settles on the nearest height when let go slowly", () => {
    expect(nearestSnap(300, 0, heights)).toBe("half");
    expect(nearestSnap(150, 0.4, heights)).toBe("peek");
    expect(nearestSnap(420, -0.4, heights)).toBe("full");
  });

  it("goes one height further with a flick", () => {
    expect(nearestSnap(300, -0.8, heights)).toBe("full");
    expect(nearestSnap(300, 0.8, heights)).toBe("peek");
  });

  it("stays at the ends", () => {
    expect(nearestSnap(460, -2, heights)).toBe("full");
    expect(nearestSnap(140, 2, heights)).toBe("peek");
  });
});

describe("nextSnap", () => {
  it("moves one height and stops at the ends", () => {
    expect(nextSnap("peek", 1)).toBe("half");
    expect(nextSnap("half", -1)).toBe("peek");
    expect(nextSnap("full", 1)).toBe("full");
    expect(nextSnap("peek", -1)).toBe("peek");
  });
});

describe("raised", () => {
  it("opens only a sheet that peeks", () => {
    expect([raised("peek"), raised("half"), raised("full")]).toEqual(["half", "half", "full"]);
  });
});

describe("dragSpeed", () => {
  it("is positive downwards, in px per ms", () => {
    expect(dragSpeed([{ y: 100, time: 0 }, { y: 140, time: 50 }], 50)).toBeCloseTo(0.8);
    expect(dragSpeed([{ y: 140, time: 0 }, { y: 100, time: 50 }], 50)).toBeCloseTo(-0.8);
  });

  it("only counts the last moment, so a finger that stopped does not flick", () => {
    expect(dragSpeed([{ y: 300, time: 0 }, { y: 100, time: 100 }], 400)).toBe(0);
    expect(dragSpeed([{ y: 300, time: 0 }, { y: 100, time: 100 }, { y: 100, time: 390 }], 400)).toBe(0);
    expect(dragSpeed([], 400)).toBe(0);
  });
});
