import { useEffect, useState } from "react";
import { isDue, loadDeck } from "@/lib/srs";

/** How many cards wait for a review. 0 until this browser's deck is read. */
export function useDueCount(): number {
  const [count, setCount] = useState(0);
  useEffect(() => {
    const read = () => setCount(Object.values(loadDeck()).filter((card) => isDue(card)).length);
    read();
    window.addEventListener("storage", read);
    return () => window.removeEventListener("storage", read);
  }, []);
  return count;
}
