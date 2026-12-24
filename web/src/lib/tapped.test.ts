import { describe, expect, it } from "vitest";
import { fakeStorage, throwingStorage } from "./testStorage";
import { hasTapped, saveTapped } from "./tapped";

describe("tapped", () => {
  it("is false until a number was tapped, and then stays true", () => {
    const storage = fakeStorage();
    expect(hasTapped(storage)).toBe(false);
    saveTapped(storage);
    expect(hasTapped(storage)).toBe(true);
  });

  it("reads blocked or missing storage as false, and does not throw", () => {
    expect(hasTapped(throwingStorage())).toBe(false);
    expect(hasTapped()).toBe(false);
    expect(() => saveTapped(throwingStorage())).not.toThrow();
    expect(() => saveTapped()).not.toThrow();
  });
});
