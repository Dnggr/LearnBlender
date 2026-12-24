"use client";

import { useEffectEvent, useImperativeHandle, useLayoutEffect, useRef, type ReactNode, type Ref, type RefObject } from "react";
import { anchorTo, placeCard, placeClear, type Box, type Place, type Side } from "@/lib/cardPlace";

interface Point {
  x: number;
  y: number;
}

/** What the small card stays clear of, in pixels from the picture's top left corner, once the camera stands still. */
export interface KeepClear {
  /** where faces are selected or move */
  change: Box[];
  /** the rest of the model */
  model: Box[];
  /** where the part is then */
  part: Point;
  /** the number of the action on screen: a new one gets a new place */
  action: number;
}

export interface CardHandle {
  /**
   * Moves the card and its line to a part, given in pixels from the picture's top left corner. With `clear` it is the
   * small card, which looks for a place that hides nothing. Without, it goes on the side away from the part.
   */
  point(part: Point, clear?: KeepClear): void;
}

interface PointingCardProps {
  ref: Ref<CardHandle>;
  /** null when no part is open */
  card: ReactNode;
  /** whether the card only has the action being shown */
  small: boolean;
  /** the card or its room changed its size: `point` must be called again */
  onResize(): void;
  /** the mode in the corner, which the small card does not cover either */
  corner: RefObject<HTMLElement | null>;
  /** what lies over the line, and under the card */
  children: ReactNode;
}

/** How far the card stays from the edges of its room. */
const MARGIN = 8;

/**
 * The open part's card inside the picture, with a line to the part. It stays clear of the tools on the left, and of
 * the mode at the top and the keys at the bottom unless the picture is very low.
 */
export default function PointingCard({ ref, card, small, onResize, corner, children }: PointingCardProps) {
  const room = useRef<HTMLDivElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const scroller = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const line = useRef<SVGLineElement>(null);
  const end = useRef<SVGCircleElement>(null);
  const side = useRef<Side | undefined>(undefined);
  /** where the small card is, and for which action */
  const chosen = useRef<{ place: Place; action: number | null } | null>(null);
  /** measured when they change, and not each time the picture is drawn */
  const sizes = useRef({ left: 0, top: 0, room: { width: 0, height: 0 }, card: { width: 0, height: 0 }, corner: { right: 0, bottom: 0 } });
  const open = Boolean(card);

  // Without React, because this happens each time the picture is drawn.
  useImperativeHandle(ref, () => ({
    point(part, clear) {
      if (!line.current || !box.current) return;
      const { left, top, room, card, corner } = sizes.current;
      const inRoom = { x: part.x - left, y: part.y - top };
      let place;
      if (clear) {
        const move = (boxes: Box[]) => boxes.map((b) => ({ left: b.left - left, top: b.top - top, right: b.right - left, bottom: b.bottom - top }));
        const change = move([...clear.change, { left: 0, top: 0, ...corner }]);
        const stay = chosen.current?.place;
        const part = { x: clear.part.x - left, y: clear.part.y - top };
        const found = placeClear(part, room, card, MARGIN, { change, model: move(clear.model) }, stay, chosen.current?.action !== clear.action);
        chosen.current = { place: found, action: clear.action };
        place = { ...found, anchor: anchorTo(inRoom, found, card) };
      } else {
        place = placeCard(inRoom, room, card, MARGIN, side.current);
        side.current = place.side;
        chosen.current = null;
      }
      box.current.style.transform = `translate(${place.left}px, ${place.top}px)`;
      const ends = { x1: place.anchor.x + left, y1: place.anchor.y + top, x2: part.x, y2: part.y };
      for (const [name, value] of Object.entries(ends)) line.current.setAttribute(name, String(value));
      end.current!.setAttribute("cx", String(part.x));
      end.current!.setAttribute("cy", String(part.y));
    },
  }), []);

  /** Takes the sizes, and shows whether there is more to read below. */
  const measure = () => {
    const [r, b, c] = [room.current!, box.current!, corner.current];
    const [picture, mode] = [r.parentElement!.parentElement!.getBoundingClientRect(), c?.getBoundingClientRect()];
    sizes.current = {
      left: r.offsetLeft,
      top: r.parentElement!.offsetTop,
      room: { width: r.clientWidth, height: r.clientHeight },
      card: { width: b.offsetWidth, height: b.offsetHeight },
      corner: mode ? { right: mode.right - picture.left + 4, bottom: mode.bottom - picture.top + 4 } : { right: 0, bottom: 0 },
    };
    const { scrollHeight, scrollTop, clientHeight } = scroller.current!;
    b.toggleAttribute("data-more", scrollHeight - scrollTop - clientHeight > 4);
  };
  const measured = useEffectEvent(measure);

  // Before the picture is drawn with a card that opened, or that shows something else.
  useLayoutEffect(() => {
    if (open) measured();
  }, [open, card]);

  useLayoutEffect(() => {
    if (!open) return;
    side.current = undefined;
    chosen.current = null;
    // The first call comes right after the card opens. By then the stage knows the picture's new size and what it shows.
    const observer = new ResizeObserver(() => {
      measured();
      if (chosen.current) chosen.current.action = null; // the old place was for the old size
      onResize();
    });
    for (const element of [room, box, content, corner]) if (element.current) observer.observe(element.current);
    return () => observer.disconnect();
  }, [open, onResize, corner]);

  return (
    <>
      {open && (
        <svg aria-hidden className="pointer-events-none absolute inset-0 size-full">
          <line ref={line} stroke="var(--fg)" strokeWidth={1.5} />
          <circle ref={end} r={4} fill="var(--fg)" />
        </svg>
      )}
      {children}
      <div className={`tools-room pointer-events-none absolute inset-x-0 z-20 ${small ? "low:top-0" : "[@container_viewport_(height<18rem)]:inset-y-0"} inset-y-8`}>
        <div ref={room} className="relative h-full">
          {/* The full card is at most half the room, less the margin and half a dot. */}
          <div
            ref={box}
            className={`group/box absolute top-0 left-0 flex max-h-[calc(100%-1rem)] flex-col ${small ? "w-[min(15rem,calc(100%-1rem))] low:w-[min(28rem,calc(100%-6rem))]" : "w-[min(18rem,calc(50%-2.125rem))]"}`}
          >
            <div ref={scroller} onScroll={measure} className="pointer-events-auto min-h-0 overflow-y-auto overscroll-contain rounded-md">
              {/* always there, so screen readers hear about a card that opens */}
              <div ref={content} aria-live="polite">
                {card}
              </div>
            </div>
            <span
              aria-hidden
              className="absolute inset-x-0 bottom-0 hidden h-6 place-items-center rounded-b-md border-t border-line bg-head text-xs text-fg group-data-more/box:grid"
            >
              Scroll for more
            </span>
          </div>
        </div>
      </div>
    </>
  );
}
