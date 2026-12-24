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
  onGoToStep(stepId: string): void;
  onClose(): void;
}

/** How to make the selected part: what to do, then why. */
export default function PartCard({ hotspot, number, stepNumber, player, onGoToStep, onClose }: PartCardProps) {
  const { status, index } = player;
  const watched = hotspot.make !== undefined && status === "done";
  const goToStep = hotspot.step && (
    <button type="button" onClick={() => onGoToStep(hotspot.step!)} className="btn btn-primary mt-3 min-h-11 px-5 text-sm">
      Go to step {stepNumber}
    </button>
  );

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
      {watched && (
        <div className="mt-3">
          <h3 className="text-lg font-bold">Now do it in Blender</h3>
          <div className="flex flex-wrap gap-x-3">
            <button type="button" onClick={player.replay} className="btn btn-ghost mt-3 min-h-11 px-5 text-sm">
              <Icon.Play width={16} height={16} aria-hidden />
              Watch again
            </button>
            {goToStep}
          </div>
        </div>
      )}
      {hotspot.make && (
        <ol role="list" className="mt-3 -ml-2 grid gap-1 text-[0.95rem] leading-normal">
          {hotspot.make.map(({ text }, i) => {
            const now = i === index && status !== "idle" && !watched;
            // While the main action repeats, the others have all been shown.
            const seen = i < index || watched || (status === "repeating" && !now);
            return (
              <li
                key={i}
                aria-current={now || undefined}
                className={`flex gap-2.5 rounded-[4px] px-2 py-0.5 ${now ? "bg-[#4772b3] text-white" : seen ? "text-muted" : ""}`}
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
      <p className={`mt-3 text-[0.95rem] leading-relaxed ${hotspot.make ? "text-muted" : ""}`}>{hotspot.how}</p>
      <div className="flex flex-wrap items-center justify-between gap-x-4">
        <Shortcut keys={hotspot.key} menu={hotspot.menu} />
        {!watched && goToStep}
      </div>
    </section>
  );
}
