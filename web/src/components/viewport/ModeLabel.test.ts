import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import ModeLabel from "./ModeLabel";

it("ModeLabel names the mode as Blender does", () => {
  expect(renderToStaticMarkup(createElement(ModeLabel, { mode: "object" }))).toBe("Object Mode");
  expect(renderToStaticMarkup(createElement(ModeLabel, { mode: "edit" }))).toBe("Edit Mode");
  expect(renderToStaticMarkup(createElement(ModeLabel, { mode: "paint" }))).toBe("Texture Paint");
  expect(renderToStaticMarkup(createElement(ModeLabel, { mode: "sculpt" }))).toBe("Sculpt Mode");
  expect(renderToStaticMarkup(createElement(ModeLabel, { mode: "draw" }))).toBe("Draw Mode");
  expect(renderToStaticMarkup(createElement(ModeLabel, { mode: "unity" }))).toBe("Unity");
  expect(renderToStaticMarkup(createElement(ModeLabel, { mode: "pose" }))).toBe("Pose Mode");
  expect(renderToStaticMarkup(createElement(ModeLabel, { mode: "weight" }))).toBe("Weight Paint");
});
