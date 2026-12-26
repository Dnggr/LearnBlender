import { describe, expect, it } from "vitest";
import { unbroken } from "./unbroken";

/** The text with a sign for each space and hyphen that no line can end at. */
const seen = (text: string) => unbroken(text).replace(/\u00a0/g, "_").replace(/\u2011/g, "~");

describe("unbroken", () => {
  it("keeps lesson numbers, keys and units on one line", () => {
    expect(seen("Lesson 1-02 shows it, and lesson 10-07 too.")).toBe("Lesson 1~02 shows it, and lesson 10~07 too.");
    expect(seen("Press Shift + Ctrl + V, then Alt + R.")).toBe("Press Shift_+_Ctrl_+_V, then Alt_+_R.");
    expect(seen("Press R, X, -15 and Enter, then S, 0.5 and Enter.")).toBe("Press R,_X,_-15 and Enter, then S,_0.5 and Enter.");
    expect(seen("It is 1.5 m high and 20 cm wide.")).toBe("It is 1.5_m high and 20_cm wide.");
  });

  it("leaves everything else alone", () => {
    for (const text of ["step-by-step", "Type -0.2.", "x-axis", "5 more steps", "In Edit Mode, 3 is face select."]) expect(seen(text)).toBe(text);
  });
});
