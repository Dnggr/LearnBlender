import type { ReactNode } from "react";
import { rove } from "@/lib/rove";

const TABS = [
  { id: "steps", label: "Steps" },
  { id: "parts", label: "Parts" },
  { id: "check", label: "Check" },
] as const;
export type Tab = (typeof TABS)[number]["id"];

export const tabButtonId = (tab: Tab) => `tab-${tab}`;
const panelId = (tab: Tab) => `panel-${tab}`;

interface SidePanelProps {
  tab: Tab;
  onTab(tab: Tab): void;
  /** whether only the tabs show, on a sheet that peeks; what is in them can't be reached then */
  folded: boolean;
  /** What is in each tab. All of it stays in the page, so opened hints and the place read to are kept. */
  children: Record<Tab, ReactNode>;
}

/** Three tabs, each scrolling on its own: the side panel on a PC, and what the sheet holds on a phone. */
export default function SidePanel({ tab, onTab, folded, children }: SidePanelProps) {
  const onKeyDown = (e: React.KeyboardEvent) => {
    const to = rove(e.key, TABS.findIndex(({ id }) => id === tab), TABS.length, "row");
    if (to === null) return;
    e.preventDefault();
    onTab(TABS[to].id);
    document.getElementById(tabButtonId(TABS[to].id))!.focus();
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div role="tablist" aria-label="Lesson" onKeyDown={onKeyDown} className="grid shrink-0 grid-cols-3 gap-0.5 bg-head p-0.5">
        {TABS.map(({ id, label }) => (
          <button
            key={id}
            id={tabButtonId(id)}
            type="button"
            role="tab"
            aria-selected={id === tab}
            aria-controls={panelId(id)}
            tabIndex={id === tab ? 0 : -1}
            onClick={() => onTab(id)}
            className="h-11 rounded-sm text-sm font-semibold text-muted hover:bg-white/5 hover:text-fg focus-visible:-outline-offset-2 aria-selected:bg-accent aria-selected:text-white aria-selected:outline-white"
          >
            {label}
          </button>
        ))}
      </div>
      {TABS.map(({ id }) => (
        <div
          key={id}
          id={panelId(id)}
          role="tabpanel"
          aria-labelledby={tabButtonId(id)}
          tabIndex={0}
          hidden={id !== tab}
          inert={folded}
          className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 focus-visible:-outline-offset-2"
        >
          {/* Padding of its own, because padding on the panel would show on a sheet that is folded. */}
          <div className="pt-4 pb-8">{children[id]}</div>
        </div>
      ))}
    </div>
  );
}

/** Scrolls an element to the top of its tab, with a smooth movement unless it is a `jump`. */
export function scrollInPanel(el: HTMLElement, jump = false) {
  const panel = el.closest("[role=tabpanel]")!;
  const calm = jump || window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const top = panel.scrollTop + el.getBoundingClientRect().top - panel.getBoundingClientRect().top - 8;
  panel.scrollTo({ top, behavior: calm ? "instant" : "smooth" });
}

/** Whether all of an element shows in its tab. */
export function showsInPanel(el: HTMLElement): boolean {
  const [box, room] = [el, el.closest("[role=tabpanel]")!].map((part) => part.getBoundingClientRect());
  return box.top >= room.top && box.bottom <= room.bottom;
}
