import type { Step } from "@/lib/lessons";
import { Shortcut } from "../LessonParts";

export const stepButtonId = (stepId: string) => `show-${stepId}`;

interface StepListProps {
  steps: Step[];
  /** the step the learner is on */
  stepId: string | null;
  /** whether the viewer shows that step now */
  showing: boolean;
  onChoose(stepId: string): void;
}

/** What to do in Blender, step by step. The current step has a blue heading, and the others are dimmed. */
export default function StepList({ steps, stepId, showing, onChoose }: StepListProps) {
  return (
    <ol className="mt-3 grid gap-2">
      {steps.map((s, i) => {
        const active = s.id === stepId;
        return (
          <li key={s.id} aria-current={active ? "step" : undefined} className={`relative rounded-md bg-card p-3 ${active ? "" : "hover:bg-white/5"}`}>
            <h3 className={`inline-block rounded-sm text-sm font-semibold ${active ? "bg-accent px-2 py-0.5 text-white" : "py-0.5"}`}>Step {i + 1}</h3>
            <p className={`mt-1.5 text-[0.95rem] leading-normal ${stepId !== null && !active ? "text-muted" : ""}`}>{s.text}</p>
            <Shortcut keys={s.key} menu={s.menu} />
            {/* stretched over the whole step, so any tap on it counts */}
            <button
              id={stepButtonId(s.id)}
              type="button"
              aria-pressed={active && showing}
              onClick={() => onChoose(s.id)}
              className="mt-2.5 text-sm font-semibold text-accent-text after:absolute after:inset-0"
            >
              {active && showing ? `Showing step ${i + 1}` : `Show step ${i + 1} in 3D`}
            </button>
          </li>
        );
      })}
    </ol>
  );
}
