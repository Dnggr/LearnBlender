"use client";

import { useEffect, useEffectEvent, useLayoutEffect, useRef, type ReactNode } from "react";
import { layPie, PIE_KEYS } from "@/lib/pie";

export interface PieItem {
  label: string;
  icon?: ReactNode;
  /** leave it out when it can't be done for this part */
  onChoose?(): void;
}

interface PieMenuProps {
  /** where the part is, in pixels from the picture's top left corner */
  at: { x: number; y: number };
  /** the part's name */
  label: string;
  /** top, right, bottom, left */
  items: PieItem[];
  /** Closes the menu and gives the focus back. Called before an item does its work. */
  onClose(): void;
}

const MARGIN = 4;

/** Four choices round a part, like Blender's pie menus: each arrow key goes to the choice on its side. */
export default function PieMenu({ at, label, items, onClose }: PieMenuProps) {
  const menu = useRef<HTMLDivElement>(null);
  const { x, y } = at;

  useLayoutEffect(() => {
    const root = menu.current!;
    const buttons = [...root.querySelectorAll("button")];
    const lay = () => {
      const sizes = buttons.map((button) => ({ width: button.offsetWidth, height: button.offsetHeight }));
      layPie({ x, y }, { width: root.clientWidth, height: root.clientHeight }, sizes, MARGIN).forEach((middle, i) => {
        buttons[i].style.transform = `translate(${middle.x}px, ${middle.y}px) translate(-50%, -50%)`;
      });
    };
    lay();
    const observer = new ResizeObserver(lay);
    observer.observe(root);
    return () => observer.disconnect();
  }, [x, y]);

  useEffect(() => menu.current!.querySelector<HTMLElement>("button:enabled")!.focus({ preventScroll: true }), []);

  const closeOutside = useEffectEvent((e: PointerEvent) => {
    const target = e.target as Element;
    if (target.closest("[role=menu]")) return;
    onClose();
    // The rest of this press would take the focus away again, unless it is on something that wants it.
    if (!target.closest("button, a, input, [tabindex]")) {
      const press = new AbortController();
      const { signal } = press;
      window.addEventListener("mousedown", (mouse) => mouse.preventDefault(), { signal, capture: true });
      for (const end of ["pointerup", "pointercancel"]) window.addEventListener(end, () => press.abort(), { signal, capture: true });
    }
  });
  useEffect(() => {
    const onDown = (e: PointerEvent) => closeOutside(e);
    // in the capture phase, because the 3D controls keep some presses to themselves
    window.addEventListener("pointerdown", onDown, true);
    return () => window.removeEventListener("pointerdown", onDown, true);
  }, []);

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape" || e.key === "Tab") {
      e.preventDefault();
      e.stopPropagation(); // Esc also closes the part's card
      onClose();
      return;
    }
    if (!Object.hasOwn(PIE_KEYS, e.key)) return;
    e.preventDefault();
    menu.current!.querySelectorAll("button")[PIE_KEYS[e.key]].focus({ preventScroll: true }); // does nothing on a disabled one
  };

  return (
    // Lets presses through to what is under it, and only its buttons are part of the menu then.
    <div
      ref={menu}
      role="menu"
      aria-label={label}
      onKeyDown={onKeyDown}
      onContextMenu={(e) => e.preventDefault()}
      className="pointer-events-none absolute inset-0 z-30"
    >
      <span
        aria-hidden
        style={{ transform: `translate(${x}px, ${y}px) translate(-50%, -50%)` }}
        className="absolute top-0 left-0 size-11 rounded-full border-2 border-white"
      />
      {items.map(({ label, icon, onChoose }) => (
        <button
          key={label}
          type="button"
          role="menuitem"
          tabIndex={-1}
          disabled={!onChoose}
          onPointerEnter={(e) => e.currentTarget.focus({ preventScroll: true })}
          onClick={() => {
            onClose();
            onChoose!();
          }}
          className="pointer-events-auto absolute top-0 left-0 flex h-11 items-center gap-1.5 rounded-sm bg-head px-3 text-sm whitespace-nowrap text-fg shadow-[0_0_0_1px_var(--gap)] select-none focus:bg-accent focus:text-white focus-visible:outline-white disabled:cursor-default disabled:text-[#8a8a8a]"
        >
          {icon}
          {label}
        </button>
      ))}
    </div>
  );
}
