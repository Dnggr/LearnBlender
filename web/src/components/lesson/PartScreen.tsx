import { useEffect, useLayoutEffect, useRef } from "react";
import type { Hotspot } from "@/lib/lessons";
import type { Timeline } from "@/lib/timeline";
import { Keys, Shortcut } from "../LessonParts";
import { Icon } from "../ui";
import ScrubBar from "../viewport/ScrubBar";
import type { Player } from "../viewport/usePlayer";

interface PartScreenProps {
  hotspot: Hotspot;
  number: number;
  /** its animation, or null for a part that is not made */
  timeline: Timeline | null;
  player: Player;
  /** for less motion: the bar goes from action to action */
  calm: boolean;
  /** 1-based; 0 when the part has no step, or belongs to the one the learner is on */
  stepNumber: number;
  onGoToStep(stepId: string): void;
  onClose(): void;
}

/** The part the learner tapped, in place of the step's text: the action that plays now, and at the end why it works. */
export default function PartScreen({ hotspot, number, timeline, player, calm, stepNumber, onGoToStep, onClose }: PartScreenProps) {
  const ended = timeline === null || player.status === "done";
  const action = timeline?.actions[player.index];
  const actionText = useRef<HTMLDivElement>(null);
  // With large text on a small phone it would start under the edge.
  useEffect(() => {
    actionText.current?.scrollIntoView({ block: "nearest" });
  }, [player.index]);
  const controls = useRef<HTMLDivElement>(null);
  /** the control in the part's text that has the focus */
  const focused = useRef<HTMLElement | null>(null);
  // The bar and Watch again take each other's place. The one that comes gets the focus of the one that goes.
  useLayoutEffect(() => {
    if (!focused.current || focused.current.isConnected) return;
    focused.current = null;
    if (document.activeElement === document.body) controls.current!.querySelector("button")!.focus({ preventScroll: true });
  });

  return (
    <div
      onFocus={(e) => {
        focused.current = e.target;
      }}
      onBlur={() => {
        focused.current = null;
      }}
    >
      <div className="flex items-start gap-3">
        <span aria-hidden className="mt-1.5 grid size-8 shrink-0 place-items-center rounded-full bg-select font-bold text-black">
          {number}
        </span>
        <h1 className="mt-2 min-w-0 flex-1 text-lg leading-snug font-bold">{hotspot.label}</h1>
        <button type="button" onClick={onClose} aria-label="Close" className="-mr-3 grid size-11 shrink-0 place-items-center rounded-sm text-muted hover:text-fg focus-visible:-outline-offset-2">
          <Icon.Close aria-hidden />
        </button>
      </div>
      <div ref={controls} className="mt-1 flex flex-wrap gap-2 empty:hidden">
        {timeline && !ended && <ScrubBar timeline={timeline} player={player} calm={calm} />}
        {timeline && ended && (
          <button type="button" onClick={player.replay} className="btn btn-ghost min-h-11 px-4">
            <Icon.Rotate width={18} height={18} aria-hidden />
            Watch again
          </button>
        )}
        {ended && hotspot.step && stepNumber > 0 && (
          <button type="button" onClick={() => onGoToStep(hotspot.step!)} className="btn btn-ghost min-h-11 px-4">
            Go to step {stepNumber}
          </button>
        )}
      </div>
      {action && (
        <div ref={actionText} className="mt-2">
          <p className="text-sm text-muted tabular-nums">
            {player.index + 1} of {timeline.actions.length}
          </p>
          <p className="mt-0.5 text-lg leading-normal">{action.text}</p>
          <Keys keys={action.keys} />
        </div>
      )}
      {ended && (
        <div className={timeline ? "mt-5" : "mt-2"}>
          {timeline && <h2 className="font-semibold">Why it works</h2>}
          <p className={timeline ? "mt-1 leading-relaxed text-muted" : "text-lg leading-normal"}>{hotspot.how}</p>
          <Shortcut keys={hotspot.key} menu={hotspot.menu} />
        </div>
      )}
    </div>
  );
}
