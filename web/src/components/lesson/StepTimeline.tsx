import { firstWords, type Step } from "@/lib/lessons";
import { Icon } from "../ui";

interface StepTimelineProps {
  steps: Step[];
  /** the step the learner is on, 0-based; -1 for none */
  index: number;
  /** whether the learner is at the finished model instead of a step */
  finished: boolean;
  /** what the viewer shows, when that is not the learner's step */
  status?: string;
  onMove(index: number): void;
  onShowFinished(): void;
}

/** The steps as keyframes on Blender's timeline, with a flag at the end for the finished model. */
export default function StepTimeline({ steps, index, finished, status, onMove, onShowFinished }: StepTimelineProps) {
  const count = steps.length;
  return (
    <nav aria-label="Steps" className="flex shrink-0 items-end gap-3 border-t-2 border-gap bg-panel px-3 pt-1.5 pb-2">
      <button type="button" aria-disabled={index <= 0} onClick={() => index > 0 && onMove(index - 1)} className="btn btn-ghost min-h-11 w-20 shrink-0 gap-1 pr-2 text-sm">
        <Icon.Prev width={18} height={18} aria-hidden />
        Back
      </button>
      <div className="min-w-0 flex-1">
        <p aria-live="polite" className="flex h-5 justify-between gap-3 px-1 text-xs whitespace-nowrap">
          <span className="font-semibold">{status ?? `Step ${index + 1} of ${count}`}</span>
          {status && index >= 0 && <span className="text-muted">Your place: step {index + 1}</span>}
        </p>
        <div className="relative">
          <div aria-hidden className="absolute inset-x-0 bottom-0 h-6 rounded-sm bg-gap" />
          <ol className="relative flex">
            {steps.map((step, i) => {
              const now = i === index;
              return (
                <li key={step.id} className="min-w-11 flex-1">
                  <button
                    type="button"
                    aria-label={`Step ${i + 1}`}
                    aria-current={now ? "step" : undefined}
                    aria-describedby={`tip-${step.id}`}
                    onClick={() => onMove(i)}
                    className="group relative flex h-11 w-full flex-col items-center rounded-sm text-xs font-semibold tabular-nums focus-visible:-outline-offset-2"
                  >
                    {/* As on Blender's timeline: the number in a blue box, and a line from it down to the bar. */}
                    {now && <span className="absolute top-2 bottom-0 w-0.5 bg-accent" />}
                    <span className={`relative grid h-[1.125rem] min-w-6 place-items-center rounded-[3px] ${now ? "bg-accent text-white" : "text-muted group-hover:text-fg"}`}>{i + 1}</span>
                    <span className="grid flex-1 place-items-center pt-0.5">
                      <span className={`size-2.5 rotate-45 rounded-[1px] ${now ? "relative bg-accent outline-2 outline-gap" : "bg-muted group-hover:bg-fg"}`} />
                    </span>
                    <span
                      id={`tip-${step.id}`}
                      role="tooltip"
                      className="pointer-events-none invisible absolute bottom-full z-20 mb-1 rounded-sm bg-gap px-2.5 py-1.5 font-normal whitespace-nowrap text-fg group-hover:visible group-focus-visible:visible"
                    >
                      {firstWords(step.text)}
                    </span>
                  </button>
                </li>
              );
            })}
            <li className="min-w-11 flex-1">
              <button
                type="button"
                aria-label="Finished model"
                aria-pressed={finished}
                title="See the finished model"
                onClick={onShowFinished}
                className="group flex h-11 w-full items-end justify-center rounded-sm pb-0.5 focus-visible:-outline-offset-2"
              >
                <span className={`grid h-5 w-7 place-items-center rounded-[3px] ${finished ? "bg-accent text-white" : "text-muted group-hover:text-fg"}`}>
                  <Icon.Flag width={16} height={16} aria-hidden />
                </span>
              </button>
            </li>
          </ol>
        </div>
      </div>
      <button type="button" aria-disabled={index === count - 1} onClick={() => index < count - 1 && onMove(index + 1)} className="btn btn-primary min-h-11 w-20 shrink-0 gap-1 pl-2 text-sm">
        Next
        <Icon.Next width={18} height={18} aria-hidden />
      </button>
    </nav>
  );
}
