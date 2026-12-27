import type { PanelPicture, PanelRow } from "@/lib/lessons";
import { BEFORE, captionInWords, EXPORT, panelInWords } from "@/lib/spoken";
import { DOTS } from "./NodeStrip";
import { CLOSED_EYE, EYE } from "./Outliner";

/** The sign of a vertex group: some points, and one of them larger. */
const GROUP = <path d="M4 4h.01M8 4h.01M12 4h.01M4 8h.01M12 8h.01M4 12h.01M8 12h.01M12 12h.01M7.4 8a.6.6 0 1 0 1.2 0 .6.6 0 1 0-1.2 0" />;

const TABS: Record<Exclude<PanelPicture["tab"], "Data">, React.ReactNode> = {
  Modifiers: <path d="M13.6 4.6l-2.3 2.3-2.2-2.2 2.3-2.3a3.6 3.6 0 0 0-4.7 4.6L2.4 11.3a1.6 1.6 0 0 0 2.3 2.3L9 9.3a3.6 3.6 0 0 0 4.6-4.7z" />,
  Bone: <path d="M4.7 9.4l4.7-4.7a2 2 0 1 1 3.2-1.3 2 2 0 1 1-1.3 3.2l-4.7 4.7a2 2 0 1 1-3.2 1.3 2 2 0 1 1 1.3-3.2z" />,
  "Bone Constraints": <path d="M4.7 9.4l4.7-4.7a2 2 0 1 1 3.2-1.3 2 2 0 1 1-1.3 3.2l-4.7 4.7a2 2 0 1 1-3.2 1.3 2 2 0 1 1 1.3-3.2zM4.4 4.4l7.2 7.2M3.2 5.6l7.2 7.2M4.4 4.4L3.2 5.6M11.6 11.6l-1.2 1.2" />,
  Output: <path d="M4.5 6V2.5h7V6M4.5 11.5h-2V6h11v5.5h-2M4.5 9.5h7v4h-7z" />,
  Inspector: <path d="M8 2.2a5.8 5.8 0 1 1 0 11.6A5.8 5.8 0 0 1 8 2.2zM8 7.4v3.4M8 5v.4" />,
  // the back of a camera, with its screen and two buttons
  Render: <path d="M2 5h3.3l1-1.8h3.4l1 1.8H14v7.8H2zM4 7.2h5.6v3.6H4zM11.9 7.4v.1M11.9 10.3v.1" />,
  World: <path d="M8 2.2a5.8 5.8 0 1 1 0 11.6A5.8 5.8 0 0 1 8 2.2zM2.2 8h11.6M8 2.2c-3.4 3.4-3.4 8.2 0 11.6M8 2.2c3.4 3.4 3.4 8.2 0 11.6" />,
  // a ball of which one quarter is dark
  Material: <><path d="M8 2.2a5.8 5.8 0 1 1 0 11.6A5.8 5.8 0 0 1 8 2.2z" /><path d="M8 8V2.2A5.8 5.8 0 0 1 13.8 8zM8 8v5.8A5.8 5.8 0 0 1 2.2 8z" fill="currentColor" /></>,
  Object: <path d="M3.5 5v7.5H11V5zM3.5 5L6 2.8h6.5V10L11 12.5M11 5l1.5-2.2" />,
  // a small body on its way around a point
  Physics: <><path d="M8 2.4a5.6 5.6 0 1 1-5.4 4.1" /><path d="M8 6.4a1.6 1.6 0 1 1 0 3.2 1.6 1.6 0 0 1 0-3.2z" fill="currentColor" /><path d="M4 3.2a1.3 1.3 0 1 1 0 2.6 1.3 1.3 0 0 1 0-2.6z" /></>,
  // a cone, a ball and a light
  Scene: <path d="M5.6 3.4L2.4 12h6.4zM11 8.2a2.3 2.3 0 1 1 0 4.6 2.3 2.3 0 0 1 0-4.6zM11.6 2.6v2.6M10.3 3.9h2.6" />,
  // a checkerboard
  Texture: <><path d="M2.5 2.5h11v11h-11z" /><path d="M2.5 2.5h3.7v3.7H2.5zM9.8 2.5h3.7v3.7H9.8zM6.2 6.2h3.6v3.6H6.2zM2.5 9.8h3.7v3.7H2.5zM9.8 9.8h3.7v3.7H9.8z" fill="currentColor" stroke="none" /></>,
  "Export FBX": <path d="M3 8.5v5h9v-5M7.5 10.5V2.5M4.5 5.5l3-3 3 3" />,
};
/** The Data tab has another picture for each kind of object. */
const DATA: Record<NonNullable<PanelPicture["kind"]>, React.ReactNode> = {
  camera: <path d="M2.5 7h7.5v5.5H2.5zM10 9l3.5-2v5.5L10 10.8M4.3 7a1.7 1.7 0 1 1 .1 0M8 7a1.4 1.4 0 1 1 .1 0" />,
  light: <path d="M8 2.2a4 4 0 0 1 2.2 7.3v1.7H5.8V9.5A4 4 0 0 1 8 2.2zM6.3 13.6h3.4" />,
  armature: <path d="M8 4.6a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3zM3 6h10M8 6v4M8 10l-2.6 4.4M8 10l2.6 4.4" />,
  empty: <path d="M6 2v8.5h8M6 10.5L2.5 14" />,
  lattice: <path d="M4.6 2.4h9.6L11.4 13.6H1.8zM3.2 8h9.6M9.4 2.4L6.6 13.6" />,
  curve: <path d="M3.2 12.6C3.2 5.5 12.8 12 12.8 4.2M2.2 11.6h2v2h-2zM11.8 2.4h2v2h-2z" />,
  // an empty that shows a picture, as a reference picture does
  image: <path d="M2.5 3h11v10h-11zM2.5 11l3.2-3.6 2.6 2.8 1.9-1.7 3.3 3.2M10.4 5.8v.1" />,
  // a pencil line with a point at each end
  greasepencil: <path d="M2.4 11.6h2v2h-2zM4.4 12.6c4.6 0 5-2.6 2.2-3.6S5.4 3.6 9 4.4s1 4.8 3 4.2M11.6 2.4h2v2h-2z" />,
  mesh: <path d="M8 3.5L2.8 12.5h10.4zM8 2.2v2.6M1.6 12.5h2.6M11.8 12.5h2.6" />,
};
const OBJECT = <path d="M3 3h10v10H3z" />;
const DOWN = <path d="M4.5 6.5L8 10l3.5-3.5" />;
const RIGHT = <path d="M6 4.5L9.5 8 6 11.5" />;
const CAGE = <path d="M8 3.5L3.5 12h9zM8 2.2v2.6M2.2 12h2.6M11.2 12h2.6" strokeWidth="1.6" />;
// what a modifier is dragged by
const GRIP = <path d="M4 5.8h.01M8 5.8h.01M12 5.8h.01M4 10.2h.01M8 10.2h.01M12 10.2h.01" strokeWidth="2.2" strokeLinecap="round" />;
const CROSS = <path d="M4.5 4.5l7 7M11.5 4.5l-7 7" />;
const PLUS = <path d="M8 3.5v9M3.5 8h9" />;
const MINUS = <path d="M3.5 8h9" />;
const COPY = <path d="M2.8 2.8h7v7h-7zM6.2 12.8h6.6V6.2" />;
const WARNING = <path d="M8 2.8L14 13H2zM8 6.4v3M8 11.2v.2" />;
/** A diamond of a keyframe on its way. */
const ACTION = <path d="M2.5 12.5h11M8 2.5L11 6 8 9.5 5 6z" />;
const SHIELD = <path d="M8 2.2l5 1.7v4c0 3-2 4.8-5 6-3-1.2-5-3-5-6v-4z" />;

