import { useEffect, useRef } from "react";
import type { Hotspot } from "@/lib/lessons";
import { Shortcut } from "./LessonParts";
import { Icon } from "./ui";
import type { Player } from "./viewport/usePlayer";

interface PartCardProps {
  hotspot: Hotspot;
  number: number;
  /** 1-based; 0 when the part has no step */
  stepNumber: number;
  /** plays the actions; its status decides which line is lit */
  player: Player;
  /** Drawn over the model, so it is smaller: the reason after the actions is folded. The line that is lit stays in view. */
  floating?: boolean;
  onGoToStep(stepId: string): void;
  onClose(): void;
}

/** How to make the selected part: what to do, then why. */
export default function PartCard({ hotspot, number, stepNumber, player, floating = false, onGoToStep, onClose }: PartCardProps) {
  const { status, index } = player;
  const watched = hotspot.make !== undefined && status === "done";
  const card = useRef<HTMLElement>(null);
  const lit = status === "idle" || watched ? -1 : index;
  useEffect(() => {
    if (floating && lit >= 0) card.current!.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
  }, [floating, lit]);

  /** The button goes away, so the card gets the focus. */
  const watchAgain = () => {
    card.current!.focus({ preventScroll: true });
    player.replay();
  };

  const goToStep = hotspot.step && (
    <button type="button" onClick={() => onGoToStep(hotspot.step!)} className={`btn btn-primary mt-3 min-h-11 text-sm ${floating ? "px-3" : "px-5"}`}>
      Go to step {stepNumber}
    </button>
  );

  const how = <p className={`leading-relaxed ${hotspot.make ? "text-muted" : ""}`}>{hotspot.how}</p>;
  const shortcut = <Shortcut keys={hotspot.key} menu={hotspot.menu} />;

  return (
    <section ref={card} tabIndex={-1} aria-label="How to make this" className={`rounded-md bg-card focus-visible:-outline-offset-2 ${floating ? "px-3 pb-3 text-sm" : "px-4 pt-3 pb-4 text-[0.95rem]"}`}>
      <div className={`flex items-start gap-3 ${floating ? "sticky top-0 -mx-3 bg-card px-3 pt-2 pb-1" : ""}`}>
        <span aria-hidden className="mt-1.5 grid size-8 shrink-0 place-items-center rounded-full bg-select font-bold text-black">
          {number}
        </span>
        <div className="min-w-0 flex-1">
          {!floating && <p className="text-sm text-muted">How to make this</p>}
          <h2 className={`leading-snug font-bold ${floating ? "mt-2 text-base" : "text-lg"}`}>{hotspot.label}</h2>
        </div>
        <button type="button" onClick={onClose} aria-label="Close" className="-mt-1 -mr-2 grid size-11 shrink-0 place-items-center rounded-sm text-muted hover:text-fg">
          <Icon.Close aria-hidden />
        </button>
      </div>
      {watched && (
        <div className={floating ? "mt-1" : "mt-3"}>
          <h3 className={`font-bold ${floating ? "" : "text-lg"}`}>Now do it in Blender</h3>
          <div className={`flex flex-wrap ${floating ? "gap-x-2" : "gap-x-3"}`}>
            <button type="button" onClick={watchAgain} className={`btn btn-ghost mt-3 min-h-11 text-sm ${floating ? "px-3" : "px-5"}`}>
              {!floating && <Icon.Play width={16} height={16} aria-hidden />}
              Watch again
            </button>
            {goToStep}
          </div>
        </div>
      )}
      {hotspot.make && (
        <ol role="list" className={`-ml-2 grid leading-normal ${floating ? "mt-1" : "mt-3 gap-1"}`}>
          {hotspot.make.map(({ text }, i) => {
            const now = i === lit;
            // While the main action repeats, the others have all been shown.
            const seen = i < index || watched || (status === "repeating" && !now);
            return (
              <li
                key={i}
                aria-current={now || undefined}
                className={`flex gap-2.5 rounded-sm px-2 py-0.5 ${floating ? "scroll-mt-16" : ""} ${now ? "bg-accent text-white" : seen ? "text-muted" : ""}`}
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
      {floating && hotspot.make ? (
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
