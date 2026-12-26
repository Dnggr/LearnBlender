import { describe, expect, it } from "vitest";
import { wholeIds } from "./wholeIds";

describe("wholeIds", () => {
  it("keeps a lesson number on one line", () => {
    expect(wholeIds("Lesson 1-02 shows it, and lesson 2-11 too.")).toBe("Lesson 1\u201102 shows it, and lesson 2\u201111 too.");
  });

  it("leaves other hyphens and minus signs alone", () => {
    for (const text of ["step-by-step", "Type -0.2.", "Shift + A", "x-axis"]) expect(wholeIds(text)).toBe(text);
  });
});
