import fs from "node:fs";
import path from "node:path";
import { expect, test } from "vitest";
import { LESSONS } from "@/lib/allLessons";
import { siteUrl } from "@/lib/siteUrl";
import sitemap from "./sitemap";

const paths = sitemap().map(({ url }) => new URL(url).pathname);

test("the sitemap has every page and every lesson once", () => {
  const pages = fs.readdirSync(__dirname, { withFileTypes: true }).filter((entry) => entry.isDirectory() && fs.existsSync(path.join(__dirname, entry.name, "page.tsx")));
  // the result page is empty without a result
  const wanted = ["/", ...pages.map(({ name }) => `/${name}`).filter((one) => one !== "/r"), ...LESSONS.map(({ id }) => `/learn/${id}`)];
  expect([...paths].sort()).toEqual(wanted.sort());
});

test("the address is that of the site and not of one build", () => {
  expect(siteUrl({ VERCEL_PROJECT_PRODUCTION_URL: "example.test", VERCEL_URL: "abc.example.test" })).toBe("https://example.test");
  expect(siteUrl({})).toBe("http://localhost:3000");
});
