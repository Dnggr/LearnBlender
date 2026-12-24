import { Icon } from "./ui";

interface StepNavProps {
  /** 0-based; -1 when the viewer does not show a step */
  index: number;
  count: number;
  /** what the viewer shows when it is not a step */
  otherwise: string;
  onMove(index: number): void;
  /** brings the text of the current step into view */
  onRead(): void;
}

/** Back and Next, with the current step between them. Tapping the step brings its text into view. */
export default function StepNav({ index, count, otherwise, onMove, onRead }: StepNavProps) {
  return (
    <nav aria-label="Steps" className="flex h-14 items-center justify-between gap-2 border-t border-line px-3">
      <button type="button" disabled={index <= 0} onClick={() => onMove(index - 1)} className="btn btn-ghost min-h-11 w-24 shrink-0 gap-1 pr-2 text-sm">
        <Icon.Prev width={18} height={18} aria-hidden />
        Back
      </button>
      <div aria-live="polite" className="min-w-0 text-center text-sm font-semibold">
        {index < 0 ? (
          otherwise
        ) : (
          <button type="button" onClick={onRead} className="inline-flex min-h-11 items-center gap-1 rounded-xl px-2 hover:text-accent">
            Step {index + 1} of {count}
            <span className="sr-only">, go to its text</span>
            <Icon.Next width={16} height={16} className="rotate-90 text-accent" aria-hidden />
          </button>
        )}
      </div>
      <button type="button" disabled={index === count - 1} onClick={() => onMove(index + 1)} className="btn btn-primary min-h-11 w-24 shrink-0 gap-1 pl-2 text-sm">
        Next
        <Icon.Next width={18} height={18} aria-hidden />
      </button>
    </nav>
  );
}
