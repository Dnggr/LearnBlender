import { readFileSync } from "node:fs";
import lessons from "../src/generated/lessons.json";
import { expect, openLesson, test } from "./open";

const LESSON = "2-03-extrude";
const cards = lessons.find(({ id }) => id === LESSON)!.cards.length;

test("every page answers, and an unknown lesson is a 404", async ({ request }) => {
  for (const path of ["/", "/learn", "/review", "/extension", "/resources", "/r", ...lessons.map(({ id }) => `/learn/${id}`)]) {
    expect((await request.get(path)).status(), path).toBe(200);
  }
  expect((await request.get("/learn/nope")).status()).toBe(404);
});

test("the extension page links to a zip that is there", async ({ page, request }) => {
  await page.goto("/extension");
  const href = await page.getByRole("link", { name: "Download for Blender" }).getAttribute("href");
  expect((await request.get(href!)).status()).toBe(200);
});

test.describe("without JavaScript", () => {
  test.use({ javaScriptEnabled: false });
  test("a lesson lists its steps", async ({ page }) => {
    await page.goto(`/learn/${LESSON}`);
    await expect(page.locator("ol li").first()).toBeVisible();
  });
});

test("a lesson ticked off by hand can be reviewed and moved to another device", async ({ page, browser, baseURL }, info) => {
  await openLesson(page, LESSON, "exercise");
  await page.getByRole("button", { name: /tick it off/ }).click();
  await expect(page.getByText("Ticked off")).toBeVisible();

  await page.goto("/");
  await page.getByRole("link", { name: `${cards} cards to review` }).click();
  await expect(page.getByText(`${cards} cards to go`)).toBeVisible();
  await page.getByRole("button", { name: "Show answer" }).click();
  await page.keyboard.press("3");
  for (let left = cards - 1; left > 0; left--) {
    await expect(page.getByText(left === 1 ? "1 card to go" : `${left} cards to go`)).toBeVisible();
    await page.getByRole("button", { name: "Show answer" }).click();
    await page.getByRole("button", { name: /^Good/ }).click();
  }
  await expect(page.getByText(`You reviewed ${cards} cards`)).toBeVisible();

  await page.goto("/learn");
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Save to a file" }).click()]);
  const file = info.outputPath("backup.json");
  await download.saveAs(file);
  expect(() => JSON.parse(readFileSync(file, "utf8"))).not.toThrow();

  const other = await (await browser.newContext({ baseURL })).newPage();
  await other.goto("/learn");
  const open = other.locator("input[type=file]");
  await open.setInputFiles(file);
  await expect(other.getByText(`Added 1 lesson and ${cards} review cards`)).toBeVisible();
  await expect(other.getByText(`1 of ${lessons.length} lessons passed`)).toBeVisible();
  await open.setInputFiles("package.json");
  await expect(other.getByText("not a Blearn progress file")).toBeVisible();
});

test("a pass from an old extension counts, and the page offers the new one", async ({ page }) => {
  const { checks } = lessons.find(({ id }) => id === LESSON)!;
  const link = (ext: string) => {
    const result = { v: 1, lesson: LESSON, passed: checks.length, total: checks.length, checks: checks.map(() => 1), ext, blender: "5.2.6", at: 1766563200 };
    return `/r#v1.${Buffer.from(JSON.stringify(result)).toString("base64url")}`;
  };
  await page.goto(link("0.0.1"));
  await expect(page.getByRole("heading", { name: "Lesson passed" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Get the new version" })).toBeVisible();
  await page.goto("/");
  await page.goto(link("99.0.0"));
  await expect(page.getByRole("heading", { name: "Lesson passed" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Get the new version" })).toHaveCount(0);
});

test("a damaged result link says so", async ({ page }) => {
  await page.goto("/r#v1.xx");
  await expect(page.getByRole("status")).toHaveText("Result not saved.");
});
