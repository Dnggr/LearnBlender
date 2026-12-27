import { describe, expect, it } from "vitest";
import { LESSONS } from "./allLessons";
import { captionInWords, keyInWords, panelInWords, shortcutInWords, stepInWords } from "./spoken";

describe("keys for a screen reader", () => {
  it("has a word for a sign that a voice skips, and only there", () => {
    expect(["Numpad .", "Ctrl", "-0.4", "0.05", "+", "F2", "Middle Mouse"].map(keyInWords)).toEqual(["Numpad period", "Ctrl", "minus 0.4", "0.05", "plus", "F2", "Middle Mouse"]);
  });

  it("says which keys are held together and which come after each other", () => {
    expect(shortcutInWords("Ctrl + P")).toBe("Ctrl + P");
    expect(shortcutInWords("Tab, 3, Alt + A")).toBe("Tab, then 3, then Alt + A");
    expect(shortcutInWords("Ctrl + Numpad +")).toBe("Ctrl + Numpad plus");
    expect(shortcutInWords("Numpad ., Z")).toBe("Numpad period, then Z");
  });
});

it("says a whole step, with its keys and its menu", () => {
  expect(stepInWords({ text: "Do this:\n- One.\n- Two.", key: "Tab, 1", menu: "Mesh > Merge" })).toBe("Do this: One. Two. Tab, then 1, or Mesh > Merge.");
  expect(stepInWords({ text: "Look around." })).toBe("Look around.");
});

describe("a panel for a screen reader", () => {
  it("has a line for each row, and says what the step uses", () => {
    expect(
      panelInWords({
        rows: [
          { header: "Sampling", closed: true, point: "arrow" },
          { more: true },
          { label: "Axis", buttons: ["X", "Y"], on: ["X"], point: "Y" },
          { label: "Depth", tick: false, name: "Backface", point: true },
          { slots: [{ name: "Iron" }, { name: "" }], chosen: 0, point: "plus" },
          { layers: [{ name: "Ink" }, { name: "Sketch", hidden: true }], chosen: 0, point: ["down", "the eye of Sketch"] },
          { label: "Object", object: "" },
          { texture: "", point: "New" },
          { texture: "Texture", users: 2 },
          { action: "", point: "list" },
          { label: "Scale", xyz: ["1", "2", "1"] },
        ],
      }),
    ).toEqual([
      "Panel Sampling: folded, its arrow is used in this step",
      "Axis: X is on, Y, Y is used in this step",
      "Depth: Backface, off, used in this step",
      "Material slots: Iron, selected, empty slot, the plus is used in this step",
      "Layers, from the top: Ink, selected, Sketch, hidden, the arrow down is used in this step, the eye of Sketch is used in this step",
      "Object: empty",
      "Texture: none, with a button New, the button New is used in this step",
      "Texture: Texture, 2 users",
      "Action: none, with a button New, the button of the list is used in this step",
      "Scale: X 1, Y 2, Z 1",
    ]);
    expect(captionInWords({ tab: "Render", point: true, before: true, rows: [] })).toBe("Properties, tab Render, used in this step, before this step");
  });

  it("says the dash of a number and of an axis", () => {
    expect(panelInWords({ rows: [{ label: "Track Axis", buttons: ["Z", "-Z"], on: ["-Z"], point: "-Z" }, { label: "Position", xyz: ["0", "-2", "4"] }] })).toEqual([
      "Track Axis: Z, minus Z is on, minus Z is used in this step",
      "Position: X 0, Y minus 2, Z 4",
    ]);
    expect(stepInWords({ text: "Type -0.4 on the side -Z, as in low-poly.", key: "G, -0.4" })).toBe("Type minus 0.4 on the side minus Z, as in low-poly. G, then minus 0.4.");
  });

  it("has words for every row of every lesson", () => {
    for (const { id, steps } of LESSONS) {
      for (const { panel } of steps) {
        if (!panel) continue;
        const lines = panelInWords(panel);
        expect(lines.filter((line) => /undefined/.test(line) || !line.trim()), id).toEqual([]);
        expect(lines.join().split("used in this step").length - 1).toBe(panel.rows.flatMap((row) => row.point ?? []).length);
      }
    }
  });
});
