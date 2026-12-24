import { describe, expect, it } from "vitest";
import { getLesson } from "./lessons";
import { loadProgress } from "./progress";
import { recordPass } from "./recordPass";
import { loadDeck, newCard, review, saveDeck, SRS_STORE } from "./srs";
import { fakeStorage, throwingStorage } from "./testStorage";

const lesson = getLesson("2-03-extrude")!;

describe("recordPass", () => {
  it("ticks the lesson and adds one card for each lesson card", () => {
    const storage = fakeStorage();
    expect(recordPass(lesson, 4, storage)).toEqual({ lesson: true, cards: true });
    expect(loadProgress(storage)[lesson.id]).toMatchObject({ passed: 4, total: 4 });
    expect(Object.keys(loadDeck(storage))).toEqual(lesson.cards.map(({ id }) => `${lesson.id}:${id}`));
  });

  it("keeps the schedule of a card that is already in the deck", () => {
    const storage = fakeStorage();
    const learned = review(newCard(0), "good", 0);
    saveDeck({ [`${lesson.id}:c1`]: learned, "1-01-view:c1": learned }, storage);
    recordPass(lesson, 4, storage);
    const deck = loadDeck(storage);
    expect(deck[`${lesson.id}:c1`]).toEqual(learned);
    expect(deck["1-01-view:c1"]).toEqual(learned);
    expect(Object.keys(deck)).toHaveLength(lesson.cards.length + 1);
  });

  it("still ticks the lesson when the cards can't be saved", () => {
    const storage = fakeStorage();
    const { setItem } = storage;
    storage.setItem = (key, value) => {
      if (key === SRS_STORE) throw new Error("full");
      setItem(key, value);
    };
    expect(recordPass(lesson, 4, storage)).toEqual({ lesson: true, cards: false });
    expect(loadProgress(storage)).toHaveProperty([lesson.id]);
  });

  it("says nothing was saved when storage is blocked", () => {
    expect(recordPass(lesson, 4, throwingStorage())).toEqual({ lesson: false, cards: false });
  });
});
