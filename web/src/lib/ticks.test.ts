import { describe, expect, it } from "vitest";
import { fakeStorage, throwingStorage } from "./testStorage";
import { loadTicks, saveTicks, TICKS_STORE } from "./ticks";

describe("ticks", () => {
  it("keeps the ticks of each lesson apart", () => {
    const storage = fakeStorage();
    saveTicks("8-01-fbx", ["It stands."], storage);
    saveTicks("8-03-clips", ["It walks.", "It waits."], storage);
    saveTicks("8-01-fbx", [], storage);
    expect(loadTicks("8-01-fbx", storage)).toEqual([]);
    expect(loadTicks("8-03-clips", storage)).toEqual(["It walks.", "It waits."]);
    expect(loadTicks("8-02-axes", storage)).toEqual([]);
  });

  it("reads broken or blocked storage as nothing ticked, and does not throw", () => {
    for (const value of ["{oops", "null", "7", "[1]", '{"a":"yes"}', '{"a":[1]}']) expect(loadTicks("a", fakeStorage({ [TICKS_STORE]: value })), value).toEqual([]);
    expect(loadTicks("a", throwingStorage())).toEqual([]);
    expect(() => saveTicks("a", ["b"], throwingStorage())).not.toThrow();
  });
});
