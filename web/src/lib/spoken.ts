import type { PanelPicture, PanelRow, Step } from "./lessons";

// What a screen reader says where the page draws something. A sign that a voice skips, or names in its own way, is a word here.

/** What stands behind the name of something that has a blue ring in a picture. */
export const USED = "used in this step";

const SIGNS: Record<string, string> = { "+": "plus", "-": "minus", ".": "period", ",": "comma", "/": "slash" };

/** A number below 0 and an axis such as -Z: without its dash it is another number, and the other side. */
const signed = (text: string) => text.replace(/(^|[\s(])-(?=[\dXYZ])/g, "$1minus ");

/** One key cap: a voice says nothing at the dot of "Numpad ." and at the dash of "-0.4". */
export const keyInWords = (key: string) => key.replace(/(^|\s)([-+.,/])$/, (_, before: string, sign: string) => before + SIGNS[sign]).replace(/^-(?=\d)/, "minus ");

/** Keys as in `key` of a step: "Ctrl + A" are held together, and "Tab, 3" come one after the other. */
export const shortcutInWords = (keys: string) =>
  keys
    .split(", ")
    .map((together) => together.split(" + ").map(keyInWords).join(" + "))
    .join(", then ");

/** All that a step asks for, in one piece. */
export function stepInWords({ text, key, menu }: Pick<Step, "text" | "key" | "menu">): string {
  const lines = text.split("\n").map((line) => line.replace(/^- /, ""));
  const ways = [key && shortcutInWords(key), menu].filter(Boolean).join(", or ");
  return [...lines.map(signed), ways && `${ways}.`].filter(Boolean).join(" ");
}

/** The names that `point` has for the small parts of a row. */
const PARTS: Record<string, string> = {
  plus: "the plus",
  minus: "the minus",
  up: "the arrow up",
  down: "the arrow down",
  arrow: "its arrow",
  menu: "its small menu",
  cage: "the button On Cage",
  dot: "its dot",
  list: "the button of the list",
  shield: "the shield",
  name: "the name",
  users: "the number of users",
  New: "the button New",
};
const onOff = (on: boolean) => (on ? "on" : "off");

function contentOf(row: PanelRow): (string | false | undefined)[] {
  if (row.slots) return ["Material slots", ...row.slots.map(({ name }, i) => `${name || "empty slot"}${i === row.chosen ? ", selected" : ""}`)];
  if (row.layers) return ["Layers, from the top", ...row.layers.map(({ name, hidden }, i) => `${name}${i === row.chosen ? ", selected" : ""}${hidden ? ", hidden" : ""}`)];
  if (row.material !== undefined) return ["Material", row.material || "none, with a button New", row.users !== undefined && `${row.users} users`];
  if (row.texture !== undefined) return ["Texture", row.texture || "none, with a button New", row.users !== undefined && `${row.users} users`];
  if (row.header) return [`${row.list ? "List" : "Panel"} ${row.header}`, row.tick !== undefined && onOff(row.tick), row.closed && "folded"];
  if (row.button) return [`Button ${row.button}`];
  if (row.item) return [row.item, row.chosen ? "selected" : undefined];
  if (row.slot) return ["Slot", row.slot];
  if (row.action !== undefined) return ["Action", row.action || "none, with a button New", row.shield !== undefined && `Fake User ${onOff(row.shield)}`];
  if (row.plus && row.menu === undefined) return ["The plus of the list"];
  return [
    row.label,
    row.name,
    row.tick !== undefined && onOff(row.tick),
    row.warning && "with a warning sign",
    ...(row.buttons ?? []).map((name) => (row.on?.includes(name) ? `${name} is on` : name)),
    row.number,
    row.menu,
    row.is,
    row.typed,
    ...(row.xyz ?? []).map((number, i) => `${"XYZ"[i]} ${number}`),
    row.color && `color ${row.color}`,
    row.node,
    row.object ?? row.bone ?? row.group,
    (row.object === "" || row.bone === "" || row.group === "") && "empty",
    row.plus && "a plus and a minus",
  ];
}

export const EXPORT = "Right side of the export window";
export const BEFORE = "before this step";

/** The line above a panel. */
export const captionInWords = ({ tab, point, of, before }: PanelPicture) =>
  [tab === "Export FBX" ? EXPORT : tab !== "Inspector" && "Properties", tab === "Inspector" || tab === "Export FBX" ? tab : `tab ${tab}`, point && USED, of, before && BEFORE].filter(Boolean).join(", ");

/** The rows of a panel, one line each. The sign for more rows says nothing that the learner needs. */
export function panelInWords({ rows }: Pick<PanelPicture, "rows">): string[] {
  return rows
    .filter((row) => !row.more)
    .map((row) => {
      const [first, ...rest] = contentOf(row).filter(Boolean);
      const points = [row.point ?? []].flat();
      // A name in PARTS can be the name of a button too, such as "Name", but those begin with a capital.
      const used = points.map((point) => (point === true ? USED : `${PARTS[point] ?? (row.action !== undefined && point === "X" ? "the X" : point)} is ${USED}`));
      return signed(`${first}${rest.length > 0 ? `: ${rest.join(", ")}` : ""}${used.map((one) => `, ${one}`).join("")}`);
    });
}
