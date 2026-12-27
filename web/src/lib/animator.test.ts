import { describe, expect, it } from "vitest";
import { animatorBounds, animatorInWords, boxOf, FIXED, HEAD, lineOf, LIST_WIDTH } from "./animator";
import { LESSONS } from "./allLessons";
import type { AnimatorPicture } from "./lessons";
import type { Box } from "./nodes";

const picture: AnimatorPicture = {
  states: [{ name: "Idle" }, { name: "Walk" }, { name: "Attack" }],
  parameters: [{ name: "Walking", kind: "Bool" }, { name: "Attack", kind: "Trigger" }],
  arrows: [{ from: "Idle", to: "Walk", when: "Walking", is: false }, { from: "Walk", to: "Idle", exit: true }, { from: "Any State", to: "Attack", when: "Attack" }],
};
const holds = (box: Box, [x, y]: [number, number], room = 0) => x > box.x - room && x < box.x + box.width + room && y > box.y - room && y < box.y + box.height + room;

describe("the picture of the Animator window", () => {
  it("has two arrows between two states, each pointing its own way", () => {
    const [there, back] = [lineOf(picture, { from: "Idle", to: "Walk" }), lineOf(picture, { from: "Walk", to: "Idle" })];
    expect(Math.hypot(there.middle[0] - back.middle[0], there.middle[1] - back.middle[1])).toBeCloseTo(10);
    expect(Math.abs(there.turn - back.turn)).toBeCloseTo(180);
    expect(there.to[0]).toBeGreaterThan(there.from[0]); // Walk is at the right of Idle
  });

  it("says in words what leads where, and why", () => {
    expect(animatorInWords(picture)).toBe(
      "The Animator window. The default state is Idle. More states: Walk, Attack. An arrow from Idle to Walk, when Walking is false. An arrow from Walk to Idle, at the end of the clip. An arrow from Any State to Attack, when Attack is set. Parameters: Walking, a Bool; Attack, a Trigger.",
    );
    expect(animatorInWords({ states: [] })).toBe("The Animator window. No states yet.");
    expect(animatorInWords({ states: [{ name: "Idle", point: true }], point: ["plus"] })).toBe("The Animator window. The default state is Idle. The plus is used in this step. Idle is used in this step.");
  });

  it("has the same size in every step of a lesson, with every box in it and none over another", () => {
    const drawn = LESSONS.filter((lesson) => lesson.steps.some((step) => step.animator));
    expect(drawn.length).toBeGreaterThan(0);
    for (const lesson of LESSONS) {
      const bounds = animatorBounds(lesson);
      expect(bounds !== null).toBe(drawn.includes(lesson));
      for (const { id, animator } of lesson.steps) {
        if (!animator) continue;
        const boxes = [...FIXED, ...animator.states.map(({ name }) => name)].map((name) => boxOf(animator, name));
        boxes.forEach((box, i) => {
          expect(box.x, id).toBeGreaterThan(LIST_WIDTH);
          expect(box.y).toBeGreaterThan(HEAD);
          expect(box.x + box.width).toBeLessThan(bounds!.width);
          expect(box.y + box.height).toBeLessThan(bounds!.height);
          for (const other of boxes.slice(i + 1)) expect(Math.abs(box.x - other.x) >= box.width || Math.abs(box.y - other.y) > box.height, id).toBe(true);
        });
        // The triangle of an arrow says where it goes, so nothing may hide it.
        const middles = (animator.arrows ?? []).map((arrow) => lineOf(animator, arrow).middle);
        middles.forEach((middle, i) => {
          for (const box of boxes) expect(holds(box, middle, 6), id).toBe(false);
          for (const other of middles.slice(i + 1)) expect(Math.hypot(middle[0] - other[0], middle[1] - other[1]), id).toBeGreaterThan(9);
        });
      }
    }
  });
});
