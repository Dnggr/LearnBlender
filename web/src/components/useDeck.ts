import { useEffect, useState } from "react";
import { loadDeck, type Deck } from "@/lib/srs";

/** The review cards of this browser and the time they were read at. The deck is null until then. */
export function useDeck(): { deck: Deck | null; readAt: number } {
  const [state, setState] = useState<{ deck: Deck | null; readAt: number }>({ deck: null, readAt: 0 });
  useEffect(() => {
    const read = () => setState({ deck: loadDeck(), readAt: Date.now() });
    read();
    // A pass that arrives in another tab adds cards.
    window.addEventListener("storage", read);
    return () => window.removeEventListener("storage", read);
  }, []);
  return state;
}
