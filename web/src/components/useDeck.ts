"use client";

import { useEffect, useState } from "react";
import { loadDeck, saveDeck, type Deck } from "@/lib/srs";

/** The spaced-repetition schedule, loaded from and saved to this device. */
export function useDeck() {
  const [deck, setDeck] = useState<Deck>({});
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- loading saved data once on mount
    setDeck(loadDeck());
    setLoaded(true);
  }, []);
  useEffect(() => {
    if (loaded) saveDeck(deck);
  }, [deck, loaded]);
  return { deck, setDeck, loaded };
}
