import { describe, expect, it } from "vitest";
import { cardId, dueCards, formatGap, gradeCard, isDue, loadDeck, newCard, refreshQueue, review, saveDeck } from "./srs";
import { fakeStorage, throwingStorage } from "./testStorage";

const DAY = 86_400_000;

describe("spaced repetition", () => {
  it("stretches the gap with each good review", () => {
    const t = 0;
    const a = review(undefined, "good", t);
    expect(a.due).toBe(DAY);
    const b = review(a, "good", a.due);
    expect(b.interval).toBe(4);
    const c = review(b, "good", b.due);
    expect(c.interval).toBe(10);
  });
  it("brings a forgotten card back in 10 minutes and resets it", () => {
    const b = review(review(undefined, "good", 0), "good", DAY);
    const f = review(b, "again", 5 * DAY);
    expect(f.due - 5 * DAY).toBe(10 * 60_000);
    expect(f.reps).toBe(0);
    expect(f.lapses).toBe(1);
    expect(f.ease).toBeLessThan(b.ease);
    expect(review(f, "good", f.due).interval).toBe(1);
  });
  it("knows when a card is due", () => {
    const c = review(undefined, "good", 0);
    // a few hours early is the same day for the learner, but not ten minutes after a card was forgotten
    expect(isDue(c, DAY / 2)).toBe(false);
    expect(isDue(c, (DAY * 2) / 3)).toBe(true);
    expect(isDue(review(c, "again", DAY), DAY + 9 * 60_000)).toBe(false);
    expect(isDue(undefined)).toBe(false);
  });
  it("formats gaps", () => {
    expect(formatGap(10 * 60_000)).toBe("10 min");
    expect(formatGap(DAY)).toBe("1 day");
    expect(formatGap(4 * DAY)).toBe("4 days");
    expect(formatGap(90 * DAY)).toBe("3 months");
  });
  it("finds the due cards in the order of the course, and no card that a lesson lost", () => {
    const deck = { "b:0": newCard(0), "a:1": newCard(0), "a:0": review(undefined, "good", 0), "a:7": newCard(0), "gone:0": newCard(0) };
    const lessons = [{ id: "a", cards: 2 }, { id: "b", cards: 1 }];
    expect(dueCards(deck, lessons, 0)).toEqual(["a:1", "b:0"]);
    expect(dueCards(deck, lessons, DAY)).toEqual(["a:0", "a:1", "b:0"]);
  });
  it("asks no card again that was answered in another tab, and keeps the ones that were not known", () => {
    const deck = { a: review(undefined, "good", 0), b: review(undefined, "again", 0), c: newCard(0), d: newCard(0) };
    expect(refreshQueue(["a", "b", "c"], deck, ["c", "d"], 0)).toEqual(["b", "c", "d"]);
    // a card that was known is due again a day later
    expect(refreshQueue([], deck, ["a"], DAY)).toEqual(["a"]);
  });
  it("saves an answer without losing what another tab added", () => {
    const storage = fakeStorage();
    saveDeck({ [cardId("a", 0)]: newCard(0), [cardId("b", 0)]: newCard(0) }, storage);
    const next = gradeCard("a:0", "good", 0, storage);
    expect(next["a:0"].due).toBe(DAY);
    expect(loadDeck(storage)).toEqual(next);
    expect(Object.keys(next)).toEqual(["a:0", "b:0"]);
    expect(gradeCard("a:0", "good", 0, throwingStorage())["a:0"].reps).toBe(1);
  });
});
