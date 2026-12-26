import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { hotspotsForModel } from "@/lib/hotspots";
import { getLesson } from "@/lib/allLessons";
import { buildTimeline } from "@/lib/timeline";
import Home from "./page";

const text = renderToStaticMarkup(<Home />).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

test("a new visitor is asked to start, not to continue", () => {
  expect(text).toContain("Start");
  expect(text).not.toContain("Continue");
});

test("the model on the page belongs to the lesson it names, and has parts that play", () => {
  const lesson = getLesson("2-11-fire-brazier")!;
  expect(text).toContain("In lesson 2-11 you build this brazier");
  const played = hotspotsForModel(lesson, lesson.goal.model).filter((part) => buildTimeline(lesson, part));
  expect(played.length).toBeGreaterThanOrEqual(3);
});
