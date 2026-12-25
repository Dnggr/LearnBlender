import { expect, test } from "vitest";
import { RESOURCE_GROUPS, RESOURCES } from "./resources";

test("every link is https and listed once", () => {
  for (const { url } of RESOURCES) expect(new URL(url).protocol, url).toBe("https:");
  // the same page with and without a slash at the end is one page
  const urls = RESOURCES.map((r) => new URL(r.url).href.replace(/\/$/, ""));
  expect(urls.filter((url, i) => urls.indexOf(url) !== i)).toEqual([]);
});

test("no link carries a query, where tracking and affiliate codes go", () => {
  for (const { url } of RESOURCES) expect(new URL(url).search, url).toBe("");
});

test("every resource has a name, what it is for and its terms", () => {
  for (const r of RESOURCES) {
    for (const text of [r.name, r.about, r.terms]) expect(text.trim(), r.url).not.toBe("");
  }
});

test("every group has a name and at least one resource", () => {
  for (const group of RESOURCE_GROUPS) {
    expect(group.name.trim()).not.toBe("");
    expect(RESOURCES.filter((r) => r.group === group.id).length, group.name).toBeGreaterThan(0);
  }
});
