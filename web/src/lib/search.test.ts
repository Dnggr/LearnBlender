import { expect, test } from "vitest";
import { matches } from "./search";

test("finds words in any order, in capitals or not", () => {
  expect(matches("loop CUT", "Loop cut: a new line around the model")).toBe(true);
  expect(matches("cut loop", "Loop cut")).toBe(true);
  expect(matches("loop bevel", "Loop cut")).toBe(false);
});

test("nothing typed finds everything", () => {
  expect(matches("", "Loop cut")).toBe(true);
  expect(matches("  ", "Loop cut")).toBe(true);
});
