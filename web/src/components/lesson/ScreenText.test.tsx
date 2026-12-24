import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { screensOf, type Screen } from "@/lib/flow";
import { hotspotsForModel } from "@/lib/hotspots";
import { LESSONS, type Hotspot, type Lesson } from "@/lib/lessons";
import PartCard from "../PartCard";
import type { Player } from "../viewport/usePlayer";
import ScreenText from "./ScreenText";

const idle: Player = { status: "idle", index: 0, partWay: false, play() {}, pause() {}, seek() {}, replay() {}, subscribe: () => () => {} };

/** The words on a page, without the tags. */
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&amp;/g, "&")
    .replace(/\s+/g, " ");
const squash = (text: string) => text.replace(/\s+/g, " ");

const htmlOf = (lesson: Lesson, screen: Screen, hintsShown = lesson.hints.length) =>
  renderToStaticMarkup(<ScreenText lesson={lesson} screen={screen} hintsShown={hintsShown} onShowHint={() => {}} />);
const partHtml = (hotspot: Hotspot) =>
  renderToStaticMarkup(<PartCard hotspot={hotspot} number={1} stepNumber={1} player={idle} size="panel" onGoToStep={() => {}} onClose={() => {}} />);

/** What this test looks for on a screen, and what is not text for the learner on this site. A new key must join one of them. */
const SHOWN = {
  lesson: ["title", "why", "goal", "steps", "hotspots", "mistakes", "exercise", "starter", "manual", "checks", "hints", "cards"],
  goal: ["caption"],
  step: ["text", "key", "menu"],
  hotspot: ["label", "how", "key", "menu", "make"],
  action: ["text"],
  mistake: ["problem", "fix"],
  check: ["label"],
  card: ["q", "a"],
};
const NOT_TEXT = {
  lesson: ["id", "level", "order", "exerciseModel"],
  goal: ["model"],
  step: ["id", "model", "mode", "selectMode", "select", "view"],
  hotspot: ["id", "at", "also", "models", "faces", "step"],
  // the text of an action names its keys too; Task 2 shows them as key caps
  action: ["keys", "model", "mode", "selectMode", "select", "together", "view", "seconds", "main"],
  mistake: [],
  // `rule` and the rest are for the extension, which also shows the hint
  check: null,
  card: [],
};
const expectKnown = (kind: keyof typeof SHOWN, value: object) => {
  const others = NOT_TEXT[kind];
  if (others) expect([...SHOWN[kind], ...others], `a new key in a ${kind} needs a place in the flow`).toEqual(expect.arrayContaining(Object.keys(value)));
};

describe.each(LESSONS.map((lesson) => [lesson.id, lesson] as const))("the screens of %s", (_, lesson) => {
  const screens = screensOf(lesson);
  const find = (kind: Screen["kind"]) => screens.find((screen) => screen.kind === kind)!;
  const shows = (html: string, texts: (string | undefined)[]) => {
    const page = words(html);
    for (const text of texts) if (text) expect(page).toContain(squash(text));
  };

  it("has no part of the lesson that this test does not know", () => {
    expectKnown("lesson", lesson);
    expectKnown("goal", lesson.goal);
    lesson.steps.forEach((step) => expectKnown("step", step));
    lesson.mistakes.forEach((mistake) => expectKnown("mistake", mistake));
    lesson.cards.forEach((card) => expectKnown("card", card));
    lesson.hotspots.forEach((hotspot) => {
      expectKnown("hotspot", hotspot);
      hotspot.make?.forEach((action) => expectKnown("action", action));
    });
  });

  it("says at the start what is made and why", () => {
    shows(htmlOf(lesson, find("start")), [lesson.title, lesson.why, lesson.goal.caption]);
  });

  it("shows each step with its keys and its menu", () => {
    for (const [i, step] of lesson.steps.entries()) {
      const html = htmlOf(lesson, screens[i + 1]);
      shows(html, [step.text, step.menu]);
      for (const key of step.key?.split(" + ") ?? []) expect(html).toContain(`>${key}</kbd>`);
    }
  });

  it("shows each mistake with its fix", () => {
    shows(htmlOf(lesson, find("mistakes")), lesson.mistakes.flatMap(({ problem, fix }) => [problem, fix]));
  });

  it("shows the exercise with the way to its starter, the manual, the checks and the hints", () => {
    const html = htmlOf(lesson, find("exercise"));
    shows(html, [lesson.exercise, ...lesson.checks.map(({ label }) => label), ...lesson.hints, "Load starter file"]);
    expect(html).toContain('href="/extension"');
    expect(html).toContain(`href="${lesson.manual}"`);
  });

  it("opens the hints one at a time", () => {
    const page = words(htmlOf(lesson, find("exercise"), 1));
    expect(page).toContain(squash(lesson.hints[0]));
    expect(page).not.toContain(squash(lesson.hints[1]));
  });

  it("has each card, with its answer hidden", () => {
    const html = htmlOf(lesson, find("review"));
    shows(html, lesson.cards.flatMap(({ q, a }) => [q, a]));
    expect(html.match(/ hidden=""/g)).toHaveLength(lesson.cards.length);
  });

  it("has a number on some step for each part, and tells how each is made", () => {
    for (const hotspot of lesson.hotspots) {
      expect(lesson.steps.some(({ model }) => hotspotsForModel(lesson, model).includes(hotspot)), hotspot.id).toBe(true);
      shows(partHtml(hotspot), [hotspot.label, hotspot.how, hotspot.menu, ...(hotspot.make ?? []).map(({ text }) => text)]);
    }
  });
});

describe("a lesson without a part of the content", () => {
  const lesson = LESSONS[0];

  it("leaves out the parts of the exercise that are not there", () => {
    const html = htmlOf({ ...lesson, starter: undefined, checks: [], hints: [], exerciseModel: undefined }, { kind: "exercise" });
    expect(words(html)).toContain(squash(lesson.exercise));
    for (const title of ["Get the starter", "What will be checked", "Hints"]) expect(html).not.toContain(title);
  });

  it("shows a step without keys", () => {
    const bare = { ...lesson, steps: [{ ...lesson.steps[0], key: undefined, menu: undefined }] };
    const html = htmlOf(bare, { kind: "step", stepId: bare.steps[0].id, number: 1 });
    expect(words(html)).toContain(squash(bare.steps[0].text));
    expect(html).not.toContain("<kbd");
  });
});
