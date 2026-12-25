import type { Step } from "@/lib/lessons";
import { Shortcut } from "../LessonParts";
import { Icon } from "../ui";

interface StepScreenProps {
  step: Step;
  number: number;
  /** plays what the step changes once more; left out when there is nothing to see */
  onWatchAgain?(): void;
}

/** What to do now in Blender. */
export default function StepScreen({ step, number, onWatchAgain }: StepScreenProps) {
  return (
    <>
      <h1 className="sr-only">Step {number}</h1>
      <p className="text-lg leading-normal">{step.text}</p>
      <Shortcut keys={step.key} menu={step.menu} />
      {onWatchAgain && (
        <button type="button" onClick={onWatchAgain} className="mt-2 -ml-2 inline-flex min-h-11 items-center gap-2 rounded-sm px-2 font-semibold text-accent-text hover:bg-white/5">
          <Icon.Rotate width={18} height={18} aria-hidden />
          Watch again
        </button>
      )}
    </>
  );
}
