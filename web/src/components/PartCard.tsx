import { useLayoutEffect, useRef } from "react";
import type { Hotspot } from "@/lib/lessons";
import { Shortcut } from "./LessonParts";
import { Icon } from "./ui";
import type { Player } from "./viewport/usePlayer";

interface PartCardProps {
  hotspot: Hotspot;
  number: number;
  /** 1-based; 0 when the part has no step, or belongs to the one the learner is on */
  stepNumber: number;
  /** plays the actions; its status decides which line is lit */
  player: Player;
  /**
   * `panel`: all of it, in the Parts tab. The others are drawn over the model: `floating` has the reason after the
   * actions folded, and `small` has only the action being shown.
   */
  size: "panel" | "floating" | "small";
  onGoToStep(stepId: string): void;
  onClose(): void;
}

/** How to make the selected part: what to do, then why. */
export default function PartCard({ hotspot, number, stepNumber, player, size, onGoToStep, onClose }: PartCardProps) {
  const { status, index } = player;
  const watched = hotspot.make !== undefined && status === "done";
  const floating = size !== "panel";
  const lit = status === "idle" || watched ? -1 : index;
  const close = useRef<HTMLButtonElement>(null);
  /** the control in the card that has the focus */
  const focused = useRef<HTMLElement | null>(null);
  // A control that had the focus may be gone in another state of the card. Then Close gets it, which is always there.
  useLayoutEffect(() => {
    if (!focused.current || focused.current.isConnected) return;
    focused.current = null;
    if (document.activeElement === document.body) close.current!.focus({ preventScroll: true });
  });

  const goToStep = hotspot.step && stepNumber > 0 && (
    <button type="button" onClick={() => onGoToStep(hotspot.step!)} className={`btn btn-primary mt-3 min-h-11 text-sm ${floating ? "px-3" : "px-5"}`}>
      Go to step {stepNumber}
    </button>
  );

  const how = <p className={`leading-relaxed ${hotspot.make ? "text-muted" : ""}`}>{hotspot.how}</p>;
  const shortcut = <Shortcut keys={hotspot.key} menu={hotspot.menu} />;

  return (
    <section
      aria-label="How to make this"
      onFocus={(e) => {
        focused.current = e.target;
      }}
      onBlur={() => {
        focused.current = null;
      }}
      className={`rounded-md bg-card ${floating ? "border border-gap px-3 text-sm" : "px-4 pt-3 pb-4 text-[0.95rem]"} ${size === "floating" ? "pb-3" : size === "small" ? "pb-2 low:flex low:items-center low:gap-2 low:px-2 low:py-1 low:text-xs" : ""}`}
    >
      <div className={`flex items-start gap-3 ${size === "floating" ? "sticky top-0 -mx-3 bg-card px-3" : ""} ${floating ? "pt-2 pb-1" : ""} ${size === "small" ? "low:contents" : ""}`}>
        <span aria-hidden className={`mt-1.5 grid size-8 shrink-0 place-items-center rounded-full bg-select font-bold text-black ${size === "small" ? "low:mt-0" : ""}`}>
          {number}
        </span>
        <div className={`min-w-0 flex-1 ${size === "small" ? "low:max-w-26 low:flex-none" : ""}`}>
          {!floating && <p className="text-sm text-muted">How to make this</p>}
          <h2 className={`leading-snug font-bold ${floating ? "mt-2 text-base" : "text-lg"} ${size === "small" ? "low:mt-0 low:text-sm" : ""}`}>{hotspot.label}</h2>
        </div>
        <button ref={close} type="button" onClick={onClose} aria-label="Close" className={`-mt-1 -mr-2 grid size-11 shrink-0 place-items-center rounded-sm text-muted hover:text-fg ${size === "small" ? "low:order-last low:mt-0" : ""}`}>
          <Icon.Close aria-hidden />
        </button>
      </div>
      {watched && (
        <div className={floating ? "mt-1" : "mt-3"}>
          <h3 className={`font-bold ${floating ? "" : "text-lg"}`}>Now do it in Blender</h3>
          <div className={`flex flex-wrap ${floating ? "gap-x-2" : "gap-x-3"}`}>
            <button type="button" onClick={player.replay} className={`btn btn-ghost mt-3 min-h-11 text-sm ${floating ? "px-3" : "px-5"}`}>
              {!floating && <Icon.Play width={16} height={16} aria-hidden />}
              Watch again
            </button>
            {goToStep}
          </div>
        </div>
      )}
      {size === "small" && (
        // The hint line says each action to screen readers, so this must not say it a second time.
        <p aria-live="off" aria-current className="-mx-1.5 flex gap-2.5 rounded-sm bg-accent px-1.5 py-1 text-white low:mx-0 low:min-w-0 low:flex-1 low:gap-1">
          <span className="w-5 shrink-0 text-center font-bold tabular-nums">{index + 1}</span>
          {hotspot.make![index].text}
        </p>
      )}
      {size !== "small" && hotspot.make && (
        <ol role="list" className={`-ml-2 grid leading-normal ${floating ? "mt-1" : "mt-3 gap-1"}`}>
          {hotspot.make.map(({ text }, i) => {
            const now = i === lit;
            // While the main action repeats, the others have all been shown.
            const seen = i < index || watched || (status === "repeating" && !now);
            return (
              <li
                key={i}
                aria-current={now || undefined}
                className={`flex gap-2.5 rounded-sm px-2 py-0.5 ${now ? "bg-accent text-white" : seen ? "text-muted" : ""}`}
              >
                <span className="grid h-6 w-5 shrink-0 place-items-center font-bold tabular-nums">
                  {seen ? <Icon.Check width={18} height={18} className="text-good" aria-hidden /> : i + 1}
                </span>
                {text}
              </li>
            );
          })}
        </ol>
      )}
      {size === "small" ? null : floating && hotspot.make ? (
        <>
          {!watched && goToStep}
          <details className="group -mb-2">
            <summary className="flex min-h-11 cursor-pointer items-center gap-1 font-semibold text-accent-text">
              <Icon.Next width={16} height={16} className="group-open:rotate-90" aria-hidden />
              Why it works
            </summary>
            <div className="pb-3">
              {how}
              {shortcut}
            </div>
          </details>
        </>
      ) : (
        <>
          <div className="mt-3">{how}</div>
          <div className="flex flex-wrap items-center justify-between gap-x-4">
            {shortcut}
            {!watched && goToStep}
          </div>
        </>
      )}
    </section>
  );
}
