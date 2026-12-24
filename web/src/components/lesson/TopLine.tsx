import Link from "next/link";
import { Icon } from "../ui";

interface TopLineProps {
  /** the screen on show, such as "Step 5 of 8" */
  label: string;
  /** how far the lesson is, 0 to 1 */
  progress: number;
  /** opens the list of screens */
  onOpenList(): void;
}

/** The one bar at the top of a lesson: the way out, where the learner is, and how far that is. */
export default function TopLine({ label, progress, onOpenList }: TopLineProps) {
  return (
    <header className="shrink-0 bg-head pt-[env(safe-area-inset-top)]">
      <div className="flex h-12 items-center justify-between gap-2 px-2 whitespace-nowrap">
        <Link href="/learn" className="inline-flex min-h-11 items-center gap-1.5 rounded-sm px-2 text-muted hover:text-fg focus-visible:-outline-offset-2">
          <Icon.Back width={18} height={18} aria-hidden />
          Lessons
        </Link>
        <button type="button" aria-haspopup="dialog" onClick={onOpenList} className="inline-flex min-h-11 items-center gap-1.5 rounded-sm px-2 font-semibold hover:bg-white/5 focus-visible:-outline-offset-2">
          {label}
          <span className="sr-only">, show all screens</span>
          <Icon.Next width={16} height={16} className="rotate-90 text-muted" aria-hidden />
        </button>
      </div>
      {/* The label says the same in words. */}
      <div aria-hidden className="h-1 bg-gap">
        <div className="h-full bg-accent transition-[width] duration-300" style={{ width: `${progress * 100}%` }} />
      </div>
    </header>
  );
}
