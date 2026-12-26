import type { Step } from "@/lib/lessons";
import { wholeIds } from "@/lib/wholeIds";
import { Shortcut } from "../LessonParts";
import { Icon } from "../ui";
import Outliner from "./Outliner";
import PropertiesPanel from "./PropertiesPanel";

interface StepScreenProps {
  step: Step;
  number: number;
  /** the address of the file the step needs, when it has one */
  downloadUrl?: string;
  /** plays what the step changes once more; left out when there is nothing to see */
  onWatchAgain?(): void;
}

/** What to do now in Blender. */
export default function StepScreen({ step, number, downloadUrl, onWatchAgain }: StepScreenProps) {
  return (
    <>
      <h1 className="sr-only">Step {number}</h1>
      <p className="text-lg leading-normal">{wholeIds(step.text)}</p>
      <Shortcut keys={step.key} menu={step.menu} />
      {step.outliner && <Outliner rows={step.outliner} />}
      {step.panel && <PropertiesPanel panel={step.panel} />}
      {downloadUrl && (
        <div className="mt-4">
          <a href={downloadUrl} download={step.download} className="btn btn-ghost min-h-11 px-5">
            <Icon.Download width={18} height={18} aria-hidden />
            Download {step.download}
          </a>
        </div>
      )}
      {onWatchAgain && (
        <button type="button" onClick={onWatchAgain} className="mt-2 -ml-2 inline-flex min-h-11 items-center gap-2 rounded-sm px-2 font-semibold text-accent-text hover:bg-white/5">
          <Icon.Rotate width={18} height={18} aria-hidden />
          Watch again
        </button>
      )}
    </>
  );
}
