import { describe, expect, it } from "vitest";
import { backupFileName, makeBackup, restoreBackup } from "./backup";
import { loadProgress, markPassed } from "./progress";
import { loadDeck, newCard, review, saveDeck, SRS_STORE } from "./srs";
import { fakeStorage, throwingStorage } from "./testStorage";

const day = (n: number) => new Date(Date.UTC(2026, 11, n));

describe("backup", () => {
  it("moves everything to an empty browser", () => {
    const pc = fakeStorage();
    markPassed("2-03-extrude", 5, 5, day(1), pc);
    saveDeck({ "2-03-extrude:c1": review(newCard(0), "good", 0) }, pc);
    const phone = fakeStorage();
    const backup = makeBackup(day(2), pc);
    expect(restoreBackup(JSON.stringify(backup), phone)).toEqual({ lessons: 1, cards: 1 });
    expect(loadProgress(phone)).toEqual(loadProgress(pc));
    expect(loadDeck(phone)).toEqual(loadDeck(pc));
    expect(backupFileName(day(2))).toBe("blearn-2026-12-02.json");
  });

  it("keeps the first pass, and the card that was reviewed more", () => {
    const [pc, phone] = [fakeStorage(), fakeStorage()];
    const fresh = newCard(0);
    const learned = review(review(fresh, "good", 0), "good", 0);
    markPassed("a", 5, 5, day(1), pc);
    markPassed("a", 5, 5, day(3), phone);
    markPassed("b", 5, 5, day(3), phone);
    saveDeck({ x: learned, y: fresh }, pc);
    saveDeck({ x: fresh, y: learned }, phone);
    expect(restoreBackup(JSON.stringify(makeBackup(day(4), pc)), phone)).toEqual({ lessons: 0, cards: 0 });
    expect(loadProgress(phone).a.passedAt).toBe(day(1).toISOString());
    expect(loadProgress(phone).b.passedAt).toBe(day(3).toISOString());
    expect(loadDeck(phone)).toEqual({ x: learned, y: learned });
  });

  it("changes nothing for another file, and leaves damaged parts out", () => {
    const storage = fakeStorage();
    for (const text of ["", "nope", "null", "[]", "{}", '{"app":"rulve","v":1}', '{"app":"blearn","v":2}']) expect(restoreBackup(text, storage), text).toBeNull();
    expect(storage.length).toBe(0);
    expect(restoreBackup(JSON.stringify({ app: "blearn", v: 1, progress: { a: 1 }, deck: "x" }), storage)).toEqual({ lessons: 0, cards: 0 });
  });

  it("throws when it can't be saved", () => {
    expect(() => restoreBackup(JSON.stringify(makeBackup(day(1), fakeStorage())), throwingStorage())).toThrow();
  });

  it("finds cards that were saved by their place in the lesson", () => {
    const learned = review(newCard(0), "good", 0);
    const storage = fakeStorage({ [SRS_STORE]: JSON.stringify({ "2-03-extrude:0": learned, "2-03-extrude:6": learned }) });
    expect(Object.keys(loadDeck(storage))).toEqual(["2-03-extrude:c1", "2-03-extrude:c7"]);
  });
});
