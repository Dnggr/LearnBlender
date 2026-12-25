import type { Mode } from "@/lib/frames";

const MODE_NAME: Record<Mode, string> = { object: "Object", edit: "Edit" };

/** The mode on screen, in the words of Blender's own mode menu. */
export default function ModeLabel({ mode }: { mode: Mode }) {
  return `${MODE_NAME[mode]} Mode`;
}