function Mark({ children }: { children: React.ReactNode }) {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" aria-hidden className="shrink-0">
      {children}
    </svg>
  );
}

/** What the learner uses in this step has a blue ring, as in the Outliner. */
const ring = (on: boolean) => (on ? "rounded-[3px] ring-2 ring-accent-text" : "");
const pointsAt = (row: PanelRow, what: true | string) => [row.point].flat().includes(what);
/** A ring in a row whose parts touch each other must be on top of its neighbors. */
const ringOnTop = (row: PanelRow, what: string) => (pointsAt(row, what) ? "relative z-1 ring-2 ring-accent-text" : "");

function Box({ on }: { on: boolean }) {
  return (
    <span className="grid size-4 shrink-0 place-items-center rounded-[3px] bg-field">
      {on && <Mark><path d="M3.5 8.2l3 3 6-6.4" strokeWidth="1.8" /></Mark>}
    </span>
  );
}

/** The top row of a panel. A modifier and a constraint have small buttons in it. */
function Header({ row, tools }: { row: PanelRow; tools: boolean }) {
  return (
    <div className={`flex h-6 items-center gap-1.5 px-2 ${row.inside ? "" : "font-semibold"}`}>
      {!row.list && (pointsAt(row, "arrow") ? <span className={ring(true)}><Mark>{row.closed ? RIGHT : DOWN}</Mark></span> : <Mark>{row.closed ? RIGHT : DOWN}</Mark>)}
      {row.tick === undefined ? (
        <span className={`truncate px-0.5 ${ring(pointsAt(row, true))}`}>{row.header}</span>
      ) : (
        <span className={`flex items-center gap-1.5 px-0.5 ${ring(pointsAt(row, true))}`}>
          <Box on={row.tick} />
          {row.header}
        </span>
      )}
      {tools && !row.inside && (
        <span className="ml-auto flex items-center gap-1.5 text-muted">
          {pointsAt(row, "cage") && <span className={`text-fg ${ring(true)}`}><Mark>{CAGE}</Mark></span>}
          …
          <span className={pointsAt(row, "menu") ? `text-fg ${ring(true)}` : ""}><Mark>{DOWN}</Mark></span>
          <Mark>{CROSS}</Mark>
          {pointsAt(row, "dots") && <span className={`text-fg ${ring(true)}`}><Mark>{GRIP}</Mark></span>}
        </span>
      )}
    </div>
  );
}

