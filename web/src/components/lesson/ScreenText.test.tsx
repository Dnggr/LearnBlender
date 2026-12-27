import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { screensOf, type Screen } from "@/lib/flow";
import { hotspotsForModel } from "@/lib/hotspots";
import { LESSONS } from "@/lib/allLessons";
import type { Hotspot, Lesson } from "@/lib/lessons";
import { buildTimeline } from "@/lib/timeline";
import type { Player, PlayerStatus } from "../viewport/usePlayer";
import PartScreen from "./PartScreen";
import ScreenText from "./ScreenText";
import { pictureIn, Question } from "./SelfCheck";

/** The words on a page, without the tags. */
const words = (html: string) =>
  html
    .replace(/\u2011/g, "-")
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
/** The text area of an open part while one of its actions shows, or after it was watched. */
const partHtml = (lesson: Lesson, hotspot: Hotspot, status: PlayerStatus = "playing", index = 0, stepNumber = 0) => {
  const player: Player = { status, index, play() {}, pause() {}, seek() {}, replay() {}, subscribe: () => () => {} };
  return renderToStaticMarkup(
    <PartScreen hotspot={hotspot} number={1} timeline={buildTimeline(lesson, hotspot)} player={player} calm={false} stepNumber={stepNumber} onGoToStep={() => {}} onClose={() => {}} />,
  );
};

/** What this test looks for on a screen, and what is not text for the learner on this site. A new key must join one of them. */
const SHOWN = {
  lesson: ["title", "why", "goal", "steps", "hotspots", "mistakes", "exercise", "exerciseDownloads", "starter", "manual", "checks", "selfCheck", "tickList", "hints", "cards"],
  goal: ["caption"],
  step: ["text", "key", "menu", "download", "outliner", "panel"],
  hotspot: ["label", "how", "key", "menu", "make"],
  action: ["text", "keys"],
  mistake: ["problem", "fix"],
  check: ["label"],
  card: ["q", "a"],
  selfQuestion: ["ask", "fix"],
  tick: ["see", "fix"],
};
// A `render` shows where the model does, and its label is the text of the picture there.
const NOT_TEXT = {
  lesson: ["id", "level", "order", "exerciseModel", "exerciseClip", "exerciseRender", "exerciseContinues", "exerciseFromNothing"],
  goal: ["model", "render", "clip", "graph", "uv", "dashesUntil"],
  step: ["render", "clip", "graph", "id", "model", "mode", "selectMode", "select", "active", "view", "turn", "pan", "closeup", "inwards", "nodes", "timeline", "animator", "uv", "seconds"],
  hotspot: ["id", "at", "also", "models", "faces", "from", "step"],
  action: ["model", "mode", "selectMode", "select", "active", "together", "view", "closeup", "inwards", "uv", "seconds", "main"],
  mistake: [],
  // `rule` and the rest are for the extension, which also shows the hint
  check: null,
  card: [],
  selfQuestion: [],
  tick: [],
};
const expectKnown = (kind: keyof typeof SHOWN, value: object) => {
  const others = NOT_TEXT[kind];
  if (others) expect([...SHOWN[kind], ...others], `a new key in a ${kind} needs a place in the flow`).toEqual(expect.arrayContaining(Object.keys(value)));
};

