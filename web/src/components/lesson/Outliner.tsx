import { useState } from "react";
import type { Hotspot } from "@/lib/lessons";
import { rove } from "@/lib/rove";
import { Icon } from "../ui";

export const partRowId = (hotspotId: string) => `part-${hotspotId}`;
const ROOT_ID = "part-of-all";
const labelId = (id: string) => `${id}-label`;

interface OutlinerProps {
  /** the name of the object the parts belong to */
  object: string;
  parts: Hotspot[];
  /** the number of each part, by its id */
  numbers: Record<string, number>;
  selectedId: string | null;
  /** opens a part to look at; for the part that is open it changes nothing */
  onChoose(part: Hotspot): void;
  /** opens a part and plays how it is made */
  onPlay(part: Hotspot): void;
}

/**
 * The parts of the model as Blender's Outliner lists them: the object, and under it its parts.
 * The tree is one Tab stop, and the play button of the row it is on is the next.
 */
export default function Outliner({ object, parts, numbers, selectedId, onChoose, onPlay }: OutlinerProps) {
  const ids = [ROOT_ID, ...parts.map((part) => partRowId(part.id))];
  /** the row the arrow keys are on; null until they are used */
  const [focused, setFocused] = useState<string | null>(null);
  const current = focused ?? (selectedId ? partRowId(selectedId) : ROOT_ID);

  const onKeyDown = (e: React.KeyboardEvent<HTMLElement>) => {
    const at = ids.indexOf(current);
    const sideways: Record<string, number> = { ArrowLeft: 0, ArrowRight: at === 0 ? 1 : at };
    const to = rove(e.key, at, ids.length, "list") ?? sideways[e.key];
    if (to !== undefined) {
      e.preventDefault();
      document.getElementById(ids[to])!.focus();
      return;
    }
    // On the play button these keys press that.
    const part = parts[at - 1];
    if (part && (e.key === "Enter" || e.key === " ") && (e.target as HTMLElement).role === "treeitem") {
      e.preventDefault();
      onChoose(part);
    }
  };

  return (
    <ul
      role="tree"
      aria-label="Parts of the model"
      onKeyDown={onKeyDown}
      onFocus={(e) => setFocused((e.target as HTMLElement).closest("[role=treeitem]")!.id)}
      onBlur={(e) => {
        // Coming back starts at the open part.
        if (!e.currentTarget.contains(e.relatedTarget)) setFocused(null);
      }}
      className="text-[0.95rem]"
    >
      <li
        id={ROOT_ID}
        role="treeitem"
        aria-level={1}
        aria-selected={false}
        aria-labelledby={labelId(ROOT_ID)}
        tabIndex={current === ROOT_ID ? 0 : -1}
        className="group/root focus-visible:shadow-none focus-visible:outline-none"
      >
        <div className="flex min-h-11 items-center gap-1.5 rounded-sm px-2 font-semibold group-focus-visible/root:outline-2 group-focus-visible/root:-outline-offset-2 group-focus-visible/root:outline-accent-text">
          <Icon.Next width={16} height={16} className="rotate-90 text-muted" aria-hidden />
          <span id={labelId(ROOT_ID)}>{object}</span>
        </div>
        <ul role="group">
          {parts.map((part) => {
            const id = partRowId(part.id);
            const selected = part.id === selectedId;
            return (
              <li
                key={part.id}
                id={id}
                role="treeitem"
                aria-level={2}
                aria-selected={selected}
                aria-labelledby={labelId(id)}
                tabIndex={current === id ? 0 : -1}
                className={`flex items-center rounded-sm focus-visible:-outline-offset-2 ${selected ? "bg-select font-semibold text-black focus-visible:outline-gap" : "hover:bg-white/5"}`}
              >
                <div onClick={() => onChoose(part)} className="flex min-h-11 min-w-0 flex-1 cursor-pointer items-center gap-2.5 py-1.5 pl-7">
                  <span
                    aria-hidden
                    className={`grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold ${selected ? "bg-black text-select" : "bg-fg text-bg"}`}
                  >
                    {numbers[part.id]}
                  </span>
                  <span id={labelId(id)}>{part.label}</span>
                </div>
                {part.make && (
                  <button
                    type="button"
                    tabIndex={current === id ? 0 : -1}
                    aria-label={`Play how it is made: ${part.label}`}
                    onClick={() => onPlay(part)}
                    className={`grid size-11 shrink-0 place-items-center rounded-sm focus-visible:-outline-offset-2 ${selected ? "hover:bg-black/15 focus-visible:outline-gap" : "text-muted hover:bg-field hover:text-fg"}`}
                  >
                    <Icon.Play width={16} height={16} aria-hidden />
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      </li>
    </ul>
  );
}