const ON = "bg-fg font-semibold text-bg";
const FIELD = "flex h-5 min-w-0 flex-1 items-center gap-1 rounded-[3px] bg-field px-1.5";

/** The right half of a row: what can be clicked or typed in. */
function Controls({ row }: { row: PanelRow }) {
  return (
    <>
      {row.tick !== undefined && <Box on={row.tick} />}
      {/* The numbers of a row that goes on in the next one stand under each other. */}
      {row.tick === undefined && row.number !== undefined && row.name && <span className="w-4 shrink-0" />}
      {row.name && <span className={row.number === undefined ? "" : "w-7 shrink-0 text-muted"}>{row.name}</span>}
      {row.warning && <span className="text-muted"><Mark>{WARNING}</Mark></span>}
      {row.buttons?.map((name) => {
        const on = row.on?.includes(name);
        return (
          <span key={name} className={`h-5 min-w-0 flex-auto truncate rounded-[3px] px-1 text-center ${row.stacked ? "leading-5" : ""} ${on ? ON : "bg-field"} ${ringOnTop(row, name)}`}>
            {name}
          </span>
        );
      })}
      {row.number !== undefined && <span className={`${FIELD} justify-center`}>{row.number}</span>}
      {row.menu !== undefined && <span className={`${FIELD} justify-between`}><span className="truncate">{row.menu}</span><Mark>{DOWN}</Mark></span>}
      {row.plus && <span className={ring(pointsAt(row, "plus"))}><Mark>{PLUS}</Mark></span>}
      {row.plus && <span className="text-muted"><Mark>{MINUS}</Mark></span>}
      {row.is !== undefined && <span className={`${FIELD} justify-between`}><span className="truncate">{row.is}</span><Mark>{DOWN}</Mark></span>}
      {row.typed !== undefined && <span className={FIELD}><span className="truncate">{row.typed}</span></span>}
      {row.xyz?.map((number, i) => (
        <span key={i} className="flex min-w-0 flex-1 items-center gap-1 first:pl-1">
          <span className="text-muted">{"XYZ"[i]}</span>
          <span className={FIELD}>{number}</span>
        </span>
      ))}
      {row.color !== undefined && <span className="h-5 min-w-0 flex-1 rounded-[3px]" style={{ background: row.color }} />}
      {row.node !== undefined && <span className={FIELD}><span className="truncate">{row.node}</span></span>}
      {row.object !== undefined && <span className={FIELD}><Mark>{OBJECT}</Mark><span className="truncate">{row.object}</span></span>}
      {row.bone !== undefined && <span className={FIELD}><Mark>{TABS.Bone}</Mark><span className="truncate">{row.bone}</span></span>}
      {row.group !== undefined && <span className={FIELD}><Mark>{GROUP}</Mark><span className="truncate">{row.group}</span></span>}
    </>
  );
}

