import type { Mode } from "@/lib/frames";

const MODE_NAME: Record<Mode, string> = { object: "Object", edit: "Edit" };

/** The mode on screen, or both modes while a step is compared with one in another mode (`before`). */
export default function ModeLabel({ mode, before = mode }: { mode: Mode; before?: Mode }) {
  if (before === mode) return `${MODE_NAME[mode]} Mode`;
  return (
    <>
      {/* In full it runs under the button at the top right of a phone's picture. */}
      <span aria-hidden>{`${MODE_NAME[before]}, then ${MODE_NAME[mode]}`}</span>
      <span className="sr-only">{`${MODE_NAME[before]} Mode, then ${MODE_NAME[mode]} Mode`}</span>
    </>
  );
}
