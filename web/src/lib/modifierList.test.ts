import { expect, test } from "vitest";
import { LESSONS } from "./allLessons";
import { lessonNumber } from "./lessons";
import { findModifiers, MODIFIER_GROUPS } from "./modifierList";

const rows = MODIFIER_GROUPS.flatMap((group) => group.rows);

test("the lesson beside a modifier names it in its steps", () => {
  for (const { name, lesson } of rows.filter((row) => row.lesson)) {
    const found = LESSONS.find((one) => lessonNumber(one) === lesson);
    expect(found, lesson).toBeDefined();
    expect(JSON.stringify(found), `${name} in ${lesson}`).toContain(name);
  }
});

test("each modifier stands once, says what it does, and leads to a lesson or to the manual", () => {
  expect(new Set(rows.map((row) => row.name)).size).toBe(rows.length);
  for (const row of rows) {
    expect(row.does.trim(), row.name).not.toBe("");
    expect(Boolean(row.lesson) !== Boolean(row.manual), row.name).toBe(true);
  }
});

const found = (typed: string) => findModifiers(typed).flatMap((group) => group.rows.map((row) => row.name));

test("what a learner wants to do finds the modifier, and nothing typed finds all", () => {
  const wishes = { bend: "Simple Deform", twist: "Simple Deform", cage: "Lattice", rock: "Displace", hole: "Boolean", subsurf: "Subdivision Surface", tree: "Skin", water: "Fluid", flag: "Cloth", "auto smooth": "Smooth by Angle" };
  for (const [typed, name] of Object.entries(wishes)) expect(found(typed), typed).toContain(name);
  expect(found(" ")).toHaveLength(rows.length);
  expect(found("xyz")).toEqual([]);
});
