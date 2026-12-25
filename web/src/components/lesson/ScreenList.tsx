"use client";

import { useEffect, useRef } from "react";
import { labelOf, placeOf, type Screen } from "@/lib/flow";
import { firstWords, type Lesson } from "@/lib/lessons";
import { Icon } from "../ui";

interface ScreenListProps {
  lesson: Lesson;
  screens: Screen[];
  /** the index of the screen on show */
  at: number;
  open: boolean;
  onChoose(index: number): void;
  onClose(): void;
}

/** Every screen of the lesson, to jump to. It fills a phone, and is a panel on a larger window. */
export default function ScreenList({ lesson, screens, at, open, onChoose, onClose }: ScreenListProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const current = useRef<HTMLButtonElement>(null);
  // The browser keeps the focus inside, and gives it back to the button that opened the list.
  useEffect(() => {
    if (!open) return dialog.current!.close();
    dialog.current!.showModal();
    current.current!.focus();
    current.current!.scrollIntoView({ block: "center" });
  }, [open]);

  return (
    <dialog
      ref={dialog}
      aria-label="Screens of this lesson"
      onClose={onClose}
      onClick={(e) => e.target === dialog.current && onClose()}
      onKeyDown={(e) => e.stopPropagation()} // Esc also closes an open part
      className="m-0 h-dvh max-h-none w-full max-w-none flex-col bg-panel text-fg backdrop:bg-gap/70 open:flex md:ml-auto md:w-96"
    >
      <div className="flex h-12 shrink-0 items-center justify-between bg-head pt-[env(safe-area-inset-top)] pr-2 pl-4 box-content">
        <h2 className="font-semibold">All screens</h2>
        <button type="button" onClick={onClose} aria-label="Close" className="grid size-11 place-items-center rounded-sm text-muted hover:text-fg focus-visible:-outline-offset-2">
          <Icon.Close aria-hidden />
        </button>
      </div>
      <ol className="min-h-0 flex-1 overflow-y-auto overscroll-contain p-2 pb-[max(0.5rem,env(safe-area-inset-bottom))]">
        {screens.map((screen, i) => {
          const now = i === at;
          return (
            <li key={placeOf(screen)}>
              <button
                ref={now ? current : undefined}
                type="button"
                aria-current={now ? "step" : undefined}
                onClick={() => onChoose(i)}
                className={`flex min-h-12 w-full items-baseline gap-3 rounded-sm px-3 py-3 text-left focus-visible:-outline-offset-2 ${now ? "bg-accent text-white focus-visible:outline-white" : "hover:bg-white/5"}`}
              >
                {screen.kind === "step" ? (
                  <>
                    <span className="shrink-0 font-semibold">Step {screen.number}</span>
                    <span className={`min-w-0 flex-1 truncate ${now ? "" : "text-muted"}`}>{firstWords(lesson.steps[screen.number - 1].text)}</span>
                  </>
                ) : (
                  <span className="font-semibold">{labelOf(screen, screens)}</span>
                )}
              </button>
            </li>
          );
        })}
      </ol>
    </dialog>
  );
}
