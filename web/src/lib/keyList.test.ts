import { expect, test } from "vitest";
import { LESSONS } from "./allLessons";
import { findKeys, KEY_GROUPS } from "./keyList";
import { lessonNumber } from "./lessons";

const rows = KEY_GROUPS.flatMap((group) => group.rows.map((row) => ({ ...row, group: group.name })));

test("the lesson beside each key teaches that key in its steps, parts or cards", () => {
  for (const { keys, lesson } of rows) {
    const found = LESSONS.find((l) => lessonNumber(l) === lesson);
    expect(found, lesson).toBeDefined();
    const { steps, hotspots, cards } = found!;
    const pressed = [...steps, ...hotspots].flatMap((s) => (s.key ? [s.key, ...s.key.split(", ")] : []));
    const made = hotspots.flatMap((h) => h.make ?? []).map((a) => (a.keys ?? []).join(", "));
    const said = [...steps.map((s) => s.text), ...cards.map((c) => c.a)].join("\n");
    const whole = new RegExp(`(?<![\\w+] ?)${keys.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?!\\w| \\+)`);
    expect(pressed.includes(keys) || made.some((m) => m.includes(keys)) || whole.test(said), `${keys} in ${lesson}`).toBe(true);
  }
});

test("a key stands once in its group, and says what it does", () => {
  const names = rows.map((r) => `${r.group}: ${r.keys}`);
  expect(new Set(names).size).toBe(names.length);
  for (const { does, keys } of rows) expect(does.trim(), keys).not.toBe("");
});

const found = (typed: string) => findKeys(typed).flatMap((group) => group.rows.map((r) => r.keys));

test("typed keys find the rows with those keys, however they are typed", () => {
  for (const typed of ["Ctrl + B", "ctrl+b", "ctrl b", "CTRL-B", "Control B"]) expect(found(typed), typed).toEqual(["Ctrl + B"]);
  expect(found("g")).toEqual(["G", "G, Z", "G, G", "Alt + G", "Alt + G"]);
  expect(found("numpad .")).toEqual(["Numpad ."]);
  expect(found("shift+q")).toEqual([]);
});

test("the names that Blender uses find their key, and nothing typed finds all", () => {
  const names = { undo: "Ctrl + Z", redo: "Shift + Ctrl + Z", grab: "G", rotate: "R", duplicate: "Shift + D", orbit: "Middle Mouse", parent: "Ctrl + P", "x-ray": "Alt + Z", xray: "Alt + Z", "loop cut": "Ctrl + R", rename: "F2" };
  for (const [typed, keys] of Object.entries(names)) expect(found(typed), typed).toContain(keys);
  expect(found(" ")).toHaveLength(rows.length);
});