const UP = <path d="M4.5 9.5L8 6l3.5 3.5" />;
const partRing = (on: boolean) => (on ? "relative z-1 rounded-[3px] ring-2 ring-accent-text" : "");

/** The material on a ball. An empty slot has only the sign for a material. */
function Ball({ color }: { color?: string }) {
  if (!color) return <span className="text-muted"><Mark>{TABS.Material}</Mark></span>;
  return <span className="mx-0.5 size-3 shrink-0 rounded-full" style={{ background: `radial-gradient(circle at 35% 30%, #fff6, transparent 45%), ${color}` }} />;
}

/** The slots of an object. Blender leaves room for 3, and for 5 when there are more than one. A longer list has a scroll bar. */
function Slots({ row }: { row: PanelRow }) {
  const slots = row.slots ?? [];
  const room = slots.length > 1 ? 5 : 3;
  // Slots are added at the end, so the list stands there as long as the chosen one is in sight.
  const first = Math.max(0, Math.min(Number(row.chosen), slots.length - room));
  return (
    <div className="flex gap-1.5 px-3 py-0.5">
      <div className="relative min-w-0 flex-1 rounded-[3px] bg-field p-0.5" style={{ height: room * 20 + 4 }}>
        {slots.length > room && <span className="absolute right-0.5 w-1 rounded-full bg-white/30" style={{ height: `${(room / slots.length) * 100 - 4}%`, top: `${(first / slots.length) * 100 + 2}%` }} />}
        {slots.map((slot, i) => (
          <div key={i} className={`${i < first || i >= first + room ? "hidden" : "flex"} h-5 items-center gap-1.5 rounded-[2px] px-1 ${i === row.chosen ? "bg-white/20 text-white" : ""}`}>
            <Ball color={slot.color} />
            {slot.name && <span className={`truncate px-0.5 ${partRing(pointsAt(row, slot.name))}`}>{slot.name}</span>}
          </div>
        ))}
      </div>
      <div className="flex flex-col gap-0.5 text-muted">
        <span className={pointsAt(row, "plus") ? `text-fg ${partRing(true)}` : ""}><Mark>{PLUS}</Mark></span>
        <span className={pointsAt(row, "minus") ? `text-fg ${partRing(true)}` : ""}><Mark>{MINUS}</Mark></span>
        <span><Mark>{DOWN}</Mark></span>
        {slots.length > 1 && <span><Mark>{UP}</Mark><Mark>{DOWN}</Mark></span>}
      </div>
    </div>
  );
}

/** The layers of a drawing: the upper ones lie in front. Behind each name, Blender has more signs than the eye. */
function Layers({ row }: { row: PanelRow }) {
  const button = (part: string, sign: React.ReactNode) => <span className={pointsAt(row, part) ? `text-fg ${partRing(true)}` : ""}><Mark>{sign}</Mark></span>;
  return (
    <div className="flex gap-1.5 px-3 py-0.5">
      <div className="min-w-0 flex-1 rounded-[3px] bg-field p-0.5" style={{ height: 104 }}>
        {row.layers?.map(({ name, hidden }, i) => (
          <div key={name} className={`flex h-5 items-center gap-1.5 rounded-[2px] px-1 ${i === row.chosen ? "bg-white/20 text-white" : hidden ? "text-muted" : ""}`}>
            <span className={`truncate px-0.5 ${partRing(pointsAt(row, name))}`}>{name}</span>
            <span className="ml-auto text-muted">…</span>
            <span className={partRing(pointsAt(row, `the eye of ${name}`))}><Mark>{hidden ? CLOSED_EYE : EYE}</Mark></span>
          </div>
        ))}
      </div>
      <div className="flex flex-col gap-0.5 text-muted">
        {button("plus", PLUS)}
        {button("minus", MINUS)}
        <span><Mark>{DOWN}</Mark></span>
        {button("up", UP)}
        {button("down", DOWN)}
      </div>
    </div>
  );
}

