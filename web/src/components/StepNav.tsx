import { Icon } from "./ui";

interface StepNavProps {
  /** the step the learner is on, 0-based; -1 for none */
  index: number;
  count: number;
  /** what the viewer shows, when that is not the learner's step */
  status?: string;
  onMove(index: number): void;
  /** brings the text of the current step into view */
  onRead(): void;
}

/**
 * Back and Next, and between them what the viewer shows. Tapping the current step there brings its text into view.
 * At either end the button is `aria-disabled` instead of `disabled`, so it keeps the focus that pressing it gave it.
 */
export default function StepNav({ index, count, status, onMove, onRead }: StepNavProps) {
  return (
    <nav aria-label="Steps" className="flex h-14 shrink-0 items-center justify-between gap-2 px-3">
      <button type="button" aria-disabled={index <= 0} onClick={() => index > 0 && onMove(index - 1)} className="btn btn-ghost min-h-11 w-24 shrink-0 gap-1 pr-2 text-sm beside:w-20">
        <Icon.Prev width={18} height={18} aria-hidden />
        Back
      </button>
      <div aria-live="polite" className="min-w-0 text-center text-sm font-semibold">
        {status ? (
          <>
            {status}
            {index >= 0 && <span className="block text-xs font-normal text-muted">Your place: step {index + 1}</span>}
          </>
        ) : (
          <button type="button" onClick={onRead} className="inline-flex min-h-11 items-center gap-1 rounded-sm px-2 hover:text-accent-text">
            Step {index + 1} of {count}
            <span className="sr-only">, go to its text</span>
            <Icon.Next width={16} height={16} className="rotate-90 text-accent-text" aria-hidden />
          </button>
        )}
      </div>
      <button type="button" aria-disabled={index === count - 1} onClick={() => index < count - 1 && onMove(index + 1)} className="btn btn-primary min-h-11 w-24 shrink-0 gap-1 pl-2 text-sm beside:w-20">
        Next
        <Icon.Next width={18} height={18} aria-hidden />
      </button>
    </nav>
  );
}
