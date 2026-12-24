import { describe, expect, it } from "vitest";
import { loadStep, saveStep, STEP_STORE } from "./lessonStep";
import { fakeStorage, throwingStorage } from "./testStorage";

const LESSON = "2-03-extrude";
const STEPS = ["s1", "s2", "s3"];
const stored = (value: unknown) => fakeStorage({ [STEP_STORE]: JSON.stringify(value) });

describe("lessonStep", () => {
  it("returns null when nothing is saved, the JSON is corrupt, or storage throws", () => {
    expect(loadStep(LESSON, STEPS, fakeStorage())).toBeNull();
    expect(loadStep(LESSON, STEPS, fakeStorage({ [STEP_STORE]: "{oops" }))).toBeNull();
    for (const value of [null, 7, "s1", ["s1"], { [LESSON]: 1 }, { [LESSON]: null }]) {
      expect(loadStep(LESSON, STEPS, stored(value)), JSON.stringify(value)).toBeNull();
    }
    expect(loadStep(LESSON, STEPS, throwingStorage())).toBeNull();
    // no localStorage at all, as on the server
    expect(loadStep(LESSON, STEPS)).toBeNull();
  });

  it("returns the saved step only when it is one of validStepIds", () => {
    const storage = stored({ [LESSON]: "s2" });
    expect(loadStep(LESSON, STEPS, storage)).toBe("s2");
    expect(loadStep(LESSON, ["s1", "s3"], storage)).toBeNull();
  });

  it("saves per lesson without touching another lesson's entry", () => {
    const storage = fakeStorage();
    saveStep("1-01-view", "s3", storage);
    saveStep(LESSON, "s1", storage);
    saveStep(LESSON, "s2", storage);
    expect(loadStep("1-01-view", STEPS, storage)).toBe("s3");
    expect(loadStep(LESSON, STEPS, storage)).toBe("s2");
  });

  it("saveStep(null) removes only that lesson's entry", () => {
    const storage = stored({ "1-01-view": "s3", [LESSON]: "s2" });
    saveStep(LESSON, null, storage);
    expect(JSON.parse(storage.getItem(STEP_STORE)!)).toEqual({ "1-01-view": "s3" });
  });

  it("saveStep replaces corrupt data", () => {
    for (const value of ["{oops", "[1]", "null", '"text"']) {
      const storage = fakeStorage({ [STEP_STORE]: value });
      saveStep(LESSON, "s1", storage);
      expect(storage.getItem(STEP_STORE), value).toBe(JSON.stringify({ [LESSON]: "s1" }));
    }
  });

  it("saveStep never throws when storage throws", () => {
    expect(() => saveStep(LESSON, "s1", throwingStorage())).not.toThrow();
    expect(() => saveStep(LESSON, null, throwingStorage())).not.toThrow();
    expect(() => saveStep(LESSON, "s1")).not.toThrow();
  });
});
