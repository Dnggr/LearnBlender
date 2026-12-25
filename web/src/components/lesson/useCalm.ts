import { useSyncExternalStore } from "react";

const query = () => window.matchMedia("(prefers-reduced-motion: reduce)");
const subscribe = (onChange: () => void) => {
  const asked = query();
  asked.addEventListener("change", onChange);
  return () => asked.removeEventListener("change", onChange);
};

/** Whether the learner asked their device for less motion. */
export const useCalm = (): boolean =>
  useSyncExternalStore(
    subscribe,
    () => query().matches,
    () => false,
  );