/** The material of the chosen slot, or the texture of a modifier: a button with a list, the name, how many use it, and small buttons. */
function Material({ row }: { row: PanelRow }) {
  const part = "flex h-5 shrink-0 items-center bg-field px-0.5";
  const name = row.material ?? row.texture;
  return (
    <div className="flex h-6 items-center gap-px px-3">
      <span className={`${part} rounded-l-[3px]`}><Mark>{row.material === undefined ? TABS.Texture : TABS.Material}</Mark><Mark>{DOWN}</Mark></span>
      {name ? (
        <>
          <span className={`${part} min-w-0 flex-1 px-1.5 ${partRing(pointsAt(row, "name"))}`}><span className="truncate">{name}</span></span>
          {row.users && <span className={`${part} px-2 ${partRing(pointsAt(row, "users"))}`}>{row.users}</span>}
          <span className={part}><Mark>{SHIELD}</Mark></span>
          <span className={part}><Mark>{COPY}</Mark></span>
          <span className={`${part} rounded-r-[3px]`}><Mark>{CROSS}</Mark></span>
        </>
      ) : (
        <span className={`${part} flex-1 justify-center gap-1 rounded-r-[3px] ${partRing(pointsAt(row, "New"))}`}><Mark>{PLUS}</Mark>New</span>
      )}
    </div>
  );
}

/** An action or its slot: a button that opens the list, the name, and small buttons. */
function ActionRow({ row }: { row: PanelRow }) {
  const name = row.slot ?? row.action;
  const part = "flex h-5 shrink-0 items-center px-0.5";
  return (
    <div className="flex h-6 items-center gap-px px-3">
      <span className={`${part} rounded-l-[3px] bg-field ${ringOnTop(row, "list")}`}>
        <Mark>{ACTION}</Mark>
        <Mark>{DOWN}</Mark>
      </span>
      {name ? (
        <span className={`flex h-5 min-w-0 flex-1 items-center gap-1 bg-field px-1.5 ${ringOnTop(row, "name")}`}>
          {row.slot && <Mark>{OBJECT}</Mark>}
          <span className="truncate">{name}</span>
        </span>
      ) : (
        <span className="flex h-5 flex-1 items-center justify-center gap-1 rounded-r-[3px] bg-field"><Mark>{PLUS}</Mark>New</span>
      )}
      {row.shield !== undefined && (
        <span className={`${part} ${row.shield ? ON : "bg-field"} ${ringOnTop(row, "shield")}`}>
          <Mark>{SHIELD}{row.shield && <path d="M5.8 7.8l1.7 1.7 3-3.2" />}</Mark>
        </span>
      )}
      {name && <span className={`${part} bg-field`}><Mark>{COPY}</Mark></span>}
      {name && <span className={`${part} rounded-r-[3px] bg-field ${ringOnTop(row, "X")}`}><Mark>{CROSS}</Mark></span>}
    </div>
  );
}

/** The dot of an input in a material has the color of what goes in. */
function Dot({ row }: { row: PanelRow }) {
  const color = row.label === "Surface" || row.label === "Volume" ? DOTS.shader : row.number === undefined ? DOTS.color : DOTS.value;
  return <span className={`grid size-4 shrink-0 place-items-center ${partRing(pointsAt(row, "dot"))}`}><span className="size-2 rounded-full" style={{ background: color }} /></span>;
}

