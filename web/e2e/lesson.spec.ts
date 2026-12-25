import type { Page } from "@playwright/test";
import lessons from "../src/generated/lessons.json";
import { expect, numbers, openLesson, test } from "./open";

const LESSON = "2-03-extrude";
const bar = (page: Page) => page.locator("input[type=range]");

for (const { id, steps } of lessons) {
  test(`${id} draws its model on the first and the last step`, async ({ page }) => {
    await openLesson(page, id, steps[0].id);
    await expect(numbers(page).first()).toBeVisible();
    await page.evaluate(([key, value]) => localStorage.setItem(key, value), ["blearn:step:v1", JSON.stringify({ [id]: steps.at(-1)!.id })]);
    await page.reload();
    await expect(page.locator("canvas")).toBeVisible();
    await expect(page.getByText("could not be shown")).toHaveCount(0);
  });
}

test("a part plays to its end, from the keyboard", async ({ page }) => {
  await openLesson(page, LESSON, "s6");
  await expect(page.locator("#dot-leg")).toBeVisible();
  await page.locator("#dot-leg").focus();
  await page.keyboard.press("Enter");
  await expect(bar(page)).toBeVisible();
  await expect(page.getByRole("region", { name: "How to make this part" })).toBeFocused();
  await expect(numbers(page)).toHaveCount(0);

  await bar(page).focus();
  await page.keyboard.press("End");
  await expect(page.getByText("Watch again")).toBeVisible();
  await expect(page.getByText("Why it works")).toBeVisible();
});

test("the bar stays while it is held at its end, and ends when it is let go", async ({ page }) => {
  await openLesson(page, LESSON, "s6");
  await page.locator("#dot-leg").click();
  const box = (await bar(page).boundingBox())!;
  const y = box.y + box.height / 2;
  await page.mouse.move(box.x + 20, y);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width + 30, y, { steps: 5 });
  await expect(bar(page)).toBeVisible();
  await page.mouse.up();
  await expect(page.getByText("Watch again")).toBeVisible();
});

test("the text does not jump when the numbers come", async ({ page }) => {
  await openLesson(page, LESSON, "s6");
  await page.locator("canvas").waitFor();
  const top = async () => (await page.getByRole("region").first().boundingBox())!.y;
  const before = await top();
  await expect(numbers(page).first()).toBeVisible();
  expect(await top()).toBe(before);
  await expect(page.getByText("Tap a number")).toBeVisible();
});

test("a double tap on Next does not leave the lesson", async ({ page }) => {
  // Both taps in one go, so a slow computer can't put time between them.
  await openLesson(page, LESSON, "exercise");
  const next = page.getByRole("button", { name: "Next" });
  await expect(next).toBeEnabled();
  const box = (await next.boundingBox())!;
  await page.evaluate(
    ([x, y]) => {
      const tap = () => (document.elementFromPoint(x, y) as HTMLElement).click();
      tap();
      requestAnimationFrame(() => requestAnimationFrame(tap));
    },
    [box.x + box.width / 2, box.y + 20],
  );
  const leave = page.getByRole("link", { name: "All lessons" });
  await expect(leave).toBeVisible();
  await page.waitForTimeout(700);
  expect(page.url()).toContain(LESSON);
  await leave.click();
  await page.waitForURL("**/learn");
});

test("the model turns with the keys and with a drag from a number", async ({ page }) => {
  await page.setViewportSize({ width: 1000, height: 700 });
  await openLesson(page, LESSON, "s6");
  const leg = page.locator("#dot-leg");
  await expect(leg).toBeVisible();
  const place = () => leg.evaluate((dot) => dot.style.transform);
  await page.waitForTimeout(700); // the camera's own movement
  const start = await place();

  await page.getByRole("application").focus();
  await page.keyboard.press("ArrowLeft");
  await expect.poll(place).not.toBe(start);
  const turned = await place();
  await page.keyboard.press("+");
  await expect.poll(place).not.toBe(turned);
  await page.getByLabel("Reset the view").click();
  await expect.poll(place).toBe(start);

  const box = (await leg.boundingBox())!;
  await page.mouse.move(box.x + 22, box.y + 22);
  await page.mouse.down();
  await page.mouse.move(box.x + 102, box.y + 32, { steps: 8 });
  await page.mouse.up();
  await expect.poll(place).not.toBe(start);
  await expect(page.getByRole("button", { name: "Close", exact: true })).toHaveCount(0);
  await leg.click();
  await expect(page.getByRole("button", { name: "Close", exact: true })).toBeVisible();
});

test("after losing the graphics card again and again it offers Try again", async ({ page }) => {
  await openLesson(page, LESSON, "s6");
  await expect(numbers(page).first()).toBeVisible();
  const problem = page.getByText("graphics card is busy");
  for (let i = 0; i < 6 && !(await problem.isVisible()); i++) {
    await page.evaluate(() => document.querySelector("canvas")?.getContext("webgl2")?.getExtension("WEBGL_lose_context")?.loseContext());
    await page.waitForTimeout(500);
  }
  await expect(problem).toBeVisible();
  await page.getByText("Try again").click();
  await expect(numbers(page).first()).toBeVisible();
});
