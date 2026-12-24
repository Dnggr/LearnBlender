import { useEffect } from "react";

/**
 * Keeps the screen of a phone or tablet on while `active`, because the learner's hands are at the PC. A browser that
 * can't, or won't when the battery is low, leaves the screen as it is.
 */
export function useAwake(active: boolean) {
  useEffect(() => {
    if (!active || !("wakeLock" in navigator) || !window.matchMedia("(pointer: coarse)").matches) return;
    let lock: WakeLockSentinel | null = null;
    let left = false;
    const ask = async () => {
      if (document.visibilityState !== "visible") return;
      try {
        const next = await navigator.wakeLock.request("screen");
        if (left) void next.release();
        else lock = next;
      } catch {
        // Not allowed now. It is asked again when the page comes back.
      }
    };
    void ask();
    // The browser takes the lock away when the page is hidden.
    document.addEventListener("visibilitychange", ask);
    return () => {
      left = true;
      document.removeEventListener("visibilitychange", ask);
      void lock?.release();
    };
  }, [active]);
}
