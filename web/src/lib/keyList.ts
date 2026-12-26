import { matches } from "./search";

/** One key of the Keys page. `keys` is written as in a lesson: "Ctrl + A" together, "G, Z" one after the other. */
export interface KeyRow {
  keys: string;
  does: string;
  /** the number of the lesson that teaches it, such as "2-05" */
  lesson: string;
  /** what Blender and its manual call it, where `does` says it in other words. Only the search uses this */
  also?: string;
}

export interface KeyGroup {
  id: string;
  name: string;
  /** where the mouse must be, or the mode that Blender must be in */
  where: string;
  rows: KeyRow[];
}

const row = (keys: string, does: string, lesson: string, also?: string): KeyRow => ({ keys, does, lesson, also });

/** The keys that come back again and again, written by hand. A test proves that the lesson beside each one teaches it. */
export const KEY_GROUPS: KeyGroup[] = [
  {
    id: "look",
    name: "Look around",
    where: "Mouse over the 3D viewport.",
    rows: [
      row("Middle Mouse", "Hold it and drag to turn the view", "1-01", "orbit rotate view"),
      row("Shift + Middle Mouse", "Hold both and drag to slide the view", "1-01", "pan view"),
      row("Mouse Wheel", "Zoom in and out", "1-01"),
      row("Numpad .", "Go to what is selected", "1-01", "frame selected focus"),
      row("Home", "Show everything", "1-01", "frame all"),
      row("Numpad 1", "Look from the front", "1-01"),
      row("Numpad 3", "Look from the right", "1-01"),
      row("Numpad 7", "Look from the top", "1-01"),
      row("Ctrl + Numpad 7", "Look from below", "2-03"),
      row("N", "Open or close the sidebar, where the Blearn tab is", "1-01"),
      row("Z", "Choose how the view is shaded, such as Material Preview", "3-01"),
      row("Alt + Z", "X-ray: see and select through the model", "5-06", "xray"),
    ],
  },
  {
    id: "always",
    name: "Always useful",
    where: "In every mode.",
    rows: [
      row("Ctrl + Z", "Take back the last thing you did", "1-02", "undo"),
      row("Shift + Ctrl + Z", "Went back too far? Go forward again", "1-02", "redo"),
      row("Esc", "Stop the move, turn or resize you are in", "1-02", "cancel"),
      row("F9", "Change the numbers of the last thing you did", "2-06", "adjust last operation"),
      row("Ctrl + S", "Save the file", "1-05"),
      row("Shift + Ctrl + S", "Save under a new name", "1-05"),
      row("Ctrl + Alt + S", "Save a new version with the next number", "1-05"),
      row("Tab", "Go into Edit Mode and out of it", "2-01"),
      row("Ctrl + Tab", "Open the menu with all modes", "5-01", "mode pie"),
    ],
  },
  {
    id: "select",
    name: "Select",
    where: "Mouse over the 3D viewport.",
    rows: [
      row("Left Click", "Select one thing", "1-01"),
      row("Shift + Left Click", "Add one more to the selection", "1-04", "extend"),
      row("A", "Select everything", "2-02"),
      row("Alt + A", "Select nothing", "2-02", "deselect"),
      row("1", "Edit Mode: select points", "2-01", "vertex vertices vertex select"),
      row("2", "Edit Mode: select edges", "2-01", "edge select"),
      row("3", "Edit Mode: select faces", "2-01", "face select"),
      row("Ctrl + Left Click", "Edit Mode: select all on the way to there", "9-04", "shortest path"),
      row("Alt + Left Click", "Edit Mode: select a whole loop", "2-02"),
      row("L", "Edit Mode: select the whole part under the mouse", "2-02", "linked"),
    ],
  },
  {
    id: "move",
    name: "Move, turn and resize",
    where: "Something is selected. A click or Enter ends it.",
    rows: [
      row("G", "Move", "1-02", "grab"),
      row("R", "Turn", "1-02", "rotate"),
      row("S", "Resize", "1-02", "scale"),
      row("G, Z", "Move straight up or down only. X and Y work too, and so do R and S", "5-03", "axis"),
      row("G, G", "Edit Mode: slide along the surface", "5-04", "edge slide vertex slide"),
      row("Ctrl + A", "Apply: make the size you see the real size", "1-02"),
      row("Shift + S", "Send the 3D Cursor or the selection somewhere", "8-01"),
      row("Alt + G", "Go back to the middle of the world", "9-07", "clear location reset"),
    ],
  },
  {
    id: "objects",
    name: "Objects",
    where: "Object Mode.",
    rows: [
      row("Shift + A", "Add something new", "1-03"),
      row("Shift + D", "Make a copy", "1-03", "duplicate"),
      row("Alt + D", "Make a linked copy: change one, and all change", "9-01", "duplicate linked instance"),
      row("X", "Delete", "1-03", "remove"),
      row("F2", "Give it a name", "1-03", "rename"),
      row("M", "Move it into a collection", "1-04"),
      row("H", "Hide it", "3-07"),
      row("Alt + H", "Show everything that is hidden", "3-07", "unhide reveal"),
      row("Ctrl + J", "Join all selected objects into one", "5-02"),
      row("Ctrl + P", "Hang the selected objects on the last one selected", "6-01", "parent"),
      row("Shift + C", "Put the 3D Cursor back in the middle of the world", "1-03"),
    ],
  },
  {
    id: "model",
    name: "Modeling",
    where: "Edit Mode.",
    rows: [
      row("E", "Extrude: pull new faces out", "2-03"),
      row("I", "Inset: a smaller face inside the face", "2-04"),
      row("Ctrl + R", "Loop cut: a new line around the model", "2-05"),
      row("Ctrl + B", "Bevel: around the selected edges", "2-06"),
      row("J", "Connect two points through a face", "2-10"),
      row("Ctrl + T", "Cut the selected faces into triangles", "9-02", "triangulate"),
      row("O", "Proportional editing on or off: the neighbors come along", "9-04"),
      row("V", "Curve: choose the kind of handle", "9-03"),
      row("Shift + N", "Turn all faces to the outside", "2-10", "recalculate normals outside"),
      row("Ctrl + E", "The edge menu, with Mark Seam", "3-03"),
      row("U", "Unwrap: lay the faces flat for a picture", "3-03"),
    ],
  },
  {
    id: "brush",
    name: "Paint and sculpt",
    where: "Texture Paint, Weight Paint or Sculpt Mode.",
    rows: [
      row("F", "Change the size of the brush", "3-05"),
      row("Shift + F", "Change the strength of the brush", "5-01"),
      row("Ctrl", "Hold it while you sculpt to push in instead of out", "5-01"),
      row("Shift", "Hold it while you sculpt to smooth", "5-01"),
      row("Ctrl + R", "Sculpt Mode: rebuild the clay with even faces", "5-02"),
    ],
  },
  {
    id: "animate",
    name: "Pose and animate",
    where: "Mouse over the 3D viewport.",
    rows: [
      row("I", "Set a keyframe on the frame you are on", "7-01"),
      row("Space", "Play and stop", "7-01"),
      row("Shift + Left Arrow", "Go to the first frame", "7-01", "jump start"),
      row("Alt + R", "Pose Mode: take back all turns", "6-01", "clear rotation reset"),
      row("Alt + G", "Pose Mode: take back all moves", "6-05", "clear location reset"),
      row("Ctrl + C", "Pose Mode: copy the pose", "7-06"),
      row("Shift + Ctrl + V", "Pose Mode: paste the pose mirrored", "7-06"),
      row("T", "Graph Editor: change how a curve runs between two keyframes", "7-03"),
    ],
  },
  {
    id: "render",
    name: "Camera and render",
    where: "Mouse over the 3D viewport.",
    rows: [
      row("Numpad 0", "Look through the camera", "4-01"),
      row("Ctrl + Alt + Numpad 0", "Move the camera to where you look from", "4-02"),
      row("F12", "Render a picture", "4-01"),
      row("Shift + Alt + S", "Render window: save the picture", "4-04"),
      row("Shift + T", "Turn the selected lamp to the place you click", "4-04", "track aim light"),
    ],
  },
];

