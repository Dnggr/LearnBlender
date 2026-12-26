import { expect, test } from "vitest";
import { LESSONS } from "./allLessons";
import { KEY_GROUPS } from "./keyList";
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