describe.each(LESSONS.map((lesson) => [lesson.id, lesson] as const))("the screens of %s", (_, lesson) => {
  const screens = screensOf(lesson);
  const find = (kind: Screen["kind"]) => screens.find((screen) => screen.kind === kind)!;
  const showsKeys = (html: string, keys: string[] = []) => {
    for (const key of keys) expect(html).toContain(`>${key}</kbd>`);
  };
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
    lesson.selfCheck?.forEach((question) => expectKnown("selfQuestion", question));
    lesson.tickList?.forEach((entry) => expectKnown("tick", entry));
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
      shows(html, [...lines(step.text), step.menu]);
      showsKeys(html, step.key?.split(/ \+ |, /));
      shows(html, step.outliner?.map(({ name }) => name) ?? []);
      shows(html, (step.panel?.rows ?? []).flatMap((row) => [row.header, row.label, row.name, row.number, row.menu, row.object, row.bone, row.button, row.is, row.typed, row.item, row.action, row.slot, ...(row.buttons ?? []), row.material, row.node, ...[...(row.slots ?? []), ...(row.layers ?? [])].map(({ name }) => name)]));
      shows(html, [step.panel?.tab, step.panel?.of]);
      expect(html.split("<figure").length - 1).toBe(Number(step.outliner !== undefined) + Number(step.panel !== undefined));
      // As many blue rings in the panel as the lesson asks for.
      const pointed = [step.panel, ...(step.panel?.rows ?? [])].flatMap((part) => part?.point ?? []).length;
      if (step.panel) expect(html.slice(html.lastIndexOf("<figure")).split("ring-accent-text").length - 1).toBe(pointed);
      if (step.download) expect(html).toContain(`href="/lessons/${lesson.id}/${step.download}" download="${step.download}"`);
      else expect(html).not.toContain("<a ");
    }
  });

  it("shows each mistake with its fix", () => {
    shows(htmlOf(lesson, find("mistakes")), lesson.mistakes.flatMap(({ problem, fix }) => [problem, fix]));
  });

  it("shows the exercise with the way to its starter, the manual, the checks and the hints", () => {
    const html = htmlOf(lesson, find("exercise"));
    shows(html, [...lines(lesson.exercise), ...lesson.checks.map(({ label }) => label), ...lesson.hints, "Check my work", "Send to site"]);
    // A lesson that starts from Blender's own new file has no starter to load.
    if (lesson.starter && !lesson.exerciseFromNothing) shows(html, ["Load starter file"]);
    else expect(words(html)).not.toContain("Load starter file");
    for (const file of lesson.exerciseDownloads ?? []) expect(html).toContain(`href="/lessons/${lesson.id}/${file}" download="${file}"`);
    expect(html.split("download=").length - 1).toBe(lesson.exerciseDownloads?.length ?? 0);
    expect(html).toContain('href="/extension"');
    expect(html).toContain(`href="${lesson.manual}"`);
  });

  it("sends the learner back for the starter only when the exercise needs a fresh one", () => {
    const page = words(htmlOf(lesson, find("exercise")));
    // An exercise that continues is about a model that came with the starter of the steps.
    expect(page.includes("don't load the starter again")).toBe(lesson.exerciseContinues === true);
    expect(page.includes("Get the starter")).toBe(lesson.starter !== undefined && !lesson.exerciseContinues && !lesson.exerciseFromNothing);
  });

  it("lists what to see in Unity, with the way out, only where the lesson ends there", () => {
    const html = htmlOf(lesson, find("exercise"));
    expect(words(html).includes("Look at it in Unity")).toBe(lesson.tickList !== undefined);
    shows(html, lesson.tickList?.flatMap(({ see, fix }) => [see, fix]) ?? []);
  });

  it("asks what no check can see, only where the lesson has questions for it", () => {
    const html = htmlOf(lesson, find("exercise"));
    expect(words(html).includes("Compare it yourself")).toBe(lesson.selfCheck !== undefined);
    shows(html, lesson.selfCheck?.map(({ ask }) => ask) ?? []);
    // The advice is for a No, so it isn't there before.
    for (const { fix } of lesson.selfCheck ?? []) expect(words(html)).not.toContain(squash(fix));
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

  it("has a number on some step for each part", () => {
    for (const hotspot of lesson.hotspots) {
      expect(lesson.steps.some(({ model }) => hotspotsForModel(lesson, model).includes(hotspot)), hotspot.id).toBe(true);
    }
  });

  it("shows each action of a part alone with its keys, and why it works at the end", () => {
    for (const hotspot of lesson.hotspots) {
      hotspot.make?.forEach((action, i) => {
        const html = partHtml(lesson, hotspot, "playing", i);
        shows(html, [hotspot.label, action.text]);
        showsKeys(html, action.keys);
        expect(html.match(/<kbd/g) ?? []).toHaveLength(action.keys?.length ?? 0);
        expect(words(html)).not.toContain(squash(hotspot.how));
      });
      const end = partHtml(lesson, hotspot, hotspot.make ? "done" : "idle", (hotspot.make?.length ?? 1) - 1);
      shows(end, [hotspot.label, hotspot.how, hotspot.menu]);
      showsKeys(end, hotspot.key?.split(/ \+ |, /));
    }
  });
});

/** The lines of an exercise as the page writes them: a dash only makes a line part of a list. */
const lines = (text: string) => text.split("\n").map((line) => line.replace(/^- /, ""));

describe("an open part", () => {
  const lesson = LESSONS.find(({ id }) => id === "2-03-extrude")!;
  const leg = lesson.hotspots.find(({ id }) => id === "leg")!;

  it("offers Watch again and its step only at the end", () => {
    const [during, after] = [partHtml(lesson, leg, "playing", 1, 6), partHtml(lesson, leg, "done", 4, 6)];
    for (const button of ["Watch again", "Go to step 6"]) {
      expect(during).not.toContain(button);
      expect(after).toContain(button);
    }
    expect(during).toContain('aria-label="Pause"');
    expect(partHtml(lesson, leg, "paused", 1)).toContain('aria-label="Play"');
  });

  it("does not offer the step the learner is on", () => {
    expect(partHtml(lesson, leg, "done", 4, 0)).not.toContain("Go to step");
  });
});

describe("a lesson without a part of the content", () => {
  const lesson = LESSONS[0];

  it("leaves out the parts of the exercise that are not there", () => {
    const html = htmlOf({ ...lesson, starter: undefined, checks: [], hints: [], exerciseModel: undefined }, { kind: "exercise" });
    for (const line of lines(lesson.exercise)) expect(words(html)).toContain(squash(line));
    for (const title of ["Get the starter", "Go on in the same file", "What will be checked", "Hints"]) expect(html).not.toContain(title);
  });

  it("shows a step without keys", () => {
    const bare = { ...lesson, steps: [{ ...lesson.steps[0], key: undefined, menu: undefined }] };
    const html = htmlOf(bare, { kind: "step", stepId: bare.steps[0].id, number: 1 });
    expect(words(html)).toContain(squash(bare.steps[0].text));
    expect(html).not.toContain("<kbd");
  });
});

describe("a question of the self-check", () => {
  const html = (answer?: "yes" | "no") => renderToStaticMarkup(<Question question={{ ask: "Is the nose long?", fix: "Pull it once more." }} answer={answer} onAnswer={() => {}} />);

  it("gives its advice only after a No", () => {
    expect(html()).not.toContain("Pull it once more.");
    expect(html("yes")).not.toContain("Pull it once more.");
    expect(html("no")).toContain("Pull it once more.");
  });

  it("takes a picture from a paste, and nothing else", () => {
    const [text, picture] = [new File(["a"], "a.txt", { type: "text/plain" }), new File(["b"], "b.png", { type: "image/png" })];
    expect(pictureIn([text, picture])).toBe(picture);
    expect(pictureIn([text])).toBeUndefined();
  });
});
