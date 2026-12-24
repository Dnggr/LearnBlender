"use client";

import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { dragSpeed, nearestSnap, nextSnap, snapHeights, type Snap } from "@/lib/sheet";
import type { Arrangement } from "./useArrangement";

interface SheetProps {
  /** only in the `sheet` arrangement it can be pulled up and down; in the others it is a plain area */
  arrangement: Arrangement | null;
  snap: Snap;
  onSnap(snap: Snap): void;
  children: ReactNode;
}

/** A finger that moves less than this is a tap. */
const DRAG_SLOP = 6;
const HEIGHT_NAMES: Record<Snap, string> = { peek: "low", half: "half", full: "high" };

/** The area with the lesson's text. On a phone it is a sheet with three heights, and the picture gets what is left. */
export default function Sheet({ arrangement, snap, onSnap, children }: SheetProps) {
  const sheet = useRef<HTMLDivElement>(null);
  /** the height the picture and the sheet share */
  const [room, setRoom] = useState<number | null>(null);
  /** the height under the finger */
  const [dragged, setDragged] = useState<number | null>(null);
  const press = useRef<{ y: number; height: number; moved: boolean; points: { y: number; time: number }[] } | null>(null);
  /** the click at the end of a drag is not a tap */
  const skipClick = useRef(false);

  useLayoutEffect(() => {
    const parent = sheet.current!.parentElement!;
    // without the padding, which keeps clear of the phone's home indicator
    const measure = () => setRoom(Math.floor(parent.getBoundingClientRect().height - parseFloat(getComputedStyle(parent).paddingBottom)));
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(parent);
    return () => observer.disconnect();
  }, []);

  const isSheet = arrangement === "sheet";
  // The handle goes away when the phone is turned, also under a finger, and then no pointerup follows.
  useLayoutEffect(() => {
    if (!isSheet) return;
    return () => {
      press.current = null;
      setDragged(null);
    };
  }, [isSheet]);
  const heights = snapHeights(room ?? 0);
  const height = isSheet && room !== null ? (dragged ?? heights[snap]) : undefined;

  const onPointerDown = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (!e.isPrimary || e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    skipClick.current = false;
    press.current = { y: e.clientY, height: sheet.current!.offsetHeight, moved: false, points: [] };
  };
  const onPointerMove = (e: React.PointerEvent) => {
    const now = press.current;
    if (!now || !e.isPrimary) return;
    now.points.push({ y: e.clientY, time: e.timeStamp });
    now.moved ||= Math.abs(e.clientY - now.y) > DRAG_SLOP;
    if (now.moved) setDragged(Math.min(heights.full, Math.max(heights.peek, now.height + now.y - e.clientY)));
  };
  const onPointerUp = (e: React.PointerEvent) => {
    const now = press.current;
    if (!now || !e.isPrimary) return;
    press.current = null;
    if (!now.moved) return;
    skipClick.current = true;
    onSnap(nearestSnap(now.height + now.y - e.clientY, dragSpeed(now.points, e.timeStamp), heights));
    setDragged(null);
  };
  const onPointerCancel = () => {
    press.current = null;
    setDragged(null);
  };
  const onClick = (e: React.MouseEvent) => {
    const skip = skipClick.current && e.detail > 0; // a key gives a click with detail 0
    skipClick.current = false;
    if (!skip) onSnap(snap === "full" ? "peek" : nextSnap(snap, 1));
  };
  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
    e.preventDefault();
    onSnap(nextSnap(snap, e.key === "ArrowUp" ? 1 : -1));
  };

  return (
    <div
      ref={sheet}
      style={{ height }}
      className={`flex h-1/2 shrink-0 flex-col rounded-t-md bg-panel beside:h-auto beside:w-[max(50%,19rem)] beside:overflow-hidden beside:rounded-md lg:h-auto lg:w-100 lg:overflow-hidden lg:rounded-md ${dragged === null ? "transition-[height] duration-200" : ""}`}
    >
      {/* the room for the handle, Back and Next until it is known whether they are needed */}
      {arrangement === null && <div className="h-22 shrink-0 beside:h-14 lg:hidden" />}
      {isSheet && (
        // 32 px to see and 44 px to press: the rest is the edge of what is above and below, so the sheet must not clip it
        <button
          type="button"
          aria-label={`Sheet height: ${HEIGHT_NAMES[snap]}`}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={onPointerCancel}
          onClick={onClick}
          onKeyDown={onKeyDown}
          className="group relative grid h-8 w-full shrink-0 cursor-ns-resize touch-none place-items-center select-none after:absolute after:inset-x-0 after:-inset-y-1.5 focus-visible:-outline-offset-2"
        >
          <span className="h-1 w-10 rounded-full bg-muted group-hover:bg-fg" />
        </button>
      )}
      {children}
    </div>
  );
}
