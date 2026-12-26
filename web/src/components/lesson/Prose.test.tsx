import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import Prose from "./Prose";

test("a color code can be copied, and other numbers stay text", () => {
  const html = renderToStaticMarkup(<Prose text={"Set it to 0.25 and type 7A7D82.\n- Skin: C98A63\n- Frames: 120"} />);
  expect(html.match(/<button/g)).toHaveLength(2);
  expect(html).toContain('aria-label="Copy the color code 7A7D82"');
  expect(html).toContain("background:#C98A63");
  expect(html).toContain("<li>Frames: 120</li>");
});
