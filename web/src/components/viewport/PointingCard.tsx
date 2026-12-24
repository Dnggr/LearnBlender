"use client";

import { useEffect, useImperativeHandle, useRef, type ReactNode, type Ref } from "react";
import { placeCard, type Side } from "@/lib/cardPlace";

export interface CardHandle {
  /** Moves the card and its line to a part, given in pixels from the picture's top left corner. */
  point(part: { x: number; y: number }): void;
}

interface PointingCardProps {
  ref: Ref<CardHandle>;
  /** null when no part is open */
  card: ReactNode;
  /** the card was moved or changed its size: `point` must be called again */
  onResize(): void;
  /** what lies over the line, and under the card */
  children: ReactNode;
}

/** How far the card stays from the edges of its room. */
const MARGIN = 8;

/**
 * The open part's card inside the picture, with a line to the part. It stays clear of the tools on the left, and of
 * the mode at the top and the keys at the bottom unless the picture is very low.
 */
export default function PointingCard({ ref, card, onResize, children }: PointingCardProps) {
  const room = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const line = useRef<SVGLineElement>(null);
  const end = useRef<SVGCircleElement>(null);
  const side = useRef<Side | undefined>(undefined);
  const open = Boolean(card);

  // Without React, because this happens each time the picture is drawn.
  useImperativeHandle(ref, () => ({
    point(part) {
      if (!line.current || !box.current || !room.current) return;
      const [left, top] = [room.current.offsetLeft, room.current.parentElement!.offsetTop];
      const place = placeCard(
        { x: part.x - left, y: part.y - top },
        { width: room.current.clientWidth, height: room.current.clientHeight },
        { width: box.current.offsetWidth, height: box.current.offsetHeight },
        MARGIN,
        side.current,
      );
      side.current = place.side;
      box.current.style.transform = `translate(${place.left}px, ${place.top}px)`;
      const ends = { x1: place.anchor.x + left, y1: place.anchor.y + top, x2: part.x, y2: part.y };
      for (const [name, value] of Object.entries(ends)) line.current.setAttribute(name, String(value));
      end.current!.setAttribute("cx", String(part.x));
      end.current!.setAttribute("cy", String(part.y));
    },
  }), []);

  useEffect(() => {
    if (!open) return;
    side.current = undefined;
    const observer = new ResizeObserver(onResize);
    observer.observe(box.current!);
    observer.observe(room.current!);
    return () => observer.disconnect();
  }, [open, onResize]);

  return (
    <>
      {open && (
        <svg aria-hidden className="pointer-events-none absolute inset-0 size-full">
          <line ref={line} stroke="var(--fg)" strokeWidth={1.5} />
          <circle ref={end} r={4} fill="var(--fg)" />
        </svg>
      )}
      {children}
      <div className="tools-room pointer-events-none absolute inset-x-0 inset-y-8 z-20 [@container_viewport_(height<18rem)]:inset-y-0">
        <div ref={room} className="relative h-full">
          {/* Always there, so screen readers hear about a card that opens. At most half the room, less the margin and half a dot. */}
          <div
            ref={box}
            aria-live="polite"
            className="pointer-events-auto absolute top-0 left-0 max-h-[calc(100%-1rem)] w-[min(18rem,calc(50%-2.125rem))] overflow-y-auto overscroll-contain rounded-md shadow-[0_0_0_1px_var(--gap)] empty:hidden"
          >
            {card}
          </div>
        </div>
      </div>
    </>
  );
}
