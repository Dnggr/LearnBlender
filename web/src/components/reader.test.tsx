import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { LESSONS } from "@/lib/allLessons";
import type { PanelPicture } from "@/lib/lessons";
import { boundsOf } from "@/lib/nodes";
import NodeStrip from "./lesson/NodeStrip";
import PropertiesPanel from "./lesson/PropertiesPanel";
import { Shortcut } from "./LessonParts";
import { resultInWords } from "./ResultApp";

/** What is left for a screen reader: the words that are not in a drawing. */
const heard = (html: string) => {
  let depth = 0;
  let hiddenAt = Infinity;
  let words = "";
  for (const [part, close, , rest] of html.matchAll(/<(\/?)(\w+)([^>]*)>|[^<]+/g)) {
    if (!part.startsWith("<")) {
      if (depth < hiddenAt) words += part;
    } else if (close) {
      depth--;
      if (depth < hiddenAt) hiddenAt = Infinity;
      if (depth < hiddenAt) words += " ";
    } else if (!rest.endsWith("/")) {
      depth++;
      if (rest.includes('aria-hidden="true"') && hiddenAt === Infinity) hiddenAt = depth;
    }
  }
  return words.replace(/\s+/g, " ").trim();
};

it("reads the keys of a step as one line", () => {
  expect(heard(renderToStaticMarkup(<Shortcut keys="Tab, Ctrl + P" menu="Object > Parent" />))).toBe("Tab, then Ctrl + P or Object &gt; Parent");
});

it("reads a panel row by row, without the loose words of the drawing", () => {
  const panel: PanelPicture = { tab: "Object", rows: [{ label: "Depth", buttons: ["Front", "Back"], on: ["Front"], point: "Back" }] };
  expect(heard(renderToStaticMarkup(<PropertiesPanel panel={panel} />))).toBe("Properties, tab Object Depth: Front is on, Back, Back is used in this step");
});

it("reads a picture of nodes by its name alone", () => {
  const lesson = LESSONS.find(({ steps }) => steps.some(({ nodes }) => nodes))!;
  const picture = lesson.steps.find(({ nodes }) => nodes)!.nodes!;
  const html = renderToStaticMarkup(<NodeStrip picture={picture} bounds={boundsOf(lesson)!} hidden={false} />);
  expect(html).toContain('aria-label="The nodes in the');
  expect(heard(html)).toBe("");
});

it("says what came out of a check", () => {
  expect(resultInWords({ kind: "invalid" })).toBe("Result not saved.");
});
