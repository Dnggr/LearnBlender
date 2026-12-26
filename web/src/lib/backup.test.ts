import { describe, expect, it } from "vitest";
import { makeBackup, restoreBackup } from "./backup";
import { loadSteps, saveStep } from "./lessonStep";
import { loadProgress, markPassed } from "./progress";
import { loadDeck, newCard, review, saveDeck } from "./srs";
import { fakeStorage, throwingStorage } from "./testStorage";
import { loadTicks, saveTicks } from "./ticks";

const EARLY = new Date("2026-01-01T10:00:00Z");
const LATE = new Date("2026-02-01T10:00:00Z");

function filled() {
  const storage = fakeStorage();
  markPassed("2-03-extrude", 4, 4, EARLY, storage);
  saveDeck({ "2-03-extrude:0": review(newCard(0), "good", 0) }, storage);
  saveStep("2-04-inset", "s5", storage);
  saveTicks("8-01-fbx-export", ["It stands upright."], storage);
  return storage;
}

describe("a backup", () => {
  it("brings everything to an empty browser", () => {
    const [from, to] = [filled(), fakeStorage()];
    expect(restoreBackup(makeBackup(LATE, from), to)).toEqual({ ok: true, passed: new Set(["2-03-extrude"]) });
    expect(loadProgress(to)).toEqual(loadProgress(from));
    expect(loadDeck(to)).toEqual(loadDeck(from));
    expect(loadSteps(to)).toEqual({ "2-04-inset": "s5" });
    expect(loadTicks("8-01-fbx-export", to)).toEqual(["It stands upright."]);
  });

  it("adds to what is there and takes nothing away", () => {
    const to = fakeStorage();
    markPassed("2-03-extrude", 4, 4, LATE, to);
    markPassed("1-01-look-around", 5, 5, LATE, to);
    const further = review(review(newCard(0), "good", 0), "good", 0);
    saveDeck({ "2-03-extrude:0": further, "1-01-look-around:0": newCard(0) }, to);
    saveStep("2-04-inset", "s9", to);
    saveTicks("8-01-fbx-export", ["Its front looks at you."], to);
    expect(restoreBackup(makeBackup(LATE, filled()), to)).toEqual({ ok: true, passed: new Set(["2-03-extrude", "1-01-look-around"]) });
    expect(loadProgress(to)["2-03-extrude"].passedAt).toBe(EARLY.toISOString());
    expect(loadDeck(to)["2-03-extrude:0"]).toEqual(further);
    expect(Object.keys(loadDeck(to))).toHaveLength(2);
    expect(loadSteps(to)).toEqual({ "2-04-inset": "s9" });
    expect(loadTicks("8-01-fbx-export", to)).toEqual(["Its front looks at you.", "It stands upright."]);
  });

  it("does not bring back the long gap of a card that was forgotten after the file was saved", () => {
    const known = review(review(review(newCard(0), "good", 0), "good", 0), "good", 0);
    const [from, to] = [fakeStorage(), fakeStorage()];
    saveDeck({ "2-03-extrude:0": known }, from);
    const forgotten = review(known, "again", 1);
    saveDeck({ "2-03-extrude:0": forgotten }, to);
    restoreBackup(makeBackup(LATE, from), to);
    expect(loadDeck(to)["2-03-extrude:0"]).toEqual(forgotten);
    // and the other way around: a file from after that brings the short gap
    restoreBackup(makeBackup(LATE, to), from);
    expect(loadDeck(from)["2-03-extrude:0"]).toEqual(forgotten);
  });

  it("refuses a file that is no backup, and changes nothing", () => {
    for (const text of ["", "no json", "null", "[]", "{}", '{"blearn":"1","stores":{}}', '{"blearn":1}']) {
      const to = filled();
      const before = makeBackup(LATE, to);
      expect(restoreBackup(text, to), text).toEqual({ ok: false, why: "not a backup" });
      expect(makeBackup(LATE, to)).toBe(before);
    }
    expect(restoreBackup('{"blearn":2,"stores":{}}', filled())).toEqual({ ok: false, why: "newer" });
  });

  it("leaves out the damaged parts of a file", () => {
    const to = filled();
    const stores = { "blearn:progress:v1": { "1-02": { passedAt: 5 } }, "blearn:srs:v1": { "1-02:0": { due: 0, ease: 2 } }, "blearn:step:v1": [], "blearn:ticks:v1": { a: [1] } };
    const before = makeBackup(LATE, to);
    expect(restoreBackup(JSON.stringify({ blearn: 1, stores }), to)).toEqual({ ok: true, passed: new Set(["2-03-extrude"]) });
    expect(makeBackup(LATE, to)).toBe(before);
  });

  it("says so when the browser saves nothing", () => {
    expect(restoreBackup(makeBackup(LATE, filled()), throwingStorage())).toEqual({ ok: false, why: "blocked" });
  });
});
