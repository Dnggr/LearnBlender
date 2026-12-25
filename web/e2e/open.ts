import { expect, test as base, type Page } from "@playwright/test";

/** A test that also fails when the page throws. */
export const test = base.extend<{ noErrors: void }>({
  noErrors: [
    async ({ page }, use) => {
      const errors: string[] = [];
      page.on("pageerror", (error) => errors.push(error.message));
      await use();
      expect(errors).toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

/** Opens a lesson at a place in it: a step id, or `exercise`. */
export async function openLesson(page: Page, lesson: string, place: string) {
  await page.addInitScript(
    ([key, value]) => {
      if (!localStorage.getItem(key)) localStorage.setItem(key, value);
    },
    ["blearn:step:v1", JSON.stringify({ [lesson]: place })],
  );
  await page.goto(`/learn/${lesson}`);
}

/** The numbers on the model that can be seen now. They come when the model is drawn and still. */
export const numbers = (page: Page) => page.locator("[id^=dot-]:visible");
