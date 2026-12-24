import { describe, expect, it } from "vitest";
import { allCards, dueCards, nextDue } from "./cards";
import { LESSONS } from "./lessons";
import { newCard, type Deck } from "./srs";

const known = new Set(["a:c1", "a:c2", "b:c1"]);
const at = (due: number) => ({ ...newCard(0), due });

describe("cards", () => {
  it("lists every card of the course once", () => {
    expect(allCards().size).toBe(LESSONS.reduce((sum, { cards }) => sum + cards.length, 0));
    expect(allCards().get("2-03-extrude:c1")).toMatchObject({ q: "Extrude hotkey", a: "E", lesson: { number: "2-03" } });
  });

  it("gives the cards that are due, the oldest first, without the ones the course no longer has", () => {
    const deck: Deck = { "a:c1": at(50), "a:c2": at(20), "b:c1": at(200), "gone:c1": at(1) };
    expect(dueCards(deck, known, 100)).toEqual(["a:c2", "a:c1"]);
    expect(nextDue(deck, known, 100)).toBe(200);
    expect(nextDue(deck, known, 300)).toBeNull();
    expect(dueCards({}, known, 100)).toEqual([]);
  });
});
