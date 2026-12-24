import { useEffect, useMemo, useRef } from "react";

/** How long a press must last to be a hold, and how far it may move meanwhile. */
const HOLD_MS = 500;
const HOLD_SLOP = 6;

/**
 * Opens a menu on press and hold, on right-click, and with the Menu key or Shift + F10. `on(target)` gives the
 * handlers for one button. `isTap` says whether a click is one: the click at the end of a hold is not.
 */
export function useHold<T>(onHold: (target: T) => void) {
  const latest = useRef(onHold);
  useEffect(() => {
    latest.current = onHold;
  });
  const press = useRef<{ timer: number; x: number; y: number } | null>(null);
  const held = useRef(false);

  const hold = useMemo(() => {
    const stop = () => {
      if (press.current) window.clearTimeout(press.current.timer);
      press.current = null;
    };
    const open = (target: T) => {
      stop();
      held.current = true;
      latest.current(target);
    };
    return {
      stop,
      on: (target: T) => ({
        onPointerDown(e: React.PointerEvent) {
          stop();
          held.current = false;
          if (e.isPrimary && e.button === 0) press.current = { timer: window.setTimeout(() => open(target), HOLD_MS), x: e.clientX, y: e.clientY };
        },
        onPointerMove(e: React.PointerEvent) {
          const from = press.current;
          if (from && Math.hypot(e.clientX - from.x, e.clientY - from.y) > HOLD_SLOP) stop();
        },
        onPointerUp: stop,
        onPointerCancel: stop,
        onPointerLeave: stop,
        /** Also what a phone sends for a long press, and Windows for the Menu key. */
        onContextMenu(e: React.MouseEvent) {
          e.preventDefault();
          open(target);
        },
        onKeyDown(e: React.KeyboardEvent) {
          if (e.key !== "ContextMenu" && !(e.key === "F10" && e.shiftKey)) return;
          e.preventDefault();
          open(target);
        },
      }),
      /** A key gives a click with detail 0. */
      isTap: (e: React.MouseEvent) => !held.current || e.detail === 0,
    };
  }, []);
  useEffect(() => hold.stop, [hold]);
  return hold;
}
