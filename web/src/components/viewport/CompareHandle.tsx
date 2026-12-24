"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";

interface CompareHandleProps {
  /** the number of the step that is compared with the one before */
  step: number;
  /** where the line is, as a part (0 to 1) of the picture's width */
  onMove(split: number): void;
}

/** How far a key moves the line. */
const KEY_STEP = 0.05;
const keep = (at: number) => Math.min(1, Math.max(0, at));

/** The line between before and after. It stays between the tools and the right edge, so it can always be taken hold of again. */
export default function CompareHandle({ step, onMove }: CompareHandleProps) {
  const track = useRef<HTMLDivElement>(null);
  /** 0 to 1 of the track */
  const [at, setAt] = useState(0.5);
  /** how far from the line's middle it was taken hold of */
  const grip = useRef<number | null>(null);

  const tell = useEffectEvent(() => {
    const { offsetLeft, offsetWidth, parentElement } = track.current!;
    onMove((offsetLeft + at * offsetWidth) / parentElement!.offsetWidth);
  });
  useEffect(() => tell(), [at]);
  useEffect(() => {
    const observer = new ResizeObserver(() => tell());
    observer.observe(track.current!);
    return () => observer.disconnect();
  }, []);

  const onKeyDown = (e: React.KeyboardEvent) => {
    const targets: Record<string, number> = {
      ArrowLeft: at - KEY_STEP,
      ArrowDown: at - KEY_STEP,
      ArrowRight: at + KEY_STEP,
      ArrowUp: at + KEY_STEP,
      Home: 0,
      End: 1,
    };
    if (!Object.hasOwn(targets, e.key)) return;
    e.preventDefault();
    setAt(keep(targets[e.key]));
  };
  const onPointerDown = (e: React.PointerEvent) => {
    if (!e.isPrimary || e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    const room = track.current!.getBoundingClientRect();
    grip.current = e.clientX - (room.left + at * room.width);
  };
  const onPointerMove = (e: React.PointerEvent) => {
    if (grip.current === null || !e.isPrimary) return;
    const room = track.current!.getBoundingClientRect();
    setAt(keep((e.clientX - grip.current - room.left) / room.width));
  };
  const letGo = () => {
    grip.current = null;
  };

  const before = Math.round(at * 100);
  const name = "absolute bottom-2 rounded-sm bg-head px-2.5 py-1.5 text-xs whitespace-nowrap text-fg";
  return (
    <div className="tools-room pointer-events-none absolute inset-0">
      {/* half a handle less on the right, so all of it can still be touched there */}
      <div ref={track} className="mr-5.5 h-full">
        <div className="relative h-full">
          <div
            role="slider"
            tabIndex={0}
            aria-label={`Compare step ${step} with the step before`}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={before}
            aria-valuetext={`${before}% before, ${100 - before}% after`}
            onKeyDown={onKeyDown}
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={letGo}
            onPointerCancel={letGo}
            style={{ left: `${at * 100}%` }}
            className="pointer-events-auto absolute inset-y-0 w-11 -translate-x-1/2 cursor-ew-resize touch-none select-none focus-visible:-outline-offset-2"
          >
            <span className="absolute inset-y-0 left-1/2 w-0.5 -translate-x-1/2 bg-white" />
            <span className="absolute top-1/2 left-1/2 grid size-7 -translate-1/2 place-items-center rounded-full bg-white text-black">
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M5 5 2 8l3 3M11 5l3 3-3 3" />
              </svg>
            </span>
            <span className={`${name} right-1/2 mr-2`}>Before step {step}</span>
            <span className={`${name} left-1/2 ml-2`}>After step {step}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
