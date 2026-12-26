import { useEffect, useState } from "react";
import { loadDeck, type Deck } from "@/lib/srs";

/**
 * The review cards of this browser and the time they were read at. The deck is null until then. It is read again when
 * the learner comes back to a tab that stayed open, because cards become due while nobody looks.
 */
export function useDeck(): { deck: Deck | null; readAt: number } {
  const [state, setState] = useState<{ deck: Deck | null; readAt: number }>({ deck: null, readAt: 0 });
  useEffect(() => {
    const read = () => setState({ deck: loadDeck(), readAt: Date.now() });
    read();
    // A pass that arrives in another tab adds cards.
    window.addEventListener("storage", read);
    window.addEventListener("focus", read);
    document.addEventListener("visibilitychange", read);
    return () => {
      window.removeEventListener("storage", read);
      window.removeEventListener("focus", read);
      document.removeEventListener("visibilitychange", read);
    };
  }, []);
  return state;
}
