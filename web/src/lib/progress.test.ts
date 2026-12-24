import { describe, expect, it } from "vitest";
import { loadProgress, markPassed, PROGRESS_STORE } from "./progress";

function fakeStorage(value?: string): Storage {
  const map = new Map<string, string>(value === undefined ? [] : [[PROGRESS_STORE, value]]);
  return {
    get length() {
      return map.size;
    },
    key: (i) => [...map.keys()][i] ?? null,
    getItem: (k) => map.get(k) ?? null,
    setItem: (k, v) => void map.set(k, v),
    removeItem: (k) => void map.delete(k),
    clear: () => map.clear(),
  };
}

const blocked = () => {
  throw new Error("storage is blocked");
};
const throwingStorage = (): Storage => ({ ...fakeStorage(), getItem: blocked, setItem: blocked });

const first = new Date("2026-12-24T10:00:00.000Z");
const later = new Date("2026-12-25T10:00:00.000Z");

describe("progress", () => {
  it("loads {} for missing, corrupt JSON, a non-object, and a storage that throws", () => {
    expect(loadProgress(fakeStorage())).toEqual({});
    expect(loadProgress(fakeStorage("{oops"))).toEqual({});
    for (const value of ["null", "7", '"text"', "[1,2]"]) expect(loadProgress(fakeStorage(value)), value).toEqual({});
    expect(loadProgress(throwingStorage())).toEqual({});
    // no localStorage at all, as on the server
    expect(loadProgress()).toEqual({});
  });

  it("drops malformed entries and keeps the good ones", () => {
    const good = { passedAt: first.toISOString(), passed: 4, total: 4 };
    const stored = { good, a: null, b: "yes", c: { passedAt: 5, passed: 4, total: 4 }, d: { passedAt: first.toISOString() } };
    expect(loadProgress(fakeStorage(JSON.stringify(stored)))).toEqual({ good });
  });

  it("markPassed stores passedAt, passed and total and keeps other lessons", () => {
    const storage = fakeStorage();
    markPassed("1-01-view", 2, 2, first, storage);
    const progress = markPassed("2-03-extrude", 4, 4, later, storage);
    expect(progress).toEqual({
      "1-01-view": { passedAt: first.toISOString(), passed: 2, total: 2 },
      "2-03-extrude": { passedAt: later.toISOString(), passed: 4, total: 4 },
    });
    expect(loadProgress(storage)).toEqual(progress);
  });

  it("markPassed keeps the first passedAt when passed again", () => {
    const storage = fakeStorage();
    markPassed("2-03-extrude", 4, 4, first, storage);
    markPassed("2-03-extrude", 5, 5, later, storage);
    expect(loadProgress(storage)).toEqual({ "2-03-extrude": { passedAt: first.toISOString(), passed: 5, total: 5 } });
  });

  it("markPassed does not throw when storage is blocked", () => {
    expect(markPassed("2-03-extrude", 4, 4, first, throwingStorage())).toHaveProperty("2-03-extrude");
  });
});
