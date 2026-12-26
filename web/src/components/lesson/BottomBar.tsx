import Link from "next/link";
import type { MouseEvent, Ref } from "react";
import { isHeldKey } from "@/lib/flow";
import { Icon } from "../ui";

const FORWARD = "btn btn-primary min-h-12 flex-1";

interface BottomBarProps {
  ref: Ref<HTMLElement>;
  /** whether the text above goes on under the edge */
  more: boolean;
  first: boolean;
  last: boolean;
  /** the lesson after this one, for the last screen */
  nextId?: string;
  /** While a part is open: where closing it goes, such as "step 6". Then that is the only button. */
  closesTo?: string;
  onClose(): void;
  /** They get the click, whose time says whether it is the second tap of a double tap. */
  onBack(event: MouseEvent): void;
  onNext(event: MouseEvent): void;
  /** The way out of the lesson was pressed. Preventing the default keeps the learner here. */
  onLeave(event: MouseEvent): void;
}

/** Back and Next, always in the same place. The first screen only has Start, and the last one leads to the next lesson. */
export default function BottomBar({ ref, more, first, last, nextId, closesTo, onClose, onBack, onNext, onLeave }: BottomBarProps) {
  return (
    <nav
      ref={ref}
      aria-label="Lesson"
      // A held Enter presses nothing here after its first time.
      onKeyDown={(e) => {
        if (isHeldKey(e)) e.preventDefault();
      }}
      className="relative flex shrink-0 gap-2 border-t-2 border-gap bg-panel px-4 pt-2 pb-[max(0.5rem,env(safe-area-inset-bottom))]"
    >
      {more && (
        <span aria-hidden className="pointer-events-none absolute -top-4 right-1 grid size-7 place-items-center rounded-full bg-field text-fg">
          <Icon.Next width={16} height={16} className="rotate-90" />
        </span>
      )}
      {closesTo !== undefined ? (
        <button key="close" type="button" onClick={onClose} className={FORWARD}>
          Back to {closesTo}
        </button>
      ) : (
        <>
          {!first && (
            <button type="button" onClick={onBack} className="btn btn-ghost min-h-12 w-1/3">
              Back
            </button>
          )}
          {last ? (
            <Link data-forward href={nextId ? `/learn/${nextId}` : "/learn"} onClick={onLeave} className={FORWARD}>
              {nextId ? "Next lesson" : "All lessons"}
              {nextId && <Icon.Next width={18} height={18} aria-hidden />}
            </Link>
          ) : (
            <button data-forward type="button" onClick={onNext} className={FORWARD}>
              {first ? "Start" : "Next"}
              <Icon.Next width={18} height={18} aria-hidden />
            </button>
          )}
        </>
      )}
    </nav>
  );
}
