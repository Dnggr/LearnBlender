import { renderToStaticMarkup } from "react-dom/server";
import { expect, test } from "vitest";
import { RESOURCE_GROUPS, RESOURCES } from "@/lib/resources";
import ResourcesPage from "./page";

const html = renderToStaticMarkup(<ResourcesPage />);
const links = html.match(/<a [^>]*>.*?<\/a>/g) ?? [];

test("shows every group, and every resource with its name on its link", () => {
  for (const group of RESOURCE_GROUPS) expect(html).toContain(`>${group.name}</h2>`);
  for (const r of RESOURCES) {
    const link = links.find((a) => a.includes(`href="${r.url}"`));
    expect(link, r.url).toContain(`>${r.name}<`);
  }
});

test("every link to another site opens in a new tab and says so", () => {
  const outside = links.filter((a) => a.includes('href="https://'));
  expect(outside.length).toBeGreaterThanOrEqual(RESOURCES.length);
  for (const a of outside) {
    expect(a).toContain('target="_blank"');
    expect(a).toContain('rel="noopener noreferrer"');
    expect(a).toContain("(another site, opens in a new tab)");
  }
});

test("the navigation has the page and marks it as the current one", () => {
  const nav = links.filter((a) => a.includes('href="/resources"'));
  expect(nav).toHaveLength(2);
  for (const a of nav) expect(a).toContain('aria-current="page"');
});
