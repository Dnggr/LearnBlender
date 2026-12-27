import type { Mode } from "@/lib/frames";

const MODE_NAME: Record<Mode, string> = { object: "Object Mode", edit: "Edit Mode", paint: "Texture Paint", sculpt: "Sculpt Mode", draw: "Draw Mode", pose: "Pose Mode", weight: "Weight Paint", unity: "Unity" };

/** The mode on screen, in the words of Blender's own mode menu, or Unity. */
export default function ModeLabel({ mode }: { mode: Mode }) {
  return MODE_NAME[mode];
}