/** The single keys in "Ctrl + B", "G, Z" or "Numpad .", and in how people type them: "ctrl+b", "CTRL-B", "control b". */
const keysIn = (text: string): string[] =>
  text
    .toLowerCase()
    .split(/[\s+,]+|(?<=\w)-(?=\w)/)
    .filter(Boolean)
    .map((key) => (key === "control" ? "ctrl" : key));

const ALL_KEYS = new Set(KEY_GROUPS.flatMap((group) => group.rows.flatMap((one) => keysIn(one.keys))));

/**
 * The groups with only the rows that fit what the learner typed. Typed keys find the rows with those keys, because a
 * letter such as "g" is in nearly every text. Anything else is looked for in the texts. `titles` maps "2-05" to a title.
 */
export function findKeys(typed: string, titles: Record<string, string> = {}): KeyGroup[] {
  const asked = keysIn(typed);
  const areKeys = asked.length > 0 && asked.every((key) => key.length === 1 || ALL_KEYS.has(key));
  const fits = (group: KeyGroup, one: KeyRow) => {
    if (!areKeys) return matches(typed, `${group.name} ${one.keys} ${one.does} ${one.also ?? ""} ${one.lesson} ${titles[one.lesson] ?? ""}`);
    const has = keysIn(one.keys);
    return asked.every((key) => has.includes(key));
  };
  return KEY_GROUPS.map((group) => ({ ...group, rows: group.rows.filter((one) => fits(group, one)) })).filter((group) => group.rows.length > 0);
}
