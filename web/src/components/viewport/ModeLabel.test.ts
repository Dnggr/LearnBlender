import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import ModeLabel from "./ModeLabel";

const label = (props: Parameters<typeof ModeLabel>[0]) => renderToStaticMarkup(createElement(ModeLabel, props));

describe("ModeLabel", () => {
  it("names the mode in full", () => {
    expect(label({ mode: "edit" })).toBe("Edit Mode");
    expect(label({ mode: "edit", before: "edit" })).toBe("Edit Mode");
  });

  it("is short while two modes are compared, and in full for screen readers", () => {
    expect(label({ mode: "edit", before: "object" })).toBe(
      '<span aria-hidden="true">Object, then Edit</span><span class="sr-only">Object Mode, then Edit Mode</span>',
    );
  });
});
