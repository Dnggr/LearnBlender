import assert from "node:assert/strict";
import fs from "node:fs";
import { test } from "node:test";
import { pickSolutions } from "./run-solutions.mjs";

const FILES = ["common.py", "2-10-topology.py", "2-01-edit-mode.py", "__pycache__", "2-03-extrude.py"];

test("every solution script runs when none is named, and helpers don't", () => {
  assert.deepEqual(pickSolutions(FILES, []), ["2-01-edit-mode.py", "2-03-extrude.py", "2-10-topology.py"]);
});

test("a lesson is named by its number or its whole id", () => {
  assert.deepEqual(pickSolutions(FILES, ["2-10", "2-03-extrude"]), ["2-03-extrude.py", "2-10-topology.py"]);
});

test("a name that fits no lesson stops the run", () => {
  assert.throws(() => pickSolutions(FILES, ["2-1"]), /No solution script for 2-1\..*2-10-topology/);
});

test("every lesson has a solution script", () => {
  const lessons = fs.readdirSync("lessons").filter((file) => file.endsWith(".json")).map((file) => file.replace(".json", ".py"));
  assert.deepEqual(pickSolutions(fs.readdirSync("solutions"), []), lessons.sort());
});
