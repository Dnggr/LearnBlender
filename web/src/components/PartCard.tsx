import type { Hotspot } from "@/lib/lessons";
import { Shortcut } from "./LessonParts";
import { Icon } from "./ui";

interface PartCardProps {
  hotspot: Hotspot;
  number: number;
  /** 1-based; 0 when the part has no step */
  stepNumber: number;
  onGoToStep(stepId: string): void;
  onClose(): void;
}

/** How to make the selected part: what to do, then why. */
export default function PartCard({ hotspot, number, stepNumber, onGoToStep, onClose }: PartCardProps) {
  return (
    <section
      aria-label="How to make this"
      className="fade-up rounded-b-3xl border-b border-accent/50 bg-[#1a202d] px-5 pt-3 pb-5 md:mt-3 md:rounded-3xl md:border"
    >
      <div className="flex items-start gap-3">
        <span aria-hidden className="mt-1.5 grid size-8 shrink-0 place-items-center rounded-full bg-accent font-bold text-black">
          {number}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-sm text-muted">How to make this</p>
          <h2 className="text-lg leading-snug font-bold">{hotspot.label}</h2>
        </div>
        <button type="button" onClick={onClose} aria-label="Close" className="-mt-1 -mr-2 grid size-11 shrink-0 place-items-center rounded-full text-muted hover:text-fg">
          <Icon.Close aria-hidden />
        </button>
      </div>
      {hotspot.do && (
        <ol className="mt-3 grid list-decimal gap-1.5 pl-6 text-[0.95rem] leading-normal marker:font-bold marker:text-accent">
          {hotspot.do.map((line, i) => (
            <li key={i} className="pl-1">
              {line}
            </li>
          ))}
        </ol>
      )}
      <p className={`mt-3 text-[0.95rem] leading-relaxed ${hotspot.do ? "text-muted" : ""}`}>{hotspot.how}</p>
      <div className="flex flex-wrap items-center justify-between gap-x-4">
        <Shortcut keys={hotspot.key} menu={hotspot.menu} />
        {hotspot.step && (
          <button type="button" onClick={() => onGoToStep(hotspot.step!)} className="btn btn-primary mt-3 min-h-11 px-5 text-sm">
            Go to step {stepNumber}
          </button>
        )}
      </div>
    </section>
  );
}
