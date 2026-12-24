import { describe, expect, it } from "vitest";
import { rove } from "./rove";

describe("rove", () => {
  it("moves along a row of tabs and round its ends", () => {
    expect(rove("ArrowRight", 0, 3, "row")).toBe(1);
    expect(rove("ArrowRight", 2, 3, "row")).toBe(0);
    expect(rove("ArrowLeft", 0, 3, "row")).toBe(2);
  });

  it("moves along a list and stops at its ends", () => {
    expect(rove("ArrowDown", 0, 3, "list")).toBe(1);
    expect(rove("ArrowDown", 2, 3, "list")).toBe(2);
    expect(rove("ArrowUp", 0, 3, "list")).toBe(0);
  });

  it("goes to both ends", () => {
    expect(rove("Home", 2, 3, "row")).toBe(0);
    expect(rove("End", 0, 3, "list")).toBe(2);
  });

  it("leaves other keys alone", () => {
    expect(rove("ArrowDown", 0, 3, "row")).toBeNull();
    expect(rove("ArrowRight", 0, 3, "list")).toBeNull();
    expect(rove("Enter", 0, 3, "list")).toBeNull();
  });
});
