import { describe, expect, it } from "vitest";
import { countPassed, groupByLevel, LEVELS, nextLesson } from "./course";
import { LESSONS } from "./allLessons";

const lesson = (level: number, order: number) => ({ id: `${level}-${order}`, level, order });
const ids = (lessons: { id: string }[]) => lessons.map((l) => l.id);
const passed = (...list: string[]) => new Set(list);

const one = [lesson(2, 3)];
// out of order on purpose; as text, "2-10" would come before "2-9"
const many = [lesson(3, 1), lesson(2, 10), lesson(1, 2), lesson(2, 9), lesson(1, 1)];
const manyInOrder = ["1-1", "1-2", "2-9", "2-10", "3-1"];

describe("LEVELS", () => {
  it("has the 13 levels in order, each with a name and what you learn", () => {
    expect(LEVELS.map((l) => l.number)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]);
    for (const level of LEVELS) expect(level.name && level.learn, `level ${level.number}`).toBeTruthy();
  });

  it("has a level for every lesson, so none is missing from the list", () => {
    expect(groupByLevel(LESSONS).flatMap((l) => l.lessons)).toEqual(LESSONS);
  });
});

describe("groupByLevel", () => {
  it("keeps every level when there are no lessons", () => {
    const levels = groupByLevel([]);
    expect(levels.map((l) => l.name)).toEqual(LEVELS.map((l) => l.name));
    expect(levels.every((l) => l.lessons.length === 0)).toBe(true);
  });

  it("puts one lesson under its level", () => {
    expect(groupByLevel(one).map((l) => l.lessons.length)).toEqual([0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
  });

  it("sorts lessons by their order as a number and leaves the list it got alone", () => {
    const before = ids(many);
    const levels = groupByLevel(many);
    expect(levels.slice(0, 4).map((l) => ids(l.lessons))).toEqual([["1-1", "1-2"], ["2-9", "2-10"], ["3-1"], []]);
    expect(ids(many)).toEqual(before);
  });
});

describe("nextLesson", () => {
  it("is nothing when there are no lessons or all are passed", () => {
    expect(nextLesson([], passed())).toBeUndefined();
    expect(nextLesson(one, passed("2-3"))).toBeUndefined();
    expect(nextLesson(many, passed(...manyInOrder))).toBeUndefined();
  });

  it("is the first lesson of the course that is not passed", () => {
    expect(nextLesson(one, passed())?.id).toBe("2-3");
    expect(nextLesson(many, passed())?.id).toBe("1-1");
    expect(nextLesson(many, passed("1-1", "1-2"))?.id).toBe("2-9");
    // a lesson that was skipped comes back
    expect(nextLesson(many, passed("1-1", "2-9"))?.id).toBe("1-2");
  });

  it("ignores a passed lesson that no longer exists", () => {
    expect(nextLesson(many, passed("0-1", "1-1"))?.id).toBe("1-2");
  });
});

describe("countPassed", () => {
  it("counts the passed lessons of a list, and not ones that no longer exist", () => {
    expect(countPassed([], passed("1-1"))).toBe(0);
    expect(countPassed(one, passed("2-3", "2-99"))).toBe(1);
    expect(countPassed(many, passed(...manyInOrder))).toBe(5);
  });

  it("counts per level", () => {
    const levels = groupByLevel(many);
    expect(levels.map((l) => countPassed(l.lessons, passed("1-1", "2-9", "2-10", "9-9")))).toEqual([1, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]);
  });
});
