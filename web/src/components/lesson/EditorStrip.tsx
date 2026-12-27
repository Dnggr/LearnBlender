import type { Box } from "@/lib/nodes";

interface EditorStripProps {
  /** The part of the drawing that is seen: the same in every step of a lesson, so nothing jumps. */
  bounds: Box;
  /** what the picture shows, for someone who can't see it */
  words: string;
  /** keeps the room without a picture in it, so the model keeps its size */
  hidden?: boolean;
  children: React.ReactNode;
}

/** The room of a drawn editor under the 3D view: Blender's nodes, or Unity's Animator window. */
export default function EditorStrip({ bounds, words, hidden = false, children }: EditorStripProps) {
  // Two rows of nodes need more room, or their text gets too small to read.
  const room = bounds.height > 300 ? "max-h-[47vh]" : "max-h-[38vh]";
  return (
    <div className={`shrink-0 overflow-x-auto border-t border-gap bg-card ${hidden ? "invisible" : ""}`}>
      <svg viewBox={`${bounds.x} ${bounds.y} ${bounds.width} ${bounds.height}`} role="img" aria-label={words} className={`mx-auto block ${room} w-full min-w-[38rem] fill-fg`} fontSize="11.5" dominantBaseline="central">
        {/* A screen reader that goes into a picture would find all its words, in no order. */}
        <g aria-hidden>{children}</g>
      </svg>
    </div>
  );
}

/** The blue ring around what the learner uses in the step. */
export function Ring({ x, y, width, height }: Box) {
  return <rect x={x} y={y} width={width} height={height} rx="4" fill="none" className="stroke-accent-text" strokeWidth="2" />;
}