function Row({ row, tools, unity, dots }: { row: PanelRow; tools: boolean; unity: boolean; dots: boolean }) {
  if (row.slots) return <Slots row={row} />;
  if (row.layers) return <Layers row={row} />;
  if (row.material !== undefined || row.texture !== undefined) return <Material row={row} />;
  if (row.more) return <div className="h-4 text-center leading-3 text-muted">…</div>;
  if (row.header) return <Header row={row} tools={tools} />;
  if (row.button) return <div className="px-3 py-0.5"><div className={`h-5 rounded-[3px] bg-field text-center ${ring(pointsAt(row, true))}`}>{row.button}</div></div>;
  if (row.item) {
    return (
      <div className={`mx-3 flex h-6 items-center px-1.5 ${row.chosen ? "bg-white/15" : "bg-white/[0.03]"}`}>
        <span className={`px-0.5 ${ring(pointsAt(row, true))}`}>{row.item}</span>
      </div>
    );
  }
  if (row.action !== undefined || row.slot) return <ActionRow row={row} />;
  if (row.plus && row.menu === undefined) {
    return (
      <div className="mr-3 flex h-6 items-center justify-end gap-2">
        <span className={ring(pointsAt(row, true))}><Mark>{PLUS}</Mark></span>
        <span className="text-muted"><Mark>{MINUS}</Mark></span>
      </div>
    );
  }
  // Blender has the labels at the right, beside the controls, and Unity at the left. A condition in Unity has none.
  const wide = dots && row.buttons && !row.label;
  const label = unity ? (row.xyz ? "w-[24%] pl-1" : row.label ? "w-[44%] pl-1" : "w-0") : row.plus ? "w-0" : "w-[36%] text-right";
  return (
    <div className={`flex gap-2 pr-3 ${wide ? "pl-3" : "pl-2"} ${row.stacked ? "py-0.5" : "h-6 items-center"}`}>
      {/* In the Material tab, buttons without a label take the whole row. */}
      {!wide && <span className={`shrink-0 truncate ${label}`}>{row.label}</span>}
      {dots && row.label && (row.number !== undefined || row.color !== undefined || row.node !== undefined) && <Dot row={row} />}
      <span className={`flex min-w-0 flex-1 items-center gap-0.5 ${row.tick === undefined ? "" : "gap-1.5"}`}>
        <span className={`flex min-w-0 ${row.stacked ? "flex-col gap-px" : `items-center ${row.buttons ? "gap-px" : "gap-1.5"}`} ${row.tick !== undefined && row.number === undefined ? "pr-1" : "flex-1"} ${ring(pointsAt(row, true))}`}>
          <Controls row={row} />
        </span>
      </span>
    </div>
  );
}

/** One tab of the Properties editor, at the bottom right of the Blender window, the right side of the export window, or Unity's Inspector, as it is when the step is done. */
export default function PropertiesPanel({ panel }: { panel: PanelPicture }) {
  const unity = panel.tab === "Inspector";
  const tools = panel.tab === "Modifiers" || panel.tab === "Bone Constraints";
  return (
    <figure className="relative mt-4 overflow-hidden rounded-sm bg-card text-sm">
      <figcaption>
        <span className="sr-only">{captionInWords(panel)}</span>
        <span aria-hidden className="flex items-center gap-2 bg-head px-3 py-1 text-muted">
          {panel.tab === "Export FBX" ? EXPORT : !unity && "Properties"}
          <span className={`flex items-center gap-1.5 px-1 text-fg ${ring(panel.point === true)}`}>
            <Mark>{panel.tab === "Data" ? DATA[panel.kind!] : TABS[panel.tab]}</Mark>
            {panel.tab}
          </span>
          {panel.of && <span className="truncate">{panel.of}</span>}
          {panel.before && <span className="ml-auto">{BEFORE}</span>}
        </span>
      </figcaption>
      <ul className="sr-only">
        {panelInWords(panel).map((line, i) => (
          <li key={i}>{line}</li>
        ))}
      </ul>
      {/* The drawing is for the eyes: read out, it is a heap of loose words. */}
      <div aria-hidden className="py-1">
        {panel.rows.map((row, i) => (
          <Row key={i} row={row} tools={tools} unity={unity} dots={panel.tab === "Material"} />
        ))}
      </div>
    </figure>
  );
}
