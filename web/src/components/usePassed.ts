import { useEffect, useState } from "react";
import { loadProgress } from "@/lib/progress";

/** The ids of the passed lessons, or null until this browser's progress is read. */
export function usePassed(): ReadonlySet<string> | null {
  const [passed, setPassed] = useState<ReadonlySet<string> | null>(null);
  useEffect(() => {
    const read = () => setPassed(new Set(Object.keys(loadProgress())));
    read();
    // "Send to site" opens a new tab, so a pass can arrive while this one is open.
    window.addEventListener("storage", read);
    return () => window.removeEventListener("storage", read);
  }, []);
  return passed;
}
