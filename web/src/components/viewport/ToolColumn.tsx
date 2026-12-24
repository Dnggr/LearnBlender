"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { Icon } from "../ui";
import type { ViewName } from "./stage";

interface ToolColumnProps {
  playing: boolean;
  /** plays and pauses; leave it out when there is nothing to play */
  onPlay?(): void;
  wire: boolean;
  onWire(on: boolean): void;
  ghost: boolean;
  /** leave it out when there is no other shape to draw */
  onGhost?(on: boolean): void;
  compare: boolean;
  /** says why there is nothing to compare; leave it out when there is */
  compareNote?: string;
  /** also called when there is nothing to compare, to tell the learner why */
  onCompare(): void;
  /** `home` is the view the picture started from */
  onView(view: ViewName | "home"): void;
}

const VIEWS: { label: string; view: ViewName | "home" }[] = [
  { label: "Top", view: "top" },
  { label: "Front", view: "front" },
  { label: "Below", view: "below" },
  { label: "Reset", view: "home" },
];

/**
 * The tools on the left edge of the picture. When it is too low for one column of 44 px buttons they go on
 * in the next one. `.tools-room` in globals.css keeps the model clear of them: change it with the number of
 * buttons. From 1024 px wide the views have their own buttons. Under that, one button opens them.
 */
export default function ToolColumn({ playing, onPlay, wire, onWire, ghost, onGhost, compare, compareNote, onCompare, onView }: ToolColumnProps) {
  return (
    <div
      role="group"
      aria-label="Tools"
      // `w-0`: its own width would be that of all buttons in one row, which spreads the columns and lies over the model
      className="absolute inset-y-1 left-1 grid w-0 auto-cols-[2.75rem] grid-flow-col grid-rows-[repeat(auto-fill,2.75rem)] content-start justify-start gap-0.5"
    >
      <Tool label={playing ? "Pause" : "Play"} disabled={!onPlay} title={onPlay ? undefined : "Nothing to play in this step"} onClick={onPlay}>
        {playing ? <Icon.Pause width={16} height={16} aria-hidden /> : <Icon.Play width={16} height={16} aria-hidden />}
      </Tool>
      <Tool label="Wire" aria-pressed={wire} onClick={() => onWire(!wire)} />
      <Tool label="Ghost" aria-pressed={ghost} disabled={!onGhost} onClick={() => onGhost?.(!ghost)} />
      {/* not `disabled`, so it can be pressed to hear the reason */}
      <Tool label="Compare" aria-pressed={compare} aria-disabled={compareNote !== undefined} title={compareNote} className="[&>span]:text-[0.625rem] [&>span]:tracking-tight" onClick={onCompare} />
      {VIEWS.map(({ label, view }) => (
        <Tool key={view} label={label} hint=" view" className="max-lg:hidden" onClick={() => onView(view)} />
      ))}
      <ViewMenu onView={onView} />
    </div>
  );
}

/** One button for the four views, which open in a row beside it. */
function ViewMenu({ onView }: Pick<ToolColumnProps, "onView">) {
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: PointerEvent) => {
      if (!menu.current!.contains(e.target as Node)) setOpen(false);
    };
    // in the capture phase, because the 3D controls keep some presses to themselves
    window.addEventListener("pointerdown", onDown, true);
    return () => window.removeEventListener("pointerdown", onDown, true);
  }, [open]);

  /** The button that was pressed goes away, so the focus goes back to the one that stays. */
  const close = () => {
    setOpen(false);
    button.current!.focus({ preventScroll: true });
  };

  return (
    <div
      ref={menu}
      className="relative lg:hidden"
      onKeyDown={(e) => {
        if (e.key !== "Escape" || !open) return;
        e.stopPropagation(); // Esc also closes the part's card
        close();
      }}
      onBlur={(e) => {
        if (e.relatedTarget && !menu.current!.contains(e.relatedTarget)) setOpen(false);
      }}
    >
      <Tool ref={button} label="View" aria-expanded={open} onClick={() => setOpen(!open)} />
      {open && (
        <div role="group" aria-label="Turn the model" className="absolute top-0 left-full z-20 ml-0.5 flex gap-0.5">
          {VIEWS.map(({ label, view }) => (
            <Tool
              key={view}
              label={label}
              hint=" view"
              onClick={() => {
                onView(view);
                close();
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}

interface ToolProps extends React.ComponentProps<"button"> {
  label: string;
  /** the rest of the name, for screen readers */
  hint?: string;
  /** an icon above the label */
  children?: ReactNode;
}

function Tool({ label, hint, children, className = "", ...button }: ToolProps) {
  return (
    <button
      type="button"
      {...button}
      className={`grid size-11 place-content-center place-items-center rounded-sm bg-head text-[0.6875rem] leading-tight font-semibold text-fg hover:bg-field focus-visible:-outline-offset-2 disabled:cursor-default disabled:bg-head disabled:text-[#8a8a8a] aria-disabled:cursor-default aria-disabled:bg-head aria-disabled:text-[#8a8a8a] aria-expanded:bg-accent aria-expanded:outline-white aria-pressed:bg-accent aria-pressed:outline-white ${className}`}
    >
      {children}
      <span>
        {label}
        {hint && <span className="sr-only">{hint}</span>}
      </span>
    </button>
  );
}
