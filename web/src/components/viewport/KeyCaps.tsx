import type { Timeline } from "@/lib/timeline";

interface KeyCapsProps {
  timeline: Timeline;
  /** the action being shown */
  index: number;
}

/** The keys of the action being shown, as Blender video tutorials show them. The action before is still there, faded. */
export default function KeyCaps({ timeline, index }: KeyCapsProps) {
  return (
    // The hint line and the card say the same in words. One low row, so it stays clear of the model. In a very low
    // picture (over a full sheet) there is no room for that.
    <div aria-hidden className="tools-room pointer-events-none absolute inset-x-0 bottom-1.5 flex flex-wrap gap-x-1.5 gap-y-1 [@container_viewport_(height<8rem)]:hidden">
      {[index - 1, index].map((at) => {
        const keys = timeline.actions[at]?.keys ?? [];
        return keys.length > 0 ? (
          <p key={at} data-keys={at === index ? "now" : "before"} className={`flex gap-1 transition-opacity duration-200 ${at === index ? "" : "opacity-35"}`}>
            {keys.map((key, i) => (
              <kbd key={i} className="key-chip min-w-0 px-1.5 py-0.5 text-xs leading-5 lg:px-2.5 lg:text-sm">
                {key}
              </kbd>
            ))}
          </p>
        ) : null;
      })}
    </div>
  );
}
