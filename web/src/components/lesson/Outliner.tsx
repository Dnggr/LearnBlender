import type { OutlinerRow } from "@/lib/lessons";
import { USED } from "@/lib/spoken";

/** The drawing in front of a name, on a square of 16. */
const KINDS: Record<OutlinerRow["kind"], React.ReactNode> = {
  scene: <path d="M2.5 5.5h11v8h-11zM2.5 5.5l2-3h11M6.5 2.5l-1 3M10.5 2.5l-1 3" />,
  collection: <path d="M2.5 6.5v7h11v-7M1.5 3h13v3.5h-13zM6 9.5h4" />,
  mesh: <path d="M8 2.5l5.5 10h-11z" />,
  camera: <path d="M2 5h8v7H2zM10 8l4-2.5v6L10 9z" />,
  light: <path d="M5.5 10.5a4 4 0 1 1 5 0v1.5h-5zM6.5 14.5h3" />,
  armature: <path d="M8 1.5l2.5 4L8 14.5 5.5 5.5zM5.5 5.5h5" />,
  empty: <path d="M8 2v12M2 8h12M4.5 11.5l7-7" />,
};
export const EYE = <path d="M1.5 8S4 3.8 8 3.8 14.5 8 14.5 8 12 12.2 8 12.2 1.5 8 1.5 8zM8 6.2a1.8 1.8 0 1 1 0 3.6 1.8 1.8 0 0 1 0-3.6z" />;
export const CLOSED_EYE = <path d="M1.5 7S4 10.8 8 10.8 14.5 7 14.5 7M3.5 9.5l-1.2 1.7M8 11v2.2M12.5 9.5l1.2 1.7" />;
const PHOTO = <path d="M1.5 5h3l1-1.5h5l1 1.5h3v7.5h-13zM8 6.2a2.3 2.3 0 1 1 0 4.6 2.3 2.3 0 0 1 0-4.6z" />;
const TICK = <path d="M4.5 8.2l2.3 2.3 4.7-5" />;

export function Mark({ children, className = "" }: { children?: React.ReactNode; className?: string }) {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" aria-hidden className={`shrink-0 ${className}`}>
      {children}
    </svg>
  );
}

/** What the learner uses in this step has a blue ring, as the control you are on has everywhere here. */
export const ring = (on: boolean) => (on ? "rounded-[3px] ring-2 ring-accent-text" : "");

/**
 * `hasMore`: something is under this line, `off`: it or what it is in is not shown in the 3D viewport,
 * and `unticked`: that is because of a tick that is gone. Then the eye and the camera do nothing, and Blender grays them.
 */
function Row({ row, hasMore, off, unticked }: { row: OutlinerRow; hasMore: boolean; off: boolean; unticked: boolean }) {
  const states = [row.kind, row.active ? "selected last" : row.selected && "selected", row.folded && "folded", row.hidden === "eye" && "eye closed", row.hidden === "tick" && "no tick", row.point && `its ${row.point} is ${USED}`];
  return (
    <li className={`flex h-6 items-center gap-1.5 pr-2 even:bg-white/[0.03] ${row.active ? "bg-white/[0.13]!" : row.selected ? "bg-white/10!" : ""}`} style={{ paddingLeft: `${0.5 + row.depth * 1.1}rem` }}>
      <span className={ring(row.point === "arrow")}>
        <Mark className={row.kind === "collection" && !row.folded ? "rotate-90" : ""}>{hasMore && <path d="M6 4.5L9.5 8 6 11.5" />}</Mark>
      </span>
      <span className={`flex min-w-0 items-center gap-1.5 px-0.5 ${ring(row.point === "name")} ${row.selected ? "text-select" : off ? "text-muted" : ""}`}>
        <Mark>{KINDS[row.kind]}</Mark>
        <span className="truncate">{row.name}</span>
      </span>
      <span className="sr-only">, {states.filter(Boolean).join(", ")}</span>
      {row.kind !== "scene" && (
        <span className="ml-auto flex shrink-0 gap-1.5 text-muted">
          {row.kind === "collection" && (
            <span className={ring(row.point === "tick")}>
              <Mark>
                <rect x="2.5" y="2.5" width="11" height="11" rx="2" />
                {row.hidden !== "tick" && TICK}
              </Mark>
            </span>
          )}
          <span className={`${ring(row.point === "eye")} ${unticked ? "opacity-40" : ""}`}>
            <Mark>{row.hidden === "eye" ? CLOSED_EYE : EYE}</Mark>
          </span>
          <Mark className={unticked ? "opacity-40" : ""}>{PHOTO}</Mark>
        </span>
      )}
    </li>
  );
}

/** Whether a line, or a collection it is in, is hidden in one of these ways. */
function isOff(rows: OutlinerRow[], index: number, ways: OutlinerRow["hidden"][]): boolean {
  if (rows[index].hidden && ways.includes(rows[index].hidden)) return true;
  for (let i = index - 1; i > 0; i--) if (rows[i].depth < rows[index].depth) return isOff(rows, i, ways);
  return false;
}

/** The list at the top right of the Blender window, as it is when the step is done. */
export default function Outliner({ rows }: { rows: OutlinerRow[] }) {
  return (
    <figure className="mt-4 overflow-hidden rounded-sm bg-card text-sm">
      <figcaption className="bg-head px-3 py-1 text-muted">Outliner</figcaption>
      <ul className="py-1">
        {rows.map((row, i) => (
          // Blender lists every object with a closed arrow, because its mesh or its light is under it.
          <Row key={row.name} row={row} hasMore={row.kind !== "scene" && (row.kind !== "collection" || row.folded === true || (rows[i + 1]?.depth ?? 0) > row.depth)} off={isOff(rows, i, ["eye", "tick"])} unticked={isOff(rows, i, ["tick"])} />
        ))}
      </ul>
    </figure>
  );
}
