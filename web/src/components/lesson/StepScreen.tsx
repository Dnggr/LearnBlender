import type { Step } from "@/lib/lessons";
import { Shortcut } from "../LessonParts";
import { Icon } from "../ui";
import DownloadButton from "./DownloadButton";
import Outliner from "./Outliner";
import Prose from "./Prose";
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
      <Prose text={step.text} />
      <Shortcut keys={step.key} menu={step.menu} />
      {step.outliner && <Outliner rows={step.outliner} />}
      {step.panel && <PropertiesPanel panel={step.panel} />}
      {downloadUrl && step.download && (
        <div className="mt-4">
          <DownloadButton url={downloadUrl} file={step.download} />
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
