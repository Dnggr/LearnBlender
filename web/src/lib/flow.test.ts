import { describe, expect, it } from "vitest";
import { isHeldKey, isSecondTap, labelOf, placeInHistory, placeOf, screenAt, screensOf } from "./flow";
import { LESSONS } from "./allLessons";
import type { Lesson } from "./lessons";
import { loadStep, STEP_STORE } from "./lessonStep";
import { fakeStorage } from "./testStorage";

const extrude = LESSONS.find((l) => l.id === "2-03-extrude")!;
const kinds = (lesson: Lesson) => screensOf(lesson).map(({ kind }) => kind);

describe.each(LESSONS.map((lesson) => [lesson.id, lesson] as const))("the flow of %s", (_, lesson) => {
  const screens = screensOf(lesson);

  it("goes from start, through every step once and in order, to mistakes, exercise and review", () => {
    expect(screens).toEqual([
      { kind: "start" },
      ...lesson.steps.map(({ id }, i) => ({ kind: "step", stepId: id, number: i + 1 })),
      { kind: "mistakes" },
      { kind: "exercise" },
      { kind: "review" },
    ]);
  });

  it("finds every screen again from its saved place", () => {
    expect(screens.map((screen) => screenAt(screens, placeOf(screen)))).toEqual(screens.map((_, i) => i));
  });

  it("opens on the step that the screen before this one saved", () => {
    lesson.steps.forEach(({ id }, i) => {
      const storage = fakeStorage({ [STEP_STORE]: JSON.stringify({ [lesson.id]: id }) });
      expect(screenAt(screens, loadStep(lesson.id, screens.map(placeOf), storage))).toBe(i + 1);
    });
  });
});

describe("screensOf", () => {
  it("leaves out the screens a lesson has nothing for", () => {
    expect(kinds({ ...extrude, mistakes: [], cards: [] })).toEqual(["start", ...extrude.steps.map(() => "step"), "exercise"]);
    expect(kinds({ ...extrude, exercise: "", exerciseModel: undefined, checks: [], hints: [] })).not.toContain("exercise");
  });

  it("keeps the exercise when it has no model", () => {
    expect(kinds({ ...extrude, exerciseModel: undefined })).toContain("exercise");
  });
});

describe("screenAt", () => {
  it("starts at the beginning without a saved place, or with one the lesson does not have", () => {
    const screens = screensOf(extrude);
    expect(screenAt(screens, null)).toBe(0);
    expect(screenAt(screens, "s99")).toBe(0);
    expect(screenAt(screensOf({ ...extrude, mistakes: [] }), "mistakes")).toBe(0);
  });
});

describe("labelOf", () => {
  it("names each screen", () => {
    const screens = screensOf(extrude);
    expect(labelOf(screens[5], screens)).toBe("Step 5 of 11");
    expect([0, 12, 13, 14].map((i) => labelOf(screens[i], screens))).toEqual(["Start", "Common mistakes", "Your turn", "Review"]);
  });
});

describe("placeInHistory", () => {
  const entry = { blearn: { lesson: "2-03-extrude", place: "s4" } };

  it("is the place in the entry, also when the address still has the step where the learner came in", () => {
    expect(placeInHistory("2-03-extrude", entry, "")).toBe("s4");
    expect(placeInHistory("2-03-extrude", entry, "#s2")).toBe("s4");
  });

  it("is the step after # in an address that was opened, and else nothing", () => {
    expect(placeInHistory("2-03-extrude", null, "#s2")).toBe("s2");
    expect(placeInHistory("2-03-extrude", {}, "")).toBeNull();
    // the browser went to another lesson
    expect(placeInHistory("2-04-inset", entry, "")).toBeNull();
  });
});

describe("isSecondTap", () => {
  it("is the tap that comes right after the screen did: the second of a double tap on Next", () => {
    expect(isSecondTap(1000, 1120)).toBe(true);
    expect(isSecondTap(1000, 1300)).toBe(true);
    // the tap was made before the screen was there
    expect(isSecondTap(1000, 990)).toBe(true);
  });

  it("is not a tap the learner had time to aim", () => {
    expect(isSecondTap(1000, 1500)).toBe(false);
    expect(isSecondTap(1000, 9000)).toBe(false);
    // no screen was gone to yet
    expect(isSecondTap(-Infinity, 5)).toBe(false);
  });
});

describe("isHeldKey", () => {
  it("is Enter while it is held down: the keyboard sends it again and again, and each would press Next", () => {
    expect(isHeldKey({ key: "Enter", repeat: true })).toBe(true);
  });

  it("is not the first press, and not a key that is held to move through a text", () => {
    expect(isHeldKey({ key: "Enter", repeat: false })).toBe(false);
    expect(isHeldKey({ key: "Tab", repeat: true })).toBe(false);
    expect(isHeldKey({ key: "ArrowDown", repeat: true })).toBe(false);
  });
});
